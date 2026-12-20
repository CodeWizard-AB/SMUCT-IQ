# Import authentication endpoint and request utilities.
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlmodel import Session

# Import authentication dependencies and the shared database session.
from backend.app.core.dependencies import get_current_user
from backend.app.database.session import get_session
from backend.app.models.user import User

# Import authentication and password request/response schemas.
from backend.app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from backend.app.schemas.user import UserRead

# Import authentication services and development email delivery.
from backend.app.services.auth import (
    change_user_password,
    create_password_reset_request,
    create_verification_resend,
    login_user,
    logout_all_user_sessions,
    logout_user,
    refresh_user_session,
    register_user,
    reset_user_password,
    verify_user_email,
)
from backend.app.services.email import (
    ensure_email_delivery_configured,
    send_password_reset_email,
    send_verification_email,
)
from backend.app.services.users import get_user_profile

# Create the authentication router.
router = APIRouter(
    # Set the common URL prefix for authentication endpoints.
    prefix="/auth",

    # Group these endpoints in API documentation.
    tags=["Authentication"],
)


# Define the user registration endpoint.
@router.post(
    # Set the registration endpoint path.
    "/register",

    # Return HTTP 201 when registration succeeds.
    status_code=status.HTTP_201_CREATED,

    # Define the structure of the successful response.
    response_model=MessageResponse,
)
def register(
    # Receive and validate the registration request.
    data: RegisterRequest,

    # Receive a database session through dependency injection.
    session: Session = Depends(get_session),
) -> MessageResponse:
    try:
        ensure_email_delivery_configured()
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error

    # Execute the registration business logic.
    try:
        # Create the account with its selected public role.
        user, verification_token = register_user(data, session)

        # Send the verification token through the development email service.
        send_verification_email(
            user.email,
            verification_token,
        )

    # Handle expected registration conflicts.
    except ValueError as error:

        # Return HTTP 409 when the email is already registered.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    # Return a safe response without exposing the verification token.
    return MessageResponse(
        message="Registration successful. Check the email channel for your verification token."
    )


# Define the email verification API endpoint.
@router.post(
    # Set the email verification endpoint path.
    "/verify-email",

    # Return HTTP 200 when verification succeeds.
    status_code=status.HTTP_200_OK,

    # Define the structure of the successful response.
    response_model=MessageResponse,
)
def verify_email(
    # Receive and validate the verification token.
    data: VerifyEmailRequest,

    # Receive a database session through dependency injection.
    session: Session = Depends(get_session),
) -> MessageResponse:

    # Execute the email verification business logic.
    try:
        # Verify the user's email using the submitted token.
        verify_user_email(data.token, session)

    # Handle invalid, expired, or previously used tokens.
    except ValueError as error:

        # Return HTTP 400 for an invalid verification request.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    # Return a successful verification response.
    return MessageResponse(
        message="Email address verified successfully."
    )


# Define the user login API endpoint.
@router.post(
    # Set the login endpoint path.
    "/login",

    # Return HTTP 200 when login succeeds.
    status_code=status.HTTP_200_OK,

    # Define the structure of the token response.
    response_model=TokenResponse,
)
def login(
    # Receive and validate the login credentials.
    data: LoginRequest,

    # Receive a database session through dependency injection.
    session: Session = Depends(get_session),

    # Capture the client's user-agent information.
    request: Request = None,
) -> TokenResponse:

    # Execute the login business logic.
    try:

        # Authenticate the user and create a refresh session.
        return login_user(
            data=data,
            session=session,
            user_agent=request.headers.get("user-agent") if request else None,
            ip_address=request.client.host if request and request.client else None,
        )

    # Handle expected authentication failures.
    except ValueError as error:

        # Return HTTP 401 for invalid credentials or unavailable accounts.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
        ) from error


# Define the refresh token API endpoint.
@router.post(
    # Set the refresh endpoint path.
    "/refresh",

    # Return HTTP 200 when token rotation succeeds.
    status_code=status.HTTP_200_OK,

    # Define the structure of the token response.
    response_model=TokenResponse,
)
def refresh(
    # Receive and validate the submitted refresh token.
    data: RefreshRequest,

    # Receive a database session through dependency injection.
    session: Session = Depends(get_session),

    # Receive the current HTTP request.
    request: Request = None,
) -> TokenResponse:

    # Execute the refresh token rotation business logic.
    try:

        # Validate the old token and generate replacement tokens.
        return refresh_user_session(
            data=data,
            session=session,
            user_agent=request.headers.get("user-agent") if request else None,
            ip_address=request.client.host if request and request.client else None,
        )

    # Handle invalid, expired, or revoked refresh tokens.
    except ValueError as error:

        # Return HTTP 401 for an unsuccessful refresh request.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
        ) from error


