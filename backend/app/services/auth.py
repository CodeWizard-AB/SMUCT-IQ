from backend.app.models import User, Role, EmailVerificationToken, UserRole
from backend.app.schemas.auth import RegisterRequest
from sqlmodel import Session, select
from backend.app.core.security import hash_password
from datetime import datetime, timedelta, timezone
from sqlalchemy.exc import IntegrityError
import secrets
import hashlib


def register_user(data: RegisterRequest, session: Session) -> tuple[User, str]:
    normalized_email = str(data.email).strip().lower()

    existing_user = session.exec(
        select(User).where(User.email == normalized_email)
    ).first()

    if existing_user:
        raise ValueError("An account with this email already exists.")

    student_role = session.exec(
        select(Role).where(Role.name == "student")
    ).first()

    if student_role is None:
        raise RuntimeError("The student role has not been configured.")

    password_hash = hash_password(data.password)

    user = User(
        email=normalized_email,
        password_hash=password_hash,
        full_name=data.full_name.strip(),
        is_active=True,
        is_verified=False,
    )

    session.add(user)
    session.flush() 

    verification_token = secrets.token_urlsafe(48)
    verification_token_hash = hashlib.sha256(
        verification_token.encode('utf-8')).hexdigest()

    expires_at = datetime.now(timezone.utc) + timedelta(hours=24)

    verification_record = EmailVerificationToken(
        user_id=user.id,
        token_hash=verification_token_hash,
        expires_at=expires_at,
    )

    session.add(verification_record)

    user_role = UserRole(
        user_id=user.id,
        role_id=student_role.id,
    )

    session.add(user_role)

    try:
        session.commit()
    except IntegrityError:
        session.rollback()

        duplicate_user = session.exec(
            select(User).where(User.email == normalized_email)
        ).first()

        if duplicate_user:
            raise ValueError(
                "An account with this email already exists."
            )

        raise

    session.refresh(user)

    return user, verification_token


# Define the business logic for verifying a user's email address.
def verify_user_email(
    token: str,
    session: Session,
) -> User:

    # Normalize the submitted token by removing surrounding whitespace.
    token = token.strip()

    # Generate the SHA-256 hash of the submitted token.
    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    # Find the verification record matching the submitted token hash.
    verification_record = session.exec(
        select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == token_hash
        )
    ).first()

    # Reject tokens that do not exist.
    if verification_record is None:
        raise ValueError("Invalid verification token.")

    # Reject tokens that have already been used.
    if verification_record.used_at is not None:
        raise ValueError("This verification token has already been used.")

    # Get the current time in UTC.
    now = datetime.now(timezone.utc)

    # Reject tokens that have expired.
    if verification_record.expires_at <= now:
        raise ValueError("This verification token has expired.")

    # Find the user associated with the verification record.
    user = session.get(User, verification_record.user_id)

    # Reject verification if the associated user no longer exists.
    if user is None:
        raise ValueError("The associated user account does not exist.")

    # Mark the user's email address as verified.
    user.is_verified = True

    # Record when this verification token was successfully used.
    verification_record.used_at = now

    # Save both changes in the same database transaction.
    try:
        # Commit the email verification changes.
        session.commit()

    # Handle unexpected database integrity failures.
    except IntegrityError:

        # Undo the failed transaction.
        session.rollback()

        # Propagate the database error.
        raise

    # Refresh the user object with the latest database values.
    session.refresh(user)

    # Return the verified user.
    return user
