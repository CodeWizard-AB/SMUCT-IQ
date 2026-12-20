# Import timezone-aware datetime helpers and pytest.
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

# Import exam request schemas.
from backend.app.schemas.exam import (
    ExamCreate,
    ExamQuestionCreate,
    ExamUpdate,
    PublishExamRequest,
)


# Reject repeated question identifiers in one exam.
def test_exam_create_rejects_duplicate_question_ids():
    question_id = "7e13d5a5-65a4-4e16-bd5a-a542bb650140"
    with pytest.raises(ValidationError):
        ExamCreate(
            course_id="649ee1a0-9645-49e1-98b9-7efbfcb83e57",
            title="Midterm",
            duration_minutes=60,
            questions=[
                {"question_id": question_id},
                {"question_id": question_id},
            ],
        )


# Reject a schedule whose dates do not include timezone information.
def test_publish_schedule_requires_timezone():
    with pytest.raises(ValidationError):
        PublishExamRequest(
            starts_at=datetime.now(),
        )


# Require the scheduled end to be later than its start.
def test_publish_schedule_rejects_end_before_start():
    start = datetime.now(UTC)
    with pytest.raises(ValidationError):
        PublishExamRequest(
            starts_at=start,
            ends_at=start - timedelta(minutes=1),
        )


# Allow an empty question list on a draft that will be edited later.
def test_exam_create_can_start_as_empty_draft():
    exam = ExamCreate(
        course_id="649ee1a0-9645-49e1-98b9-7efbfcb83e57",
        title="Midterm",
        duration_minutes=60,
    )
    assert exam.questions == []


# Allow question marks to inherit the source question's marks.
def test_exam_question_marks_can_be_inherited():
    item = ExamQuestionCreate(
        question_id="7e13d5a5-65a4-4e16-bd5a-a542bb650140",
    )
    assert item.marks is None


# Reject an empty exam update.
def test_exam_update_rejects_empty_patch():
    with pytest.raises(ValidationError):
        ExamUpdate()


# Allow teachers to configure result release and answer-review policies.
def test_exam_create_accepts_result_release_settings():
    exam = ExamCreate(
        course_id="649ee1a0-9645-49e1-98b9-7efbfcb83e57",
        title="Midterm",
        duration_minutes=60,
        pass_mark=30,
        result_release_policy="immediate",
        show_correct_answers_after_release=True,
    )
    assert exam.pass_mark == 30
    assert exam.result_release_policy == "immediate"
    assert exam.show_correct_answers_after_release is True


# Reject null release-policy values in partial exam updates.
def test_exam_update_rejects_null_result_release_policy():
    with pytest.raises(ValidationError):
        ExamUpdate(result_release_policy=None)
