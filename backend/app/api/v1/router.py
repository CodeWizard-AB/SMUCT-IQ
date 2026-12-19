# Import APIRouter to combine multiple API routers.
from fastapi import APIRouter

# Import the authentication router.
from backend.app.api.v1.auth import router as auth_router


# Create the main version-one API router.
api_router = APIRouter(
    # Set the common URL prefix for version one.
    prefix="/api/v1",
)


# Register the authentication router under version one.
api_router.include_router(auth_router)
