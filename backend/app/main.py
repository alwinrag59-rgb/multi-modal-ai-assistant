from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from loguru import logger

from app.core.config import settings
from app.core.logging import setup_logging
from app.core.exceptions import (
    APIException,
    api_exception_handler,
    http_exception_handler,
    validation_exception_handler,
    global_exception_handler,
)
from app.middleware.logging_middleware import RequestLoggingMiddleware
from app.api.endpoints.health import router as health_router
from app.api.endpoints.auth import router as auth_router
from app.api.endpoints.uploads import router as uploads_router
from app.api.endpoints.images import router as images_router
from app.api.endpoints.conversations import router as conversations_router, messages_router
from app.api.endpoints.retrieval import router as retrieval_router
from app.api.endpoints.reasoning import router as reasoning_router
from app.api.endpoints.ambiguity import router as ambiguity_router
from app.api.endpoints.validation import router as validation_router
from app.api.endpoints.decision import router as decision_router

# Initialize structured logging system
setup_logging()

# Instantiate FastAPI application
app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Multi-Modal AI Assistant Backend Service (Phase 1)",
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Set up CORS middleware
# Ensure wildcard "*" is compliant with credential policies to prevent browser failures
allow_origins = settings.BACKEND_CORS_ORIGINS if settings.BACKEND_CORS_ORIGINS else ["*"]
allow_credentials = True

if "*" in allow_origins:
    logger.warning("Wildcard CORS detected. Credentials support must be disabled for browser compliance.")
    allow_credentials = False

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom request logging middleware
app.add_middleware(RequestLoggingMiddleware)

# Register structured exception handlers
app.add_exception_handler(APIException, api_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, global_exception_handler)

# Include core routers
app.include_router(health_router)
app.include_router(health_router, prefix=settings.API_V1_STR)
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(uploads_router, prefix=settings.API_V1_STR)
app.include_router(images_router, prefix=settings.API_V1_STR)
app.include_router(conversations_router, prefix=settings.API_V1_STR)
app.include_router(messages_router, prefix=settings.API_V1_STR)
app.include_router(retrieval_router, prefix=settings.API_V1_STR)
app.include_router(reasoning_router, prefix=settings.API_V1_STR)
app.include_router(ambiguity_router, prefix=settings.API_V1_STR)
app.include_router(validation_router, prefix=settings.API_V1_STR)
app.include_router(decision_router, prefix=settings.API_V1_STR)

@app.get("/")
def read_root():
    """Simple root welcome endpoint."""
    return {
        "message": f"Welcome to {settings.PROJECT_NAME}",
        "version": settings.VERSION,
        "docs": "/docs"
    }
