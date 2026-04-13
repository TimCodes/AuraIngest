from contextlib import asynccontextmanager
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

from app.models import (
    UploadResponse, JobStatus, ProcessingResult,
    ChunkAndEmbedResponse, SemanticSearchResponse, SearchResult,
    WebCrawlRequest, WebCrawlResponse, MultiUrlCrawlRequest, MultiUrlCrawlResponse,
    SaveCrawledContentRequest
)
from app.storage.repositories import PostgresRepository, FileStorageRepository, InMemoryCache, DocumentRepository
from app.tasks.processor import process_document
from app.config import settings
from app.services.chunking_service import ChunkingService
from app.services.embedding_service import EmbeddingService
from app.services.crawl_service import WebCrawlService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

db_pool: asyncpg.Pool = None
doc_repo: DocumentRepository = None
chunking_service: ChunkingService = None
embedding_service: EmbeddingService = None
crawl_service: WebCrawlService = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global db_pool, doc_repo, chunking_service, embedding_service, crawl_service
    logger.info("Starting PDF Ingestion API")
    
    db_pool = await asyncpg.create_pool(settings.DATABASE_URL)
    postgres_repo = PostgresRepository(db_pool)
    storage_repo = FileStorageRepository()
    cache = InMemoryCache()
    await cache.connect()
    
    doc_repo = DocumentRepository(postgres_repo, storage_repo, cache)
    
    chunking_service = ChunkingService(
        embedding_model=settings.EMBEDDING_MODEL,
        max_tokens=settings.EMBEDDING_MAX_TOKENS
    )
    embedding_service = EmbeddingService(
        model_name=settings.EMBEDDING_MODEL,
        batch_size=settings.EMBEDDING_BATCH_SIZE
    )
    crawl_service = WebCrawlService()
    
    async with db_pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT format_type(a.atttypid, a.atttypmod) as col_type "
            "FROM pg_attribute a JOIN pg_class c ON a.attrelid = c.oid "
            "WHERE c.relname = 'embeddings' AND a.attname = 'embedding'"
        )
        if row:
            db_vector_type = row['col_type']
            model_dim = embedding_service.get_dimension()
            expected_type = f"vector({model_dim})"
            if db_vector_type != expected_type:
                logger.error(
                    f"Embedding dimension mismatch: database has {db_vector_type} "
                    f"but model produces {expected_type}. "
                    f"Run: ALTER TABLE embeddings ALTER COLUMN embedding TYPE vector({model_dim});"
                )
                raise RuntimeError(
                    f"Embedding dimension mismatch: DB={db_vector_type}, model={expected_type}"
                )
            logger.info(f"Embedding dimension validated: {expected_type}")
    
    logger.info("Database connection pool and services initialized")
    yield
    logger.info("Shutting down PDF Ingestion API")
    if db_pool:
        await db_pool.close()

app = FastAPI(title="PDF Ingestion API", version="1.0.0", lifespan=lifespan)

app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/api/v1/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    file_extension = Path(file.filename).suffix.lower()
    
    if file_extension not in settings.SUPPORTED_UPLOAD_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file_extension}. Supported formats: {', '.join(settings.SUPPORTED_UPLOAD_FORMATS)}"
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

