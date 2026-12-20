# Import timezone-aware dates for token and session lifecycle assertions.
import hashlib
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

# Use an in-memory database for isolated authentication tests.
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from backend.app.core.security import hash_refresh_token, verify_password

# Import authentication models used in the test database.
from backend.app.models import (
    EmailVerificationToken,
    PasswordResetToken,
    RefreshSession,
    Role,
    User,
    UserRole,
)
from backend.app.schemas.auth import RegisterRequest
from backend.app.schemas.user import UserUpdate
from backend.app.services.auth import (
    change_user_password,
    create_password_reset_request,
    create_verification_resend,
    register_user,
    reset_user_password,
    verify_user_email,
)
from backend.app.services.users import get_user_profile, update_user_profile


# Verify public role selection, verification, password recovery, and profile edits.
def test_registration_password_flows_and_profile_update():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    with Session(engine) as session:
        student_role = Role(name="student")
        teacher_role = Role(name="teacher")
        admin_role = Role(name="admin")
        session.add_all([student_role, teacher_role, admin_role])
        session.commit()

        student, original_verification_token = register_user(
            RegisterRequest(
                full_name="Student Example",
                email="student-auth@example.edu",
                password="Student-password-123",
                role="student",
            ),
            session,
        )
        teacher, _ = register_user(
            RegisterRequest(
                full_name="Teacher Example",
                email="teacher-auth@example.edu",
                password="Teacher-password-123",
                role="teacher",
            ),
            session,
        )
        role_names = session.exec(
            select(Role.name)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == teacher.id)
        ).all()
        assert role_names == ["teacher"]

        with pytest.raises(ValidationError):
            RegisterRequest(
                full_name="Admin Example",
                email="admin-auth@example.edu",
                password="Admin-password-123",
                role="admin",
            )
        with pytest.raises(ValueError, match="only for students or teachers"):
            register_user(
                RegisterRequest.model_construct(
                    full_name="Admin Example",
                    email="admin-auth@example.edu",
                    password="Admin-password-123",
                    role="admin",
                ),
                session,
            )

        resend = create_verification_resend(student.email, session)
        assert resend is not None
        _, replacement_verification_token = resend
        old_verification = session.exec(
            select(EmailVerificationToken).where(
                EmailVerificationToken.user_id == student.id,
                EmailVerificationToken.token_hash
                == hashlib.sha256(
                    original_verification_token.encode("utf-8")
                ).hexdigest(),
            )
        ).one()
        assert old_verification.used_at is not None
        verify_user_email(replacement_verification_token, session)
        assert session.get(User, student.id).is_verified is True
        assert create_verification_resend(student.email, session) is None

        session.add(
            RefreshSession(
                user_id=student.id,
                token_hash=hash_refresh_token("existing-refresh-token"),
                expires_at=datetime.now(UTC) + timedelta(days=1),
            )
        )
        session.commit()
        change_user_password(
            student.id,
            "Student-password-123",
            "Student-password-456",
            session,
        )
        student = session.get(User, student.id)
        assert verify_password("Student-password-456", student.password_hash)
        assert session.exec(
            select(RefreshSession).where(
                RefreshSession.user_id == student.id,
                RefreshSession.revoked_at.is_(None),
            )
        ).first() is None

        reset_request = create_password_reset_request(student.email, session)
        assert reset_request is not None
        _, reset_token = reset_request
        reset_user_password(
            reset_token,
            "Student-password-789",
            session,
        )
        student = session.get(User, student.id)
        assert verify_password("Student-password-789", student.password_hash)
        with pytest.raises(ValueError, match="already been used"):
            reset_user_password(
                reset_token,
                "Student-password-999",
                session,
            )
        expired_request = create_password_reset_request(
            student.email,
            session,
        )
        assert expired_request is not None
        _, expired_token = expired_request
        expired_record = session.exec(
            select(PasswordResetToken)
            .where(PasswordResetToken.user_id == student.id)
            .order_by(PasswordResetToken.created_at.desc())
        ).first()
        assert expired_record is not None
        expired_record.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        session.add(expired_record)
        session.commit()
        with pytest.raises(ValueError, match="has expired"):
            reset_user_password(
                expired_token,
                "Student-password-000",
                session,
            )
        assert create_password_reset_request(
            "unknown-account@example.edu",
            session,
        ) is None

        profile = update_user_profile(
            student.id,
            UserUpdate(full_name="  Updated Student  "),
            session,
        )
        assert profile["full_name"] == "Updated Student"
        assert get_user_profile(student.id, session)["email"] == student.email
        with pytest.raises(ValidationError):
            UserUpdate(full_name=None)

        used_reset_record = session.exec(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == student.id,
                PasswordResetToken.token_hash
                == hashlib.sha256(reset_token.encode("utf-8")).hexdigest(),
            )
        ).one()
        assert used_reset_record.used_at is not None

    engine.dispose()
