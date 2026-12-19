from fastapi import FastAPI, HTTPException
from backend.app.core.config import settings
from backend.app.database.health import check_database_connection
from backend.app.api.v1.router import api_router

app = FastAPI(
    title=f'{settings.APP_NAME} API',
    description='AI-powered university examination platform',
    version='0.1.0')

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
            status_code=503, details='Database connection failed')

    return {
        'status': 'healthy',
        'database': 'connected',
        'provider': 'Neon PostgreSQL'
    }
