from backend.app.models import User, Role, EmailVerificationToken, UserRole
from backend.app.schemas.auth import RegisterRequest, LogoutRequest
from sqlmodel import Session, select
from backend.app.core.security import hash_password
from datetime import datetime, timedelta, timezone
from sqlalchemy.exc import IntegrityError
import secrets
import hashlib
from datetime import timedelta
from backend.app.models import RefreshSession
from backend.app.schemas.auth import LoginRequest, TokenResponse
from backend.app.core.config import settings
from backend.app.core.security import (
    verify_password,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
)
from backend.app.schemas.auth import RefreshRequest
from backend.app.models import RefreshSession
from uuid import UUID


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


# Define the business logic for authenticating a user.
def login_user(
    data: LoginRequest,
    session: Session,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> TokenResponse:

    # Normalize the submitted email address.
    normalized_email = str(data.email).strip().lower()

    # Find the user associated with the submitted email.
    user = session.exec(
        select(User).where(User.email == normalized_email)
    ).first()

    # Reject login when the account does not exist.
    if user is None:

        # Use a generic message to avoid revealing account existence.
        raise ValueError("Invalid email or password.")

    # Verify the submitted password against the stored Argon2id hash.
    if not verify_password(data.password, user.password_hash):

        # Reject incorrect passwords.
        raise ValueError("Invalid email or password.")

    # Reject accounts that have been deactivated.
    if not user.is_active:

        # Explain that the account is unavailable.
        raise ValueError("This account is inactive.")

    # Require email verification before allowing login.
    if not user.is_verified:

        # Explain that email verification is required.
        raise ValueError("Please verify your email address before logging in.")

    # Generate a short-lived JWT access token for this user.
    access_token = create_access_token(user.id)

    # Generate a cryptographically secure opaque refresh token.
    refresh_token = generate_refresh_token()

    # Hash the refresh token before storing it in the database.
    refresh_token_hash = hash_refresh_token(refresh_token)

    # Calculate the refresh session expiration time.
    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )

    # Create a database record for this login session.
    refresh_session = RefreshSession(
        user_id=user.id,
        token_hash=refresh_token_hash,
        expires_at=expires_at,
        user_agent=user_agent,
        ip_address=ip_address,
    )

    # Add the refresh session to the database transaction.
    session.add(refresh_session)

    # Persist the refresh session.
    try:

        # Commit the new login session.
        session.commit()

    # Handle database integrity failures.
    except IntegrityError:

        # Roll back the failed transaction.
        session.rollback()

        # Propagate the unexpected database error.
        raise

    # Return the access token and original refresh token to the client.
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


