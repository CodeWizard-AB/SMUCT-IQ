# Import UUID values for question and owner identifiers.
from uuid import UUID

# Import deletion statements for atomic removal of selected records.
from sqlalchemy import delete

# Import SQLModel session and query tools.
from sqlmodel import Session, select

# Import database models.
from backend.app.models.exam_question import ExamQuestion
from backend.app.models.question import Question
from backend.app.models.question_option import QuestionOption

# Import Pydantic request schemas.
from backend.app.schemas.question import (
    BulkQuestionDeleteRequest,
    QuestionCreate,
    QuestionUpdate,
)


# Raise a conflict when a question cannot make the requested state transition.
class QuestionStateError(RuntimeError):
    pass


# Raise a conflict when an exam still references a selected question.
class QuestionInUseError(RuntimeError):
    def __init__(self, question_ids: list[UUID]) -> None:
        self.question_ids = question_ids
        super().__init__("Questions assigned to exams cannot be deleted.")


# Create a manual question and its answer options.
def create_manual_question(
    session: Session,
    teacher_id: UUID,
    data: QuestionCreate,
) -> Question:
    question = Question(
        created_by=teacher_id,
        question_text=data.question_text,
        question_type=data.question_type,
        difficulty=data.difficulty,
        explanation=data.explanation,
        status="draft",
        source_type="manual",
        topic=data.topic,
        marks=data.marks,
        educational_level=data.educational_level,
        language=data.language,
        correct_answer=data.correct_answer if data.question_type == "short_answer" else None,
    )
    session.add(question)
    session.flush()
    for position, submitted_option in enumerate(data.options, start=1):
        option = QuestionOption(
            question_id=question.id,
            option_text=submitted_option.option_text,
            position=position,
            is_correct=submitted_option.is_correct,
        )
        session.add(option)
    session.commit()
    session.refresh(question)
    return question


# Return one question owned by the requested teacher.
def get_owned_question(session: Session, question_id: UUID, teacher_id: UUID) -> Question | None:
    statement = select(Question).where(
        Question.id == question_id,
        Question.created_by == teacher_id,
    )
    return session.exec(statement).first()


