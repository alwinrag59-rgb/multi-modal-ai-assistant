import time
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from loguru import logger

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware to log request details and execution duration with level filtering."""
    async def dispatch(self, request: Request, call_next):
        start_time = time.perf_counter()
        
        path = request.url.path
        # Exclude noise paths from standard INFO level to prevent logging floods
        is_noise_path = path in ("/health", "/docs", "/openapi.json", "/redoc") or path.startswith("/_next")
        
        # Log request receipt at DEBUG level to minimize noise
        if is_noise_path:
            logger.debug(f"--> {request.method} {path}")
        else:
            logger.debug(f"--> {request.method} {path} Client: {request.client.host if request.client else 'unknown'}")
        
        try:
            response = await call_next(request)
            duration = time.perf_counter() - start_time
            
            # Log completion at appropriate level based on path and response status code
            if is_noise_path:
                logger.debug(f"<-- {request.method} {path} Status: {response.status_code} Duration: {duration:.4f}s")
            else:
                log_msg = f"<-- {request.method} {path} Status: {response.status_code} Duration: {duration:.4f}s"
                if response.status_code >= 500:
                    logger.error(log_msg)
                elif response.status_code >= 400:
                    logger.warning(log_msg)
                else:
                    logger.info(log_msg)
            
            response.headers["X-Process-Time"] = f"{duration:.4f}s"
            return response
            
        except Exception as e:
            duration = time.perf_counter() - start_time
            logger.error(f"<-- {request.method} {path} Failed: {str(e)} Duration: {duration:.4f}s")
            raise e
