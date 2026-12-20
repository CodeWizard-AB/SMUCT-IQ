# Import asyncio lifecycle helpers and logging.
import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress

# Import FastAPI application and HTTP exception types.
from fastapi import FastAPI, HTTPException
from sqlmodel import Session

from backend.app.api.v1.router import api_router

# Import application settings, database engine, and exam lifecycle service.
from backend.app.core.config import settings
from backend.app.database.health import check_database_connection
from backend.app.database.session import engine
from backend.app.services.exam_attempt_service import synchronize_expired_attempts
from backend.app.services.exam_result_service import release_due_exam_results
from backend.app.services.exam_service import synchronize_exam_lifecycle

# Configure the application logger for background lifecycle errors.
logger = logging.getLogger(__name__)


# Reconcile scheduled and expired exams using a synchronous database session.
def _synchronize_exam_states() -> None:
    with Session(engine) as session:
        synchronize_exam_lifecycle(session)
        synchronize_expired_attempts(session)
        release_due_exam_results(session)


# Poll on a short interval so scheduled publishing and closing happen promptly.
async def _exam_lifecycle_sweeper() -> None:
    while True:
        try:
            await asyncio.to_thread(_synchronize_exam_states)
        except Exception:
            logger.exception(
                "Could not synchronize exam, attempt, and result states."
            )
        await asyncio.sleep(15)


# Start and cleanly stop the scheduled-exam lifecycle task with the API.
@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    task = asyncio.create_task(_exam_lifecycle_sweeper())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    title=f'{settings.APP_NAME} API',
    description='AI-powered university examination platform',
    version='0.1.0',
    lifespan=lifespan,
)

app.include_router(api_router)


@app.get('/')
async def root():
    return {
        'message': f'Welcome to {settings.APP_ENV} API',
        'status': 'Running'
    }


@app.get('/health')
async def health_check():
    return {
        'status': 'healthy',
        'application': settings.APP_NAME
    }


@app.get('/health/database')
async def database_health_check():
    if not check_database_connection():
        raise HTTPException(
            status_code=503, detail='Database connection failed')

    return {
        'status': 'healthy',
        'database': 'connected',
        'provider': 'Neon PostgreSQL'
    }
