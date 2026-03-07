from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID, uuid4
from enum import Enum

class DocumentType(str, Enum):
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    VIDEO = "video"
    IMAGE = "image"
    MARKDOWN = "md"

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
    storage_path: str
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
    storage_path: Optional[str] = None
    page_number: Optional[int] = None
    frame_number: Optional[int] = None
    timestamp_ms: Optional[int] = None
    bounding_box: Optional[BoundingBox] = None
    confidence_score: Optional[float] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

class UploadResponse(BaseModel):
    document_id: UUID
    job_id: UUID
    status: str
    message: str

class JobStatus(BaseModel):
    job_id: UUID
    document_id: UUID
    status: str
    progress: int
    error_message: Optional[str] = None
    created_at: str
    completed_at: Optional[str] = None

class ProcessingResult(BaseModel):
    document_id: UUID
    status: str
    extracted_content: Dict[str, Any]
    metadata: Dict[str, Any]

class DocumentChunk(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    document_id: UUID
    chunk_index: int
    content: str
    content_hash: str
    chunk_size: int
    start_page: Optional[int] = None
    end_page: Optional[int] = None
    start_char: Optional[int] = None
    end_char: Optional[int] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)

class Embedding(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    chunk_id: UUID
    embedding_model: str
    embedding: List[float]
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)

class ChunkAndEmbedResponse(BaseModel):
    document_id: UUID
    total_chunks: int
    embedding_model: str
    embedding_dimension: int
    status: str
    message: str

class SearchResult(BaseModel):
    chunk_id: UUID
    document_id: UUID
    content: str
    similarity_score: float
    page_number: Optional[int] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

class SemanticSearchResponse(BaseModel):
    query: str
    results: List[SearchResult]
    total_results: int


class WebCrawlRequest(BaseModel):
    url: str = Field(..., description="The URL to crawl")
    wait_for_selector: Optional[str] = Field(None, description="CSS selector to wait for before scraping")
    execute_js: Optional[str] = Field(None, description="JavaScript code to execute before scraping")
    timeout: int = Field(30000, description="Timeout in milliseconds")


class WebCrawlResponse(BaseModel):
    success: bool
    url: str
    markdown: Optional[str] = None
    html: Optional[str] = None
    cleaned_html: Optional[str] = None
    title: Optional[str] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class MultiUrlCrawlRequest(BaseModel):
    urls: List[str] = Field(..., description="List of URLs to crawl")
    wait_for_selector: Optional[str] = Field(None, description="CSS selector to wait for before scraping")
    execute_js: Optional[str] = Field(None, description="JavaScript code to execute before scraping")
    timeout: int = Field(30000, description="Timeout in milliseconds")


class MultiUrlCrawlResponse(BaseModel):
    results: List[WebCrawlResponse]
    total_urls: int
    successful: int
    failed: int


class SaveCrawledContentRequest(BaseModel):
    markdown_content: str = Field(..., description="The markdown content to save")
    title: str = Field(..., description="Title/filename for the document")
    source_url: str = Field(..., description="Original URL the content was crawled from")
