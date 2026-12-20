# Import endpoint and dependency utilities for the current-user route.
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

# Import the current-user and database dependencies.
from backend.app.core.dependencies import get_current_user
from backend.app.database.session import get_session
from backend.app.models.user import User

# Import profile request and response schemas.
from backend.app.schemas.user import UserRead, UserUpdate

# Import profile update business logic.
from backend.app.services.users import update_user_profile

# Group authenticated user profile endpoints.
router = APIRouter(prefix="/users", tags=["Users"])


# Update editable profile fields for the authenticated account.
@router.patch("/me", response_model=UserRead)
def patch_me(
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> UserRead:
    try:
        profile = update_user_profile(current_user.id, data, session)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    return UserRead.model_validate(profile)
