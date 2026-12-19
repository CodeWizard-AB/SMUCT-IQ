# Import the application environment settings.
from backend.app.core.config import settings


# Define a development-only function for sending verification emails.
def send_verification_email(
    email: str,
    verification_token: str,
) -> None:

    # Prevent development token logging outside the development environment.
    if settings.APP_ENV != "development":
        raise RuntimeError(
            "Development email delivery is disabled outside development."
        )

    # Display the recipient for local development testing.
    print(f"\nVerification email recipient: {email}")

    # Display the verification token for local development testing.
    print(f"Verification token: {verification_token}\n")
