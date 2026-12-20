# Import timezone-aware dates for publication and lifecycle transitions.
from datetime import UTC, datetime
from uuid import UUID

# Import SQL aggregation, filters, updates, and sessions.
from sqlalchemy import delete, func, or_, update
from sqlmodel import Session, select

# Import exam, course, and question models.
from backend.app.models.course import Course
from backend.app.models.exam import Exam
from backend.app.models.exam_question import ExamQuestion
from backend.app.models.question import Question

# Import exam request schemas.
from backend.app.schemas.exam import (
    ExamCreate,
    ExamDuplicateRequest,
    ExamQuestionAdd,
    ExamQuestionCreate,
    ExamQuestionUpdate,
    ExamUpdate,
    PublishExamRequest,
)


# Raise a conflict when an operation is not allowed in the current state.
class ExamStateError(RuntimeError):
    pass


# Treat naive database datetimes as UTC and normalize aware values.
def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


# Ensure the teacher owns the course and it is active.
def _require_active_course(
    session: Session,
    course_id: UUID,
    teacher_id: UUID,
) -> Course:
    course = session.get(Course, course_id)
    if course is None or course.teacher_id != teacher_id:
        raise ValueError("Course not found.")
    if not course.is_active:
        raise ValueError("An inactive course cannot be used for a new exam.")
    return course


# Replace an exam's question list using question-bank entries owned by its teacher.
def _replace_exam_questions(
    session: Session,
    exam: Exam,
    teacher_id: UUID,
    question_specs: list[ExamQuestionCreate],
) -> None:
    question_ids = [item.question_id for item in question_specs]
    if len(question_ids) != len(set(question_ids)):
        raise ValueError("An exam cannot contain a question more than once.")

    owned_questions = {}
    if question_ids:
        owned_questions = {
            question.id: question
            for question in session.exec(
                select(Question).where(
                    Question.id.in_(question_ids),
                    Question.created_by == teacher_id,
                )
            ).all()
        }
    if len(owned_questions) != len(question_ids):
        raise ValueError("One or more selected questions were not found.")

    previous_items = session.exec(
        select(ExamQuestion).where(ExamQuestion.exam_id == exam.id)
    ).all()
    for item in previous_items:
        session.delete(item)
    session.flush()

    for position, spec in enumerate(question_specs, start=1):
        source_question = owned_questions[spec.question_id]
        session.add(
            ExamQuestion(
                exam_id=exam.id,
                question_id=spec.question_id,
                position=position,
                marks=spec.marks or source_question.marks,
            )
        )


# Create a draft exam and optionally assign its question-bank entries.
def create_exam(
    session: Session,
    teacher_id: UUID,
    data: ExamCreate,
) -> Exam:
    _require_active_course(session, data.course_id, teacher_id)
    exam = Exam(
        teacher_id=teacher_id,
        course_id=data.course_id,
        title=data.title,
        description=data.description,
        duration_minutes=data.duration_minutes,
        instructions=data.instructions,
        pass_mark=data.pass_mark,
        result_release_policy=data.result_release_policy,
        show_correct_answers_after_release=data.show_correct_answers_after_release,
        status="draft",
        starts_at=data.starts_at.astimezone(UTC) if data.starts_at else None,
        ends_at=data.ends_at.astimezone(UTC) if data.ends_at else None,
    )
    session.add(exam)
    session.flush()
    _replace_exam_questions(session, exam, teacher_id, data.questions)
    session.commit()
    session.refresh(exam)
    return exam


# Return an exam only when the requesting teacher owns it.
def get_teacher_exam(
    session: Session,
    exam_id: UUID,
    teacher_id: UUID,
) -> Exam | None:
    return session.exec(
        select(Exam).where(
            Exam.id == exam_id,
            Exam.teacher_id == teacher_id,
        )
    ).first()


# Return question links in the order configured for the exam.
def get_exam_questions(
    session: Session,
    exam_id: UUID,
) -> list[tuple[ExamQuestion, Question]]:
    statement = (
        select(ExamQuestion, Question)
        .join(Question, Question.id == ExamQuestion.question_id)
        .where(ExamQuestion.exam_id == exam_id)
        .order_by(ExamQuestion.position)
    )
    return list(session.exec(statement).all())


# Update draft exam fields and optionally replace its question list.
def update_exam(
    session: Session,
    exam: Exam,
    data: ExamUpdate,
) -> Exam:
    if exam.status != "draft":
        raise ExamStateError("Only draft exams can be edited.")

    changes = data.model_dump(exclude_unset=True, exclude={"questions"})
    starts_at = changes.get("starts_at", exam.starts_at)
    ends_at = changes.get("ends_at", exam.ends_at)
    starts_at_utc = _as_utc(starts_at) if starts_at is not None else None
    ends_at_utc = _as_utc(ends_at) if ends_at is not None else None
    if (
        starts_at_utc is not None
        and ends_at_utc is not None
        and ends_at_utc <= starts_at_utc
    ):
        raise ValueError("ends_at must be later than starts_at.")
    for field_name, value in changes.items():
        if field_name in {"starts_at", "ends_at"} and value is not None:
            value = _as_utc(value)
        setattr(exam, field_name, value)
    exam.updated_at = datetime.now(UTC)

    if data.questions is not None:
        _replace_exam_questions(
            session,
            exam,
            exam.teacher_id,
            data.questions,
        )

    session.add(exam)
    session.commit()
    session.refresh(exam)
    return exam