# List questions with optional filters and pagination.
def list_questions(
    session: Session,
    teacher_id: UUID,
    question_type: str | None,
    difficulty: str | None,
    status: str | None,
    topic: str | None,
    search: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Question], int]:
    statement = select(Question).where(Question.created_by == teacher_id)
    if question_type:
        statement = statement.where(Question.question_type == question_type)
    if difficulty:
        statement = statement.where(Question.difficulty == difficulty)
    if status:
        statement = statement.where(Question.status == status)
    if topic:
        statement = statement.where(Question.topic.ilike(f"%{topic}%"))
    if search:
        statement = statement.where(Question.question_text.ilike(f"%{search}%"))
    count_statement = select(Question).where(Question.created_by == teacher_id)
    if question_type:
        count_statement = count_statement.where(Question.question_type == question_type)
    if difficulty:
        count_statement = count_statement.where(Question.difficulty == difficulty)
    if status:
        count_statement = count_statement.where(Question.status == status)
    if topic:
        count_statement = count_statement.where(Question.topic.ilike(f"%{topic}%"))
    if search:
        count_statement = count_statement.where(Question.question_text.ilike(f"%{search}%"))
    questions = session.exec(
        statement.order_by(Question.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    total = len(session.exec(count_statement).all())
    return list(questions), total


# Load options for a question in display position order.
def get_question_options(session: Session, question_id: UUID) -> list[QuestionOption]:
    statement = select(QuestionOption).where(
        QuestionOption.question_id == question_id
    ).order_by(QuestionOption.position.asc())
    return list(session.exec(statement).all())


# Update a question and optionally replace all of its options.
def update_question(
    session: Session,
    question: Question,
    data: QuestionUpdate,
) -> Question:
    update_data = data.model_dump(exclude_unset=True, exclude={"options"})
    for field_name, value in update_data.items():
        setattr(question, field_name, value)
    if data.options is not None:
        if question.question_type == "mcq":
            if len(data.options) < 2 or len(data.options) > 10:
                raise ValueError("An MCQ must contain between 2 and 10 options.")
            if sum(option.is_correct for option in data.options) != 1:
                raise ValueError("An MCQ must contain exactly one correct option.")
        if question.question_type == "true_false":
            if len(data.options) != 2:
                raise ValueError("A true/false question must contain exactly two options.")
            if sum(option.is_correct for option in data.options) != 1:
                raise ValueError("A true/false question must contain exactly one correct option.")
        existing_options = get_question_options(session, question.id)
        for option in existing_options:
            session.delete(option)
        session.flush()
        for position, submitted_option in enumerate(data.options, start=1):
            session.add(QuestionOption(
                question_id=question.id,
                option_text=submitted_option.option_text,
                position=position,
                is_correct=submitted_option.is_correct,
            ))
    if question.question_type == "short_answer":
        if data.correct_answer is not None:
            question.correct_answer = data.correct_answer
    session.add(question)
    session.commit()
    session.refresh(question)
    return question


# Validate persisted question content before approving a draft.
def _validate_question_for_approval(
    session: Session,
    question: Question,
) -> None:
    options = get_question_options(session, question.id)
    if question.question_type == "mcq":
        if not 2 <= len(options) <= 10:
            raise ValueError("An MCQ must contain between 2 and 10 options.")
        if sum(option.is_correct for option in options) != 1:
            raise ValueError("An MCQ must contain exactly one correct option.")
    elif question.question_type == "true_false":
        if len(options) != 2:
            raise ValueError("A true/false question must contain exactly two options.")
        if sum(option.is_correct for option in options) != 1:
            raise ValueError("A true/false question must contain exactly one correct option.")
        if {option.option_text.strip().lower() for option in options} != {
            "true",
            "false",
        }:
            raise ValueError("True/false options must be 'True' and 'False'.")
    elif question.question_type == "short_answer":
        if not question.correct_answer or not question.correct_answer.strip():
            raise ValueError("A short-answer question requires a correct answer.")
        if options:
            raise ValueError("A short-answer question cannot contain options.")
    else:
        raise ValueError("This question type cannot be approved.")


# Approve a complete draft question for use in exams.
def approve_question(
    session: Session,
    question: Question,
) -> Question:
    if question.status != "draft":
        raise QuestionStateError("Only draft questions can be approved.")
    _validate_question_for_approval(session, question)
    question.status = "published"
    session.add(question)
    session.commit()
    session.refresh(question)
    return question


# Archive a question without deleting it or its exam references.
def archive_question(
    session: Session,
    question: Question,
) -> Question:
    if question.status == "archived":
        raise QuestionStateError("Question is already archived.")
    question.status = "archived"
    session.add(question)
    session.commit()
    session.refresh(question)
    return question


# Delete a selected set only when all questions belong to the teacher and are unused.
def bulk_delete_questions(
    session: Session,
    teacher_id: UUID,
    data: BulkQuestionDeleteRequest,
) -> list[UUID]:
    question_ids = data.question_ids
    questions = session.exec(
        select(Question).where(
            Question.id.in_(question_ids),
            Question.created_by == teacher_id,
        )
    ).all()
    if len(questions) != len(question_ids):
        raise LookupError("One or more selected questions were not found.")

    referenced_ids = list(
        session.exec(
            select(ExamQuestion.question_id).where(
                ExamQuestion.question_id.in_(question_ids)
            )
        ).all()
    )
    if referenced_ids:
        raise QuestionInUseError(referenced_ids)

    session.exec(
        delete(QuestionOption).where(
            QuestionOption.question_id.in_(question_ids)
        )
    )
    session.exec(
        delete(Question).where(
            Question.id.in_(question_ids),
            Question.created_by == teacher_id,
        )
    )
    session.commit()
    return question_ids


# Permanently delete a question and let PostgreSQL cascade to its options.
def delete_question(session: Session, question: Question) -> None:
    session.delete(question)
    session.commit()
