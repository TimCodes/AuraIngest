# tasks/celery_app.py
from celery import Celery, Task
from celery.signals import task_prerun, task_postrun, task_failure
import logging
from typing import Dict, Any
import asyncio
from uuid import UUID

logger = logging.getLogger(__name__)

# Initialize Celery
celery_app = Celery(
    'aura_ingestion',
    broker='redis://localhost:6379/1',
    backend='redis://localhost:6379/2'
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour max per task
    task_soft_time_limit=3300,  # Soft limit at 55 minutes
)

# tasks/document_processor.py
from celery import current_task
from pathlib import Path
import tempfile
import logging
from typing import Dict, Any, Optional
import asyncio

from parsers.factory import ParserFactory
from preprocessing.pipeline_builder import PreprocessingPipeline
from storage.repositories import DocumentRepository, PostgresRepository, S3Repository, RedisCache

logger = logging.getLogger(__name__)

@celery_app.task(bind=True, name='process_document')
def process_document_task(self, document_id: str, file_path: str) -> Dict[str, Any]:
    """Main task for processing uploaded documents"""
    
    try:
        # Run async processing in sync context
        return asyncio.run(_process_document_async(document_id, file_path, self))
    
    except Exception as e:
        logger.error(f"Document processing failed for {document_id}: {e}")
        raise

async def _process_document_async(document_id: str, file_path: str, task: Task) -> Dict[str, Any]:
    """Async document processing logic"""
    
    # Initialize repositories
    repos = await _init_repositories()
    doc_repo = repos['document_repo']
    
    try:
        # Update task status
        task.update_state(state='PROCESSING', meta={'progress': 10})
        await doc_repo.update_job_status(UUID(document_id), 'processing', progress=10)
        
        # Create parser based on file type
        parser = ParserFactory.create_parser(file_path)
        if not parser:
            raise ValueError(f"Unsupported file type for {file_path}")
        
        task.update_state(state='PROCESSING', meta={'progress': 20})
        
        # Extract content
        text_content = parser.extract_text()
        images = parser.extract_images()
        metadata = parser.get_metadata()
        
        task.update_state(state='PROCESSING', meta={'progress': 40})
        
        # Prepare data for pipeline
        pipeline_data = {
            'text': text_content,
            'images': images,
            'metadata': metadata,
            'document_id': document_id
        }
        
        # Run preprocessing pipeline
        pipeline = PreprocessingPipeline().build_default_pipeline()
        processed_data = pipeline.process(pipeline_data)
        
        task.update_state(state='PROCESSING', meta={'progress': 70})
        
        # Store results
        results = await _store_processing_results(doc_repo, UUID(document_id), processed_data)
        
        task.update_state(state='PROCESSING', meta={'progress': 90})
        
        # Update job status to completed
        await doc_repo.update_job_status(UUID(document_id), 'completed', progress=100)
        
        # Cache results
        await doc_repo.cache.cache_processing_result(document_id, results)
        
        return {
            'document_id': document_id,
            'status': 'completed',
            'extracted_text_length': len(text_content),
            'images_extracted': len(images),
            'charts_detected': len(processed_data.get('detected_charts', [])),
            'ocr_results': len(processed_data.get('ocr_results', [])),
            'metadata': metadata
        }
    
    except Exception as e:
        await doc_repo.update_job_status(
            UUID(document_id), 
            'failed', 
            error_message=str(e)
        )
        raise
    
    finally:
        # Cleanup
        await _cleanup_repositories(repos)

async def _init_repositories() -> Dict[str, Any]:
    """Initialize storage repositories"""
    import asyncpg
    from config import settings
    
    # Create PostgreSQL connection pool
    postgres_pool = await asyncpg.create_pool(settings.DATABASE_URL)
    postgres_repo = PostgresRepository(postgres_pool)
    
    # Initialize S3 repository
    s3_repo = S3Repository(
        endpoint_url=settings.S3_ENDPOINT_URL,
        access_key=settings.S3_ACCESS_KEY,
        secret_key=settings.S3_SECRET_KEY,
        bucket_name=settings.S3_BUCKET_NAME,
        region=settings.S3_REGION
    )
    
    # Initialize Redis cache
    redis_cache = RedisCache(settings.REDIS_URL)
    await redis_cache.connect()
    
    # Create document repository
    doc_repo = DocumentRepository(postgres_repo, s3_repo, redis_cache)
    
    return {
        'postgres_pool': postgres_pool,
        'postgres_repo': postgres_repo,
        's3_repo': s3_repo,
        'redis_cache': redis_cache,
        'document_repo': doc_repo
    }

async def _cleanup_repositories(repos: Dict[str, Any]):
    """Cleanup repository connections"""
    if 'postgres_pool' in repos:
        await repos['postgres_pool'].close()
    if 'redis_cache' in repos:
        await repos['redis_cache'].disconnect()

