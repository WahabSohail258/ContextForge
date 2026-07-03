"""
Backend entry point — run with:
    python run.py
or
    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
"""
import uvicorn
from app.core.config import settings

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.APP_DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
        access_log=True,
    )
