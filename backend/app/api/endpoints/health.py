from fastapi import APIRouter, Depends, status, Response
from sqlalchemy.orm import Session
from sqlalchemy import text
import redis

from app.database.database import get_db
from app.core.redis import get_redis
from loguru import logger

router = APIRouter()

@router.get("/health")
def health_check(
    response: Response,
    db: Session = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis)
):
    """Health check endpoint to verify backend, database, and cache readiness."""
    db_ok = False
    redis_ok = False
    
    # Verify Database connectivity
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception as e:
        logger.error(f"Database health check failed: {str(e)}")
        
    # Verify Redis connectivity
    try:
        redis_ok = bool(redis_client.ping())
    except Exception as e:
        logger.error(f"Redis health check failed: {str(e)}")
        
    # Standard readiness compliance: degraded if any dependent service check fails
    is_healthy = db_ok and redis_ok
    status_str = "healthy" if is_healthy else "unhealthy"
    
    if not is_healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        
    logger.info(f"Health check executed. Status: {status_str} (DB: {db_ok}, Redis: {redis_ok})")
    
    return {
        "status": status_str,
        "service": "multimodal-ai-assistant",
        "version": "1.0.0",
        "details": {
            "postgres": "connected" if db_ok else "unreachable",
            "redis": "connected" if redis_ok else "unreachable"
        }
    }