async def _store_processing_results(doc_repo: DocumentRepository, 
                                   doc_id: UUID, 
                                   processed_data: Dict[str, Any]) -> Dict[str, Any]:
    """Store processing results in database and S3"""
    
    results = {
        'text_content': [],
        'detected_charts': [],
        'ocr_results': []
    }
    
    # Store cleaned text
    if 'cleaned_text' in processed_data:
        content_id = await doc_repo.store_extracted_content(
            doc_id,
            'text',
            {'content_text': processed_data['cleaned_text']}
        )
        results['text_content'].append(str(content_id))
    
    # Store detected charts
    for chart in processed_data.get('detected_charts', []):
        chart_id = await doc_repo.store_extracted_content(
            doc_id,
            'image',
            chart
        )
        results['detected_charts'].append(str(chart_id))
    
    # Store OCR results
    for ocr_result in processed_data.get('ocr_results', []):
        ocr_id = await doc_repo.store_extracted_content(
            doc_id,
            'ocr_text',
            {'content_text': ocr_result['extracted_text'],
             'confidence_score': ocr_result['confidence'],
             'metadata': ocr_result['detected_elements']}
        )
        results['ocr_results'].append(str(ocr_id))
    
    return results

# api/main.py
from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from uuid import UUID, uuid4
import tempfile
import aiofiles
import asyncio
from pathlib import Path
import logging

from tasks.document_processor import process_document_task
from storage.repositories import DocumentRepository
from config import settings

logger = logging.getLogger(__name__)

app = FastAPI(title="AURA Data Ingestion API", version="1.0.0")

# Dependency injection for repositories
async def get_document_repo():
    """Get document repository instance"""
    # This would be properly initialized with connection pools
    # For demo purposes, showing the pattern
    pass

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

@app.post("/api/v1/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Upload a document for processing"""
    
    # Validate file size
    if file.size > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File size exceeds maximum of {settings.MAX_FILE_SIZE_MB}MB"
        )
    
    # Validate file type
    file_extension = Path(file.filename).suffix.lower()
    supported_extensions = (
        settings.SUPPORTED_DOC_FORMATS + 
        settings.SUPPORTED_VIDEO_FORMATS + 
        settings.SUPPORTED_IMAGE_FORMATS
    )
    
    if file_extension not in supported_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file_extension}"
        )
    
    try:
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as tmp_file:
            content = await file.read()
            await aiofiles.open(tmp_file.name, 'wb').write(content)
            temp_path = tmp_file.name
        
        # Generate IDs
        document_id = uuid4()
        job_id = uuid4()
        
        # Queue processing task
        task = process_document_task.apply_async(
            args=[str(document_id), temp_path],
            task_id=str(job_id)
        )
        
        return UploadResponse(
            document_id=document_id,
            job_id=job_id,
            status="queued",
            message="Document uploaded successfully and queued for processing"
        )
    
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail="Upload failed")

@app.get("/api/v1/status/{job_id}", response_model=JobStatus)
async def get_job_status(job_id: UUID):
    """Get processing job status"""
    
    # Get task result from Celery
    from celery.result import AsyncResult
    result = AsyncResult(str(job_id), app=celery_app)
    
    if result.state == 'PENDING':
        status = 'queued'
        progress = 0
    elif result.state == 'PROCESSING':
        status = 'processing'
        progress = result.info.get('progress', 0)
    elif result.state == 'SUCCESS':
        status = 'completed'
        progress = 100
    elif result.state == 'FAILURE':
        status = 'failed'
        progress = result.info.get('progress', 0) if result.info else 0
    else:
        status = result.state.lower()
        progress = 0
    
    return JobStatus(
        job_id=job_id,
        document_id=UUID(result.info.get('document_id', str(uuid4()))),
        status=status,
        progress=progress,
        error_message=str(result.info) if status == 'failed' else None,
        created_at=datetime.utcnow().isoformat(),
        completed_at=datetime.utcnow().isoformat() if status in ['completed', 'failed'] else None
    )

@app.get("/api/v1/results/{document_id}", response_model=ProcessingResult)
async def get_processing_results(document_id: UUID):
    """Get processing results for a document"""
    
    # This would query the database for results
    # For demo, showing the pattern
    
    return ProcessingResult(
        document_id=document_id,
        status="completed",
        extracted_content={
            "text": "Sample extracted text...",
            "charts_detected": 3,
            "ocr_results": 2
        },
        metadata={
            "page_count": 10,
            "processing_time_seconds": 45.2
        }
    )

@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "services": {
            "api": "up",
            "celery": "up",  # Would check actual Celery status
            "postgres": "up",  # Would check actual DB status
            "s3": "up"  # Would check actual S3 status
        }
    }

@app.on_event("startup")
async def startup_event():
    """Initialize connections on startup"""
    logger.info("Starting AURA Data Ingestion API")
    # Initialize connection pools, etc.

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down AURA Data Ingestion API")
    # Close connections, cleanup resources

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)