from fastapi import FastAPI
from app.routes.backup import router as backup_router

app = FastAPI(
    title="CloudGuard API",
    description="Automated Cloud Backup and Recovery Platform",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to CloudGuard!",
        "status": "Backend is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "CloudGuard Backend"
    }


app.include_router(backup_router)
