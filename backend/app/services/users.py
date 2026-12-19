# Import the UUID type for user identification.
from uuid import UUID

# Import SQLModel query utilities.
from sqlmodel import Session, select

# Import the User and UserRole database models.
from backend.app.models.user import User
from backend.app.models.user_role import UserRole

# Import the Role database model.
from backend.app.models.role import Role


# Define the business logic for retrieving a user's profile.
def get_user_profile(
    user_id: UUID,
    session: Session,
) -> dict:

    # Find the user using their unique database identifier.
    user = session.get(User, user_id)

    # Reject requests for users who do not exist.
    if user is None:
        raise ValueError("User not found.")

    # Retrieve all role names assigned to this user.
    roles = session.exec(
        select(Role.name)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user.id)
    ).all()

    # Return the profile information without sensitive fields.
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "is_active": user.is_active,
        "is_verified": user.is_verified,
        "roles": list(roles),
        "created_at": user.created_at,
    }