@app.post("/api/v1/chunk-and-embed/{document_id}", response_model=ChunkAndEmbedResponse)
async def chunk_and_embed_document(document_id: UUID):
    try:
        doc = await doc_repo.get_document(document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        
        extracted_content = await doc_repo.get_extracted_content(document_id, "text")
        
        if not extracted_content:
            raise HTTPException(
                status_code=400,
                detail="No text content found for this document. Please process the document first."
            )
        
        existing_chunks = await doc_repo.get_chunks_by_document(document_id)
        if existing_chunks:
            logger.info(f"Deleting {len(existing_chunks)} existing chunks for document {document_id}")
            await doc_repo.delete_chunks_by_document(document_id)
        
        full_text = "\n\n".join([item.get('content_text', '') for item in extracted_content if item.get('content_text')])
        
        chunks = chunking_service.chunk_text(full_text)
        
        logger.info(f"Chunking document {document_id}: {len(chunks)} chunks created")
        
        chunk_ids = []
        for chunk_data in chunks:
            chunk_id = await doc_repo.store_chunk(document_id, chunk_data)
            chunk_ids.append(chunk_id)
        
        chunk_contents = [chunk['content'] for chunk in chunks]
        embeddings = embedding_service.encode(chunk_contents)
        
        embedding_model = embedding_service.model_name
        for chunk_id, embedding in zip(chunk_ids, embeddings):
            await doc_repo.store_embedding(
                chunk_id=chunk_id,
                embedding_model=embedding_model,
                embedding_vector=embedding.tolist()
            )
        
        logger.info(f"Successfully embedded {len(chunks)} chunks for document {document_id}")
        
        return ChunkAndEmbedResponse(
            document_id=document_id,
            total_chunks=len(chunks),
            embedding_model=embedding_model,
            embedding_dimension=embedding_service.get_dimension(),
            status="completed",
            message=f"Successfully chunked and embedded document into {len(chunks)} chunks"
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error chunking and embedding document: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/search", response_model=SemanticSearchResponse)
async def semantic_search(
    query: str,
    limit: int = 5,
    similarity_threshold: float = 0.3
):
    try:
        if not query or not query.strip():
            raise HTTPException(status_code=400, detail="Query cannot be empty")
        
        query_embedding = embedding_service.encode_single(query)
        
        results = await doc_repo.semantic_search(
            query_embedding=query_embedding.tolist(),
            embedding_model=embedding_service.model_name,
            limit=limit,
            similarity_threshold=similarity_threshold
        )
        
        search_results = [
            SearchResult(
                chunk_id=result['chunk_id'],
                document_id=result['document_id'],
                content=result['content'],
                similarity_score=float(result['similarity_score']),
                page_number=result.get('start_page'),
                metadata=result.get('metadata', {})
            )
            for result in results
        ]
        
        return SemanticSearchResponse(
            query=query,
            results=search_results,
            total_results=len(search_results)
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error performing semantic search: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/v1/crawl", response_model=WebCrawlResponse)
async def crawl_webpage(request: WebCrawlRequest):
    """Crawl a single web page and return markdown content."""
    try:
        if not request.url or not request.url.strip():
            raise HTTPException(status_code=400, detail="URL cannot be empty")
        
        if not request.url.startswith(('http://', 'https://')):
            raise HTTPException(status_code=400, detail="URL must start with http:// or https://")
        
        result = await crawl_service.crawl_url(
            url=request.url,
            wait_for_selector=request.wait_for_selector,
            execute_js=request.execute_js,
            timeout=request.timeout
        )
        
        return WebCrawlResponse(
            success=result["success"],
            url=result["url"],
            markdown=result.get("markdown"),
            html=result.get("html"),
            cleaned_html=result.get("cleaned_html"),
            title=result.get("title"),
            error=result.get("error"),
            metadata=result.get("metadata", {})
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error crawling webpage: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/crawl/batch", response_model=MultiUrlCrawlResponse)
async def crawl_multiple_webpages(request: MultiUrlCrawlRequest):
    """Crawl multiple web pages in parallel and return markdown content."""
    try:
        if not request.urls or len(request.urls) == 0:
            raise HTTPException(status_code=400, detail="URLs list cannot be empty")
        
        if len(request.urls) > 10:
            raise HTTPException(status_code=400, detail="Maximum 10 URLs allowed per batch request")
        
        for url in request.urls:
            if not url.startswith(('http://', 'https://')):
                raise HTTPException(status_code=400, detail=f"Invalid URL: {url}. Must start with http:// or https://")
        
        results = await crawl_service.crawl_multiple_urls(
            urls=request.urls,
            wait_for_selector=request.wait_for_selector,
            execute_js=request.execute_js,
            timeout=request.timeout
        )
        
        crawl_responses = [
            WebCrawlResponse(
                success=r["success"],
                url=r.get("url", ""),
                markdown=r.get("markdown"),
                html=r.get("html"),
                cleaned_html=r.get("cleaned_html"),
                title=r.get("title"),
                error=r.get("error"),
                metadata=r.get("metadata", {})
            )
            for r in results
        ]
        
        successful = sum(1 for r in crawl_responses if r.success)
        failed = len(crawl_responses) - successful
        
        return MultiUrlCrawlResponse(
            results=crawl_responses,
            total_urls=len(request.urls),
            successful=successful,
            failed=failed
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error crawling multiple webpages: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/crawl/save", response_model=UploadResponse)
async def save_crawled_content(
    request: SaveCrawledContentRequest,
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Save crawled markdown content as a document for processing."""
    try:
        if not request.markdown_content or not request.markdown_content.strip():
            raise HTTPException(status_code=400, detail="Markdown content cannot be empty")
        
        safe_title = "".join(c for c in request.title if c.isalnum() or c in (' ', '-', '_')).strip()
        if not safe_title:
            safe_title = "crawled_content"
        filename = f"{safe_title}.md"
        
        content_with_metadata = f"""---
source_url: {request.source_url}
title: {request.title}
crawled_at: {datetime.utcnow().isoformat()}
---

{request.markdown_content}
"""
        
        content_bytes = content_with_metadata.encode('utf-8')
        
        with tempfile.NamedTemporaryFile(delete=False, suffix='.md') as tmp_file:
            async with aiofiles.open(tmp_file.name, 'wb') as f:
                await f.write(content_bytes)
            temp_path = tmp_file.name
        
        document_id = await doc_repo.store_document(
            content_bytes,
            filename,
            'md',
            None
        )
        
        job_id = await doc_repo.create_job(document_id)
        
        background_tasks.add_task(process_document, job_id, temp_path, doc_repo)
        
        logger.info(f"Saved crawled content from {request.source_url} as document {document_id}")
        
        return UploadResponse(
            document_id=document_id,
            job_id=job_id,
            status="queued",
            message=f"Crawled content saved as '{filename}' and queued for processing"
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error saving crawled content: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/documents")
async def list_documents():
    try:
        documents = await doc_repo.list_documents()
        result = []
        for doc in documents:
            jobs_query = "SELECT * FROM processing_jobs WHERE document_id = $1 ORDER BY created_at DESC LIMIT 1"
            async with db_pool.acquire() as conn:
                job = await conn.fetchrow(jobs_query, doc['id'])
            status = "completed"
            if job:
                status = job['status']
            result.append({
                "id": str(doc['id']),
                "original_filename": doc['original_filename'],
                "file_type": doc['file_type'],
                "file_size_bytes": doc['file_size_bytes'],
                "created_at": doc['created_at'].isoformat() if doc.get('created_at') else None,
                "status": status,
                "metadata": doc.get('metadata', {}),
            })
        return {"documents": result, "total": len(result)}
    except Exception as e:
        logger.error(f"Error listing documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/v1/documents/{document_id}")
async def delete_document(document_id: UUID):
    try:
        deleted = await doc_repo.delete_document(document_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Document not found")
        return {"message": "Document deleted successfully", "document_id": str(document_id)}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting document: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "services": {
            "api": "up",
            "postgres": "up" if db_pool else "down",
            "crawl": "up" if crawl_service else "down"
        }
    }

@app.get("/")
async def read_root():
    return FileResponse(
        "app/static/index.html",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"}
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)
