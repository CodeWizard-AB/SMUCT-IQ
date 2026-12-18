from fastapi import FastAPI

app = FastAPI(title='SMUCT IQ API',
              description='AI-powered university examination platform', version='0.1.0')


@app.get('/')
async def root():
    return {
        'message': 'Welcome to SMUCT IQ API',
        'status': 'Running'
    }


@app.get('/health')
async def health_check():
    return {
        'status': 'healthy',
        'application': 'SMUCT IQ'
    }
