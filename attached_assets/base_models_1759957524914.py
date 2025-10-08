# config.py
from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://user:pass@localhost/aura_trading"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"
    
    # S3/MinIO
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "aura-trading"
    S3_REGION: str = "us-east-1"
    
    # Processing
    MAX_FILE_SIZE_MB: int = 500
    SUPPORTED_VIDEO_FORMATS: list = ['.mp4', '.avi', '.mov', '.wmv']
    SUPPORTED_IMAGE_FORMATS: list = ['.jpg', '.jpeg', '.png', '.bmp']
    SUPPORTED_DOC_FORMATS: list = ['.pdf', '.docx', '.txt']
    
    # OCR
    TESSERACT_PATH: Optional[str] = "/usr/bin/tesseract"
    OCR_LANGUAGES: str = "eng"
    
    # Processing parameters
    VIDEO_FRAME_INTERVAL_SECONDS: float = 1.0
    MIN_CHART_SIZE_PIXELS: int = 200
    CHART_DETECTION_CONFIDENCE: float = 0.7
    
    class Config:
        env_file = ".env"

settings = Settings()

# models.py
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from uuid import UUID, uuid4
from enum import Enum

class DocumentType(str, Enum):
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    VIDEO = "video"
    IMAGE = "image"

class ProcessingStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"

class ExtractionType(str, Enum):
    TEXT = "text"
    IMAGE = "image"
    FRAME = "frame"
    OCR_TEXT = "ocr_text"

class BoundingBox(BaseModel):
    x: int
    y: int
    width: int
    height: int
    confidence: Optional[float] = None

class Document(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    original_filename: str
    file_type: DocumentType
    file_size_bytes: int
    file_hash: str
    s3_bucket: str
    s3_key: str
    upload_timestamp: datetime = Field(default_factory=datetime.utcnow)
    user_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

class ProcessingJob(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    document_id: UUID
    celery_task_id: Optional[str] = None
    status: ProcessingStatus = ProcessingStatus.QUEUED
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    retry_count: int = 0
    progress_percentage: int = 0

class ExtractedContent(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    document_id: UUID
    job_id: Optional[UUID] = None
    extraction_type: ExtractionType
    content_text: Optional[str] = None
    s3_bucket: Optional[str] = None
    s3_key: Optional[str] = None
    page_number: Optional[int] = None
    frame_number: Optional[int] = None
    timestamp_ms: Optional[int] = None
    bounding_box: Optional[BoundingBox] = None
    confidence_score: Optional[float] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

class DetectedChart(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    document_id: UUID
    source_content_id: Optional[UUID] = None
    chart_type: Optional[str] = None
    s3_bucket: str
    s3_key: str
    bounding_box: BoundingBox
    confidence_score: Optional[float] = None
    detected_indicators: List[str] = Field(default_factory=list)
    timeframe: Optional[str] = None
    symbol: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

class OCRResult(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    chart_id: Optional[UUID] = None
    content_id: Optional[UUID] = None
    extracted_text: str
    confidence_score: Optional[float] = None
    language_code: Optional[str] = None
    bounding_boxes: Optional[List[BoundingBox]] = None