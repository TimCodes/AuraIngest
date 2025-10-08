from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from uuid import UUID, uuid4
import tempfile
import aiofiles
import asyncpg
import logging
from datetime import datetime

from app.models import UploadResponse, JobStatus, ProcessingResult
from app.storage.repositories import PostgresRepository, FileStorageRepository, InMemoryCache, DocumentRepository
from app.tasks.processor import process_document
from app.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="PDF Ingestion API", version="1.0.0")

app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

db_pool: asyncpg.Pool = None
doc_repo: DocumentRepository = None

@app.on_event("startup")
async def startup_event():
    global db_pool, doc_repo
    logger.info("Starting PDF Ingestion API")
    
    db_pool = await asyncpg.create_pool(settings.DATABASE_URL)
    postgres_repo = PostgresRepository(db_pool)
    storage_repo = FileStorageRepository()
    cache = InMemoryCache()
    await cache.connect()
    
    doc_repo = DocumentRepository(postgres_repo, storage_repo, cache)
    logger.info("Database connection pool created")

@app.on_event("shutdown")
async def shutdown_event():
    global db_pool
    logger.info("Shutting down PDF Ingestion API")
    if db_pool:
        await db_pool.close()

@app.post("/api/v1/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    file_extension = Path(file.filename).suffix.lower()
    
    if file_extension not in settings.SUPPORTED_PDF_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file_extension}"
        )
    
    try:
        content = await file.read()
        
        if len(content) > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail=f"File size exceeds maximum of {settings.MAX_FILE_SIZE_MB}MB"
            )
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as tmp_file:
            async with aiofiles.open(tmp_file.name, 'wb') as f:
                await f.write(content)
            temp_path = tmp_file.name
        
        document_id = await doc_repo.store_document(
            content,
            file.filename,
            file_extension[1:],
            None
        )
        
        job_id = await doc_repo.create_job(document_id)
        
        background_tasks.add_task(process_document, job_id, temp_path, doc_repo)
        
        return UploadResponse(
            document_id=document_id,
            job_id=job_id,
            status="queued",
            message="Document uploaded successfully and queued for processing"
        )
    
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/status/{job_id}", response_model=JobStatus)
async def get_job_status(job_id: UUID):
    try:
        job = await doc_repo.get_job(job_id)
        
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        return JobStatus(
            job_id=job_id,
            document_id=job['document_id'],
            status=job['status'],
            progress=job['progress_percentage'],
            error_message=job.get('error_message'),
            created_at=job['created_at'].isoformat(),
            completed_at=job['completed_at'].isoformat() if job.get('completed_at') else None
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting job status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/results/{document_id}", response_model=ProcessingResult)
async def get_processing_results(document_id: UUID):
    try:
        cached_result = await doc_repo.cache.get_cached_result(str(document_id))
        
        if cached_result:
            return ProcessingResult(
                document_id=document_id,
                status="completed",
                extracted_content=cached_result,
                metadata=cached_result.get('metadata', {})
            )
        
        doc = await doc_repo.get_document(document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        
        extracted_content = await doc_repo.get_extracted_content(document_id)
        
        return ProcessingResult(
            document_id=document_id,
            status="completed",
            extracted_content={
                "items": extracted_content
            },
            metadata=doc.get('metadata', {})
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting results: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "services": {
            "api": "up",
            "postgres": "up" if db_pool else "down"
        }
    }

@app.get("/")
async def read_root():
    return FileResponse("app/static/index.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)
