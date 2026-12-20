# Import Literal to restrict fields to specific allowed values.
from typing import Literal

# Import BaseModel to define API schemas.
# Import EmailStr to validate email addresses.
# Import Field to define validation constraints.
from pydantic import BaseModel, EmailStr, Field, field_validator


# Define the data structure required when a user registers.
class RegisterRequest(BaseModel):

    # Require a person's full name.
    full_name: str = Field(min_length=2, max_length=150)

    # Require a valid email address.
    email: EmailStr = Field(max_length=320)

    # Require a password between 12 and 128 characters.
    password: str = Field(min_length=12, max_length=128)

    # Allow public registration only for student and teacher roles.
    role: Literal["student", "teacher"] = "student"

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("Full name must contain at least two characters.")
        return normalized


# Define the data structure required when a user logs in.
class LoginRequest(BaseModel):

    # Receive the user's email address.
    email: EmailStr

    # Receive the user's password.
    password: str = Field(min_length=1, max_length=128)


# Define the data structure required to verify an email.
class VerifyEmailRequest(BaseModel):

    # Receive the verification token.
    token: str = Field(min_length=32, max_length=512)


# Define the data structure required to resend email verification.
class ResendVerificationRequest(BaseModel):

    # Receive the email address of the account.
    email: EmailStr


# Define credentials required to change an authenticated user's password.
class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


# Define the email address that should receive password reset instructions.
class ForgotPasswordRequest(BaseModel):
    email: EmailStr


# Define the token and new password used to reset an account password.
class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=32, max_length=512)
    new_password: str = Field(min_length=12, max_length=128)


# Define the data structure required to refresh an access token.
class RefreshRequest(BaseModel):

    # Receive the opaque refresh token.
    refresh_token: str = Field(min_length=32, max_length=512)


# Define the data structure required to log out a session.
class LogoutRequest(BaseModel):

    # Receive the refresh token associated with the session.
    refresh_token: str = Field(min_length=32, max_length=512)


# Define the response returned after successful authentication.
class TokenResponse(BaseModel):

    # Return the short-lived JWT access token.
    access_token: str

    # Return the opaque refresh token.
    refresh_token: str

    # Identify the authentication scheme used by the API.
    token_type: Literal["bearer"] = "bearer"

    # Return the access token lifetime in seconds.
    expires_in: int


# Define a reusable response for simple API messages.
class MessageResponse(BaseModel):

    # Return a human-readable response message.
    message: str
