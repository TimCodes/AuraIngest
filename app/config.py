from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://user:pass@localhost/aura_trading")
    
    # Redis - Using in-memory dict as fallback for now
    REDIS_URL: Optional[str] = None
    CELERY_BROKER_URL: Optional[str] = None
    CELERY_RESULT_BACKEND: Optional[str] = None
    
    # Object Storage - Using Replit's object storage
    DEFAULT_OBJECT_STORAGE_BUCKET_ID: str = os.getenv("DEFAULT_OBJECT_STORAGE_BUCKET_ID", "")
    PRIVATE_OBJECT_DIR: str = os.getenv("PRIVATE_OBJECT_DIR", "")
    PUBLIC_OBJECT_SEARCH_PATHS: str = os.getenv("PUBLIC_OBJECT_SEARCH_PATHS", "")
    
    # Processing
    MAX_FILE_SIZE_MB: int = 500
    SUPPORTED_PDF_FORMATS: list = ['.pdf']
    SUPPORTED_MARKDOWN_FORMATS: list = ['.md', '.markdown']
    SUPPORTED_DOC_FORMATS: list = ['.docx', '.txt']
    SUPPORTED_IMAGE_FORMATS: list = ['.jpg', '.jpeg', '.png', '.bmp']
    SUPPORTED_UPLOAD_FORMATS: list = ['.pdf', '.md', '.markdown']
    
    EMBEDDING_MODEL: str = "BAAI/bge-m3"
    EMBEDDING_DIMENSION: int = 1024
    EMBEDDING_MAX_TOKENS: int = 512
    EMBEDDING_BATCH_SIZE: int = 32

    MIN_CHART_SIZE_PIXELS: int = 200
    CHART_DETECTION_CONFIDENCE: float = 0.7
    
    class Config:
        env_file = ".env"

settings = Settings()