# Define the logout API endpoint.
@router.post(
    # Set the logout endpoint path.
    "/logout",
    # Return HTTP 200 when logout succeeds.
    status_code=status.HTTP_200_OK,
    # Define the response structure.
    response_model=MessageResponse,
)
def logout(
    # Receive and validate the refresh token.
    data: LogoutRequest,
    # Receive a database session through dependency injection.
    session: Session = Depends(get_session),
) -> MessageResponse:

    # Execute the logout business logic.
    try:
        # Revoke the current refresh session.
        logout_user(
            data=data,
            session=session,
        )

    # Handle invalid or already-revoked tokens.
    except ValueError as error:
        # Return HTTP 401 when logout cannot be completed.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
        ) from error

    # Return a successful logout response.
    return MessageResponse(
        message="Logged out successfully."
    )


# Define the endpoint for logging out all devices.
@router.post(
    # Set the logout-all endpoint path.
    "/logout-all",
    # Return HTTP 200 when the operation succeeds.
    status_code=status.HTTP_200_OK,
    # Define the response structure.
    response_model=MessageResponse,
)
def logout_all(
    # Receive the authenticated user from the JWT dependency.
    current_user: User = Depends(get_current_user),

    # Receive a database session through dependency injection.
    session: Session = Depends(get_session),
) -> MessageResponse:

    # Revoke all active sessions belonging to this user.
    revoked_count = logout_all_user_sessions(
        # Use the authenticated user's database ID.
        user_id=current_user.id,

        # Pass the current database session.
        session=session,
    )

    # Return a message containing the number of revoked sessions.
    return MessageResponse(
        message=f"Successfully logged out from {revoked_count} session(s)."
    )


# Define the endpoint for retrieving the authenticated user's profile.
@router.get(
    # Set the current-user endpoint path.
    "/me",
    # Define the response structure.
    response_model=UserRead,
    # Return HTTP 200 when the request succeeds.
    status_code=status.HTTP_200_OK,
)
def get_me(
    # Identify the user using the validated access JWT.
    current_user: User = Depends(get_current_user),

    # Receive a database session through dependency injection.
    session: Session = Depends(get_session),
) -> UserRead:

    # Retrieve the authenticated user's profile.
    profile = get_user_profile(
        # Use the authenticated user's database ID.
        user_id=current_user.id,

        # Pass the current database session.
        session=session,
    )

    # Convert the profile data into the response schema.
    return UserRead.model_validate(profile)


# Resend verification instructions without revealing whether an email exists.
@router.post(
    "/resend-verification",
    response_model=MessageResponse,
)
def resend_verification(
    data: ResendVerificationRequest,
    session: Session = Depends(get_session),
) -> MessageResponse:
    try:
        ensure_email_delivery_configured()
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error
    verification = create_verification_resend(str(data.email), session)
    if verification is not None:
        email, verification_token = verification
        send_verification_email(email, verification_token)
    return MessageResponse(
        message="If the account exists and needs verification, instructions have been sent."
    )


# Change the authenticated user's password and revoke their refresh sessions.
@router.post(
    "/change-password",
    response_model=MessageResponse,
)
def change_password(
    data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> MessageResponse:
    try:
        change_user_password(
            current_user.id,
            data.current_password,
            data.new_password,
            session,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
    return MessageResponse(message="Password changed successfully.")


# Start a password reset without disclosing whether the email is registered.
@router.post(
    "/forgot-password",
    response_model=MessageResponse,
)
def forgot_password(
    data: ForgotPasswordRequest,
    session: Session = Depends(get_session),
) -> MessageResponse:
    try:
        ensure_email_delivery_configured()
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error
    reset_request = create_password_reset_request(str(data.email), session)
    if reset_request is not None:
        email, reset_token = reset_request
        send_password_reset_email(email, reset_token)
    return MessageResponse(
        message="If the account exists, password reset instructions have been sent."
    )


# Consume a valid reset token and replace the account password.
@router.post(
    "/reset-password",
    response_model=MessageResponse,
)
def reset_password(
    data: ResetPasswordRequest,
    session: Session = Depends(get_session),
) -> MessageResponse:
    try:
        reset_user_password(data.token, data.new_password, session)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
    return MessageResponse(message="Password reset successfully.")
