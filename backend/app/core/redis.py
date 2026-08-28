import redis
from app.core.config import settings
from loguru import logger
from typing import Generator

class RedisManager:
    """Manages Redis connection client lifecycle and connection pooling."""
    def __init__(self):
        self._client = None

    @property
    def client(self) -> redis.Redis:
        """Lazy-loaded Redis client instance."""
        if self._client is None:
            logger.info("Initializing Redis connection client pool...")
            self._client = redis.Redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,  # Automatically decode bytes to strings
                socket_connect_timeout=3.0,
                socket_timeout=3.0
            )
        return self._client

    def verify_connection(self) -> bool:
        """Helper to verify Redis service availability."""
        try:
            return bool(self.client.ping())
        except Exception as e:
            logger.error(f"Redis availability check failed: {str(e)}")
            return False

# Singleton manager
redis_manager = RedisManager()

def get_redis() -> Generator[redis.Redis, None, None]:
    """Dependency helper to yield active Redis client instance."""
    yield redis_manager.client
