from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "multimodal-ai-assistant"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Environment variables required by prompt
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/multimodal_db"
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Security Token Keys
    SECRET_KEY: str = "dev_access_secret_key_1234567890"
    REFRESH_SECRET_KEY: str = "dev_refresh_secret_key_0987654321"
    
    # Expiration settings
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Upload Configurations
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE: int = 20 * 1024 * 1024  # 20 MB
    ALLOWED_EXTENSIONS: list[str] = ["jpg", "jpeg", "png", "webp"]
    ALLOWED_MIMES: list[str] = ["image/jpeg", "image/png", "image/webp"]
    
    # CORS origins list
    BACKEND_CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="allow"
    )

settings = Settings()
