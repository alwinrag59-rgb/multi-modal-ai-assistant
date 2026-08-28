from fastapi import Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from loguru import logger

class APIException(Exception):
    """Base API Exception for structured error responses."""
    def __init__(self, status_code: int, message: str, details: dict = None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.details = details or {}

async def api_exception_handler(request: Request, exc: APIException) -> JSONResponse:
    """Handles custom API exceptions, logging as error."""
    logger.error(f"API Error on {request.url.path}: {exc.message} | Details: {exc.details}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "message": exc.message,
            "details": exc.details
        },
    )

async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Handles standard HTTP exceptions, logging as warning."""
    logger.warning(f"HTTP Exception on {request.url.path}: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "message": exc.detail,
            "details": {}
        },
    )

async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Handles Pydantic validation exceptions, converting to structured 422 payload."""
    errors_list = exc.errors()
    # Format a more human-readable validation detail summary for the logs
    error_summary = "; ".join([f"{'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}" for err in errors_list])
    logger.warning(f"Validation error on {request.url.path}: {error_summary}")
    
    return JSONResponse(
        status_code=422,
        content={
            "status": "error",
            "message": "Request validation failed",
            "details": errors_list
        },
    )

async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handles all unhandled core runtime exceptions, logging as exception."""
    logger.exception(f"Unhandled Exception on {request.url.path}: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": "Internal server error",
            "details": {}
        },
    )