# Schedule an exam or publish it immediately.
def publish_exam(
    session: Session,
    exam: Exam,
    data: PublishExamRequest,
) -> Exam:
    if exam.status != "draft":
        raise ExamStateError("Only draft exams can be published or scheduled.")
    _require_active_course(session, exam.course_id, exam.teacher_id)
    if not session.exec(
        select(ExamQuestion.question_id).where(ExamQuestion.exam_id == exam.id)
    ).first():
        raise ValueError("Add at least one question before publishing an exam.")
    total_marks = session.exec(
        select(func.coalesce(func.sum(ExamQuestion.marks), 0)).where(
            ExamQuestion.exam_id == exam.id
        )
    ).one()
    if exam.pass_mark is not None and exam.pass_mark > total_marks:
        raise ValueError("pass_mark cannot exceed the exam's total marks.")

    now = datetime.now(UTC)
    starts_at_value = (
        data.starts_at
        if "starts_at" in data.model_fields_set
        else exam.starts_at
    )
    ends_at_value = (
        data.ends_at
        if "ends_at" in data.model_fields_set
        else exam.ends_at
    )
    starts_at = _as_utc(starts_at_value) if starts_at_value else now
    ends_at = _as_utc(ends_at_value) if ends_at_value else None
    if ends_at is not None and ends_at <= starts_at:
        raise ValueError("ends_at must be later than starts_at.")
    if ends_at is not None and ends_at <= now:
        raise ValueError("An exam cannot be published with an end time in the past.")

    exam.starts_at = starts_at
    exam.ends_at = ends_at
    exam.published_at = now
    exam.status = "scheduled" if starts_at > now else "published"
    exam.updated_at = now
    session.add(exam)
    session.commit()
    session.refresh(exam)
    return exam


# Shift positions through a temporary range before assigning contiguous values.
def _reposition_exam_questions(
    session: Session,
    ordered_items: list[ExamQuestion],
) -> None:
    offset = len(ordered_items) + 1
    for item in ordered_items:
        item.position += offset
    session.flush()
    for position, item in enumerate(ordered_items, start=1):
        item.position = position
    session.flush()


# Require a draft before changing its question assignment.
def _require_draft(exam: Exam) -> None:
    if exam.status != "draft":
        raise ExamStateError("Only draft exams can be edited.")


# Add one teacher-owned question at the requested position in a draft.
def add_exam_question(
    session: Session,
    exam: Exam,
    data: ExamQuestionAdd,
) -> Exam:
    _require_draft(exam)
    question = session.exec(
        select(Question).where(
            Question.id == data.question_id,
            Question.created_by == exam.teacher_id,
        )
    ).first()
    if question is None:
        raise ValueError("Question not found.")

    items = session.exec(
        select(ExamQuestion)
        .where(ExamQuestion.exam_id == exam.id)
        .order_by(ExamQuestion.position)
    ).all()
    if any(item.question_id == data.question_id for item in items):
        raise ValueError("This question is already assigned to the exam.")
    if len(items) >= 200:
        raise ValueError("An exam cannot contain more than 200 questions.")

    position = data.position if data.position is not None else len(items) + 1
    if position > len(items) + 1:
        raise ValueError("Question position must be within the current question list.")

    new_item = ExamQuestion(
        exam_id=exam.id,
        question_id=question.id,
        position=len(items) + 1,
        marks=data.marks if data.marks is not None else question.marks,
    )
    session.add(new_item)
    session.flush()
    items.insert(position - 1, new_item)
    _reposition_exam_questions(session, items)
    session.commit()
    session.refresh(exam)
    return exam


# Change marks or ordering for one question in a draft exam.
def update_exam_question(
    session: Session,
    exam: Exam,
    question_id: UUID,
    data: ExamQuestionUpdate,
) -> Exam:
    _require_draft(exam)
    items = session.exec(
        select(ExamQuestion)
        .where(ExamQuestion.exam_id == exam.id)
        .order_by(ExamQuestion.position)
    ).all()
    target = next(
        (item for item in items if item.question_id == question_id),
        None,
    )
    if target is None:
        raise LookupError("Question is not assigned to this exam.")
    changes = data.model_dump(exclude_unset=True)
    position = changes.pop("position", target.position)
    if position < 1 or position > len(items):
        raise ValueError("Question position must be within the current question list.")
    for field_name, value in changes.items():
        setattr(target, field_name, value)
    if position != target.position:
        items.remove(target)
        items.insert(position - 1, target)
        _reposition_exam_questions(session, items)
    session.add(target)
    session.commit()
    session.refresh(exam)
    return exam


