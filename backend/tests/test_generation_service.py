# Import UUID helpers and an in-memory SQLite database.
from uuid import uuid4

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

# Import generation models and the service under test.
from backend.app.models import GenerationJob, User
from backend.app.services import generation_service


# Ensure null bytes in extracted file text are removed before database writes.
def test_generation_job_sanitizes_nul_bytes(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    teacher_id = uuid4()
    generated_inputs = {}
    with Session(engine) as session:
        session.add(
            User(
                id=teacher_id,
                email="generation-nul@example.edu",
                password_hash="not-a-real-password-hash",
                full_name="Generation Teacher",
            )
        )
        session.commit()

        def fake_generate_questions(**kwargs):
            generated_inputs.update(kwargs)
            return type("GeneratedResponse", (), {"questions": [object()]})()

        monkeypatch.setattr(
            generation_service,
            "generate_questions",
            fake_generate_questions,
        )
        monkeypatch.setattr(
            generation_service,
            "save_generated_questions",
            lambda **kwargs: [object()],
        )

        job = generation_service.generate_questions_for_job(
            session=session,
            teacher_id=teacher_id,
            input_type="file",
            topic="Databases\x00",
            source_text="First page\x00Second page",
            question_count=1,
            difficulty="medium",
            teacher_instructions="Use examples\x00please",
        )

        stored_job = session.exec(
            select(GenerationJob).where(GenerationJob.id == job.id)
        ).one()
        assert stored_job.source_text == "First page Second page"
        assert stored_job.topic == "Databases "
        assert stored_job.instructions == "Use examples please"
        assert generated_inputs["source_text"] == "First page Second page"
        assert generated_inputs["teacher_instructions"] == "Use examples please"
        assert stored_job.status == "completed"

    engine.dispose()
