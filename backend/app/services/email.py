# Import the application environment settings.
from backend.app.core.config import settings


# Fail before changing account state when no email channel is available.
def ensure_email_delivery_configured() -> None:
    if settings.APP_ENV != "development":
        raise RuntimeError(
            "Email delivery is available only through the development console."
        )


# Define a development-only function for sending verification emails.
def send_verification_email(
    email: str,
    verification_token: str,
) -> None:

    # Prevent development token logging outside the development environment.
    ensure_email_delivery_configured()

    # Display the recipient for local development testing.
    print(f"\nVerification email recipient: {email}")

    # Display the verification token for local development testing.
    print(f"Verification token: {verification_token}\n")


# Send a password reset token through the development-only mail channel.
def send_password_reset_email(
    email: str,
    reset_token: str,
) -> None:
    ensure_email_delivery_configured()
    print(f"\nPassword reset email recipient: {email}")
    print(f"Password reset token: {reset_token}\n")