# Remove one question from a draft and keep positions contiguous.
def remove_exam_question(
    session: Session,
    exam: Exam,
    question_id: UUID,
) -> Exam:
    _require_draft(exam)
    target = session.get(ExamQuestion, (exam.id, question_id))
    if target is None:
        raise LookupError("Question is not assigned to this exam.")
    session.delete(target)
    session.flush()
    items = session.exec(
        select(ExamQuestion)
        .where(ExamQuestion.exam_id == exam.id)
        .order_by(ExamQuestion.position)
    ).all()
    _reposition_exam_questions(session, list(items))
    session.commit()
    session.refresh(exam)
    return exam


# Make a draft copy of an exam and its ordered question assignments.
def duplicate_exam(
    session: Session,
    source_exam: Exam,
    data: ExamDuplicateRequest,
) -> Exam:
    _require_active_course(session, source_exam.course_id, source_exam.teacher_id)
    title = data.title or f"{source_exam.title} (Copy)"[:200]
    duplicate = Exam(
        teacher_id=source_exam.teacher_id,
        course_id=source_exam.course_id,
        title=title,
        description=source_exam.description,
        duration_minutes=source_exam.duration_minutes,
        instructions=source_exam.instructions,
        pass_mark=source_exam.pass_mark,
        result_release_policy=source_exam.result_release_policy,
        show_correct_answers_after_release=(
            source_exam.show_correct_answers_after_release
        ),
        status="draft",
    )
    session.add(duplicate)
    session.flush()
    source_items = session.exec(
        select(ExamQuestion)
        .where(ExamQuestion.exam_id == source_exam.id)
        .order_by(ExamQuestion.position)
    ).all()
    for item in source_items:
        session.add(
            ExamQuestion(
                exam_id=duplicate.id,
                question_id=item.question_id,
                position=item.position,
                marks=item.marks,
            )
        )
    session.commit()
    session.refresh(duplicate)
    return duplicate


# Delete a draft exam and its question links without deleting bank questions.
def delete_draft_exam(session: Session, exam: Exam) -> None:
    _require_draft(exam)
    session.exec(
        delete(ExamQuestion).where(ExamQuestion.exam_id == exam.id)
    )
    session.delete(exam)
    session.commit()


# Lazily move scheduled and expired exams through their timed states.
def synchronize_exam_lifecycle(session: Session) -> None:
    now = datetime.now(UTC)
    session.exec(
        update(Exam)
        .where(
            Exam.status.in_(("scheduled", "published")),
            Exam.ends_at.is_not(None),
            Exam.ends_at <= now,
        )
        .values(status="closed", closed_at=now, updated_at=now)
    )
    session.exec(
        update(Exam)
        .where(
            Exam.status == "scheduled",
            Exam.starts_at <= now,
            or_(Exam.ends_at.is_(None), Exam.ends_at > now),
        )
        .values(status="published", updated_at=now)
    )
    session.commit()


# Close an exam so students cannot start further attempts.
def close_exam(session: Session, exam: Exam) -> Exam:
    if exam.status not in {"scheduled", "published"}:
        raise ExamStateError("Only scheduled or published exams can be closed.")
    now = datetime.now(UTC)
    exam.status = "closed"
    exam.closed_at = now
    exam.updated_at = now
    session.add(exam)
    session.commit()
    session.refresh(exam)
    return exam


# Archive an exam without deleting its question assignments or history.
def archive_exam(session: Session, exam: Exam) -> Exam:
    if exam.status == "archived":
        raise ExamStateError("Exam is already archived.")
    now = datetime.now(UTC)
    exam.status = "archived"
    exam.archived_at = now
    exam.updated_at = now
    session.add(exam)
    session.commit()
    session.refresh(exam)
    return exam


# List teacher-owned exams using optional filters and pagination.
def list_teacher_exams(
    session: Session,
    teacher_id: UUID,
    status_filter: str | None,
    course_id: UUID | None,
    search: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Exam], int]:
    synchronize_exam_lifecycle(session)
    filters = [Exam.teacher_id == teacher_id]
    if status_filter:
        filters.append(Exam.status == status_filter)
    if course_id:
        filters.append(Exam.course_id == course_id)
    if search:
        filters.append(Exam.title.ilike(f"%{search.strip()}%"))
    statement = select(Exam).where(*filters)
    count_statement = select(func.count()).select_from(Exam).where(*filters)
    exams = session.exec(
        statement.order_by(Exam.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    total = session.exec(count_statement).one()
    return list(exams), total
