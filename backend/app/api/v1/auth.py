# Import APIRouter to organize authentication endpoints.
from fastapi import APIRouter, Depends, HTTPException, status, Request

# Import Session to work with our database session.
from sqlmodel import Session

# Import our existing database session dependency.
from backend.app.database.session import get_session

# Import the registration business logic.
from backend.app.services.auth import register_user

# Import the registration request and message response schemas.
from backend.app.schemas.auth import RegisterRequest, MessageResponse

# Import the email verification request schema.
from backend.app.schemas.auth import VerifyEmailRequest

# Import the email verification business logic.
from backend.app.services.auth import verify_user_email

# Import the development email delivery service.
from backend.app.services.email import send_verification_email

# Import the login request schema.
from backend.app.schemas.auth import LoginRequest, TokenResponse

# Import the login business logic.
from backend.app.services.auth import login_user

# Import the refresh request schema.
from backend.app.schemas.auth import RefreshRequest

# Import the refresh token business logic.
from backend.app.services.auth import refresh_user_session

# Import the logout request schema.
from backend.app.schemas.auth import LogoutRequest

# Import the logout service.
from backend.app.services.auth import logout_user

# Import the response schema.
from backend.app.schemas.auth import MessageResponse

# Import the reusable authenticated-user dependency.
from backend.app.core.dependencies import get_current_user

# Import the logout-all business logic.
from backend.app.services.auth import logout_all_user_sessions

# Import the User database model.
from backend.app.models.user import User

# Import the user profile response schema.
from backend.app.schemas.user import UserRead

# Import the user profile service.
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

    # Execute the registration business logic.
    try:
        # Create the user, assign the student role, and prepare verification.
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
        message="Registration successful. Email verification delivery is not configured yet."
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