# Define the business logic for refreshing an authenticated user session.
def refresh_user_session(
    data: RefreshRequest,
    session: Session,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> TokenResponse:

    # Get the current time in UTC.
    now = datetime.now(timezone.utc)

    # Hash the refresh token submitted by the client.
    submitted_token_hash = hash_refresh_token(data.refresh_token)

    # Find and lock the matching refresh session.
    refresh_session = session.exec(
        select(RefreshSession)
        .where(RefreshSession.token_hash == submitted_token_hash)
        .with_for_update()
    ).first()

    # Reject tokens that do not exist in the database.
    if refresh_session is None:
        raise ValueError("Invalid refresh token.")

    # Detect attempts to reuse a previously revoked refresh token.
    if refresh_session.revoked_at is not None:

        # Find every active refresh session belonging to this user.
        active_sessions = session.exec(
            select(RefreshSession).where(
                RefreshSession.user_id == refresh_session.user_id,
                RefreshSession.revoked_at.is_(None),
            )
        ).all()

        # Revoke every remaining active session after token reuse.
        for active_session in active_sessions:

            # Record the time when this session was revoked.
            active_session.revoked_at = now

        # Persist the security response to the token reuse.
        session.commit()

        # Reject the reused refresh token.
        raise ValueError(
            "Refresh token reuse detected. Please log in again."
        )

    # Check whether the refresh session has expired.
    if refresh_session.expires_at <= now:

        # Mark the expired refresh session as revoked.
        refresh_session.revoked_at = now

        # Persist the expiration status.
        session.commit()

        # Reject the expired refresh token.
        raise ValueError("Refresh token has expired.")

    # Find the user associated with this refresh session.
    user = session.get(User, refresh_session.user_id)

    # Reject sessions whose user account no longer exists.
    if user is None:

        # Revoke the orphaned refresh session.
        refresh_session.revoked_at = now

        # Persist the revocation.
        session.commit()

        # Reject the refresh request.
        raise ValueError("User account does not exist.")

    # Reject accounts that have been deactivated.
    if not user.is_active:

        # Revoke the current refresh session.
        refresh_session.revoked_at = now

        # Persist the revocation.
        session.commit()

        # Reject the refresh request.
        raise ValueError("This account is inactive.")

    # Require email verification for continued authentication.
    if not user.is_verified:

        # Revoke the current refresh session.
        refresh_session.revoked_at = now

        # Persist the revocation.
        session.commit()

        # Reject the refresh request.
        raise ValueError("Email verification is required.")

    # Generate a new JWT access token for the user.
    access_token = create_access_token(user.id)

    # Generate a new opaque refresh token.
    new_refresh_token = generate_refresh_token()

    # Hash the new refresh token before database storage.
    new_token_hash = hash_refresh_token(new_refresh_token)

    # Calculate the new refresh session expiration time.
    new_expires_at = (
        now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )

    # Create a new refresh session for the user.
    new_session = RefreshSession(
        user_id=user.id,
        token_hash=new_token_hash,
        expires_at=new_expires_at,
        user_agent=user_agent,
        ip_address=ip_address,
    )

    # Add the new refresh session to the database transaction.
    session.add(new_session)

    # Persist the new session so its identifier is available.
    try:

        # Insert the new refresh session without committing yet.
        session.flush()

        # Revoke the old refresh session.
        refresh_session.revoked_at = now

        # Record when the old refresh session was last used.
        refresh_session.last_used_at = now

        # Link the old session to its replacement.
        refresh_session.replaced_by_session_id = new_session.id

        # Commit the rotation as one database transaction.
        session.commit()

    # Handle unexpected database integrity failures.
    except IntegrityError:

        # Roll back the entire rotation transaction.
        session.rollback()

        # Propagate the database error.
        raise

    # Return the new access and refresh tokens to the client.
    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


# Define the business logic for logging out the current session.
def logout_user(
    data: LogoutRequest,
    session: Session,
) -> None:

    # Get the current time in UTC.
    now = datetime.now(timezone.utc)

    # Hash the refresh token submitted by the client.
    submitted_token_hash = hash_refresh_token(data.refresh_token)

    # Find the refresh session associated with this token.
    refresh_session = session.exec(
        select(RefreshSession)
        .where(RefreshSession.token_hash == submitted_token_hash)
        .with_for_update()
    ).first()

    # Reject refresh tokens that do not exist.
    if refresh_session is None:
        raise ValueError("Invalid refresh token.")

    # Reject tokens that have already been revoked.
    if refresh_session.revoked_at is not None:
        raise ValueError("Session has already been revoked.")

    # Revoke the current refresh session.
    refresh_session.revoked_at = now

    # Record when the session was last used.
    refresh_session.last_used_at = now

    # Save the session revocation in the database.
    session.commit()


# Define the business logic for logging out all user sessions.
def logout_all_user_sessions(
    user_id: UUID,
    session: Session,
) -> int:

    # Get the current time in UTC.
    now = datetime.now(timezone.utc)

    # Find every active refresh session belonging to this user.
    active_sessions = session.exec(
        select(RefreshSession).where(
            RefreshSession.user_id == user_id,
            RefreshSession.revoked_at.is_(None),
        )
    ).all()

    # Revoke every active session.
    for active_session in active_sessions:

        # Record the time when this session was revoked.
        active_session.revoked_at = now

    # Save all session revocations in one transaction.
    session.commit()

    # Return the number of sessions that were revoked.
    return len(active_sessions)
