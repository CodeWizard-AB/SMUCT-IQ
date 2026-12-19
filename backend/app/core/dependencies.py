# Import UUID to convert the JWT subject into a user identifier.
from uuid import UUID

# Import JWT exceptions for handling invalid or expired tokens.
from jwt import InvalidTokenError

# Import FastAPI dependency and HTTP authentication utilities.
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

# Import the SQLModel database session.
from sqlmodel import Session

# Import the application database session dependency.
from backend.app.database.session import get_session

# Import the User database model.
from backend.app.models.user import User

# Import the access-token decoding function.
from backend.app.core.security import decode_access_token


# Create a Bearer authentication scheme without automatic error responses.
bearer_scheme = HTTPBearer(auto_error=False)


# Define a reusable dependency that identifies the authenticated user.
def get_current_user(
    # Receive the Bearer token from the Authorization header.
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),

    # Receive a database session through dependency injection.
    session: Session = Depends(get_session),
) -> User:

    # Reject requests that do not contain a Bearer token.
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Extract the raw JWT from the authentication credentials.
    token = credentials.credentials

    # Validate the JWT and extract its claims.
    try:
        # Decode and verify the access token.
        payload = decode_access_token(token)

        # Ensure that the submitted JWT is an access token.
        if payload.get("type") != "access":
            raise ValueError("Invalid token type.")

        # Extract and convert the user identifier.
        user_id = UUID(payload["sub"])

    # Handle invalid, expired, malformed, or incorrectly typed tokens.
    except (InvalidTokenError, ValueError, KeyError, TypeError):

        # Reject the request with an authentication error.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Find the authenticated user in PostgreSQL.
    user = session.get(User, user_id)

    # Reject tokens belonging to nonexistent users.
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found.",
        )

    # Reject accounts that have been deactivated.
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive.",
        )

    # Reject accounts that have not verified their email.
    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email verification required.",
        )

    # Return the authenticated database user.
    return user
