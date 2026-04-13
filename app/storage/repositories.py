from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from uuid import UUID
import asyncpg
from datetime import datetime
import json
import logging
from contextlib import asynccontextmanager
import hashlib
import os
import aiofiles

logger = logging.getLogger(__name__)

class BaseRepository(ABC):
    @abstractmethod
    async def create(self, entity: Dict[str, Any]) -> UUID:
        pass
    
    @abstractmethod
    async def get(self, entity_id: UUID) -> Optional[Dict[str, Any]]:
        pass
    
    @abstractmethod
    async def update(self, entity_id: UUID, updates: Dict[str, Any]) -> bool:
        pass
    
    @abstractmethod
    async def delete(self, entity_id: UUID) -> bool:
        pass

class PostgresRepository(BaseRepository):
    def __init__(self, connection_pool: asyncpg.Pool):
        self.pool = connection_pool
    
    @asynccontextmanager
    async def acquire(self):
        async with self.pool.acquire() as connection:
            yield connection
    
    async def create(self, table: str, entity: Dict[str, Any]) -> UUID:
        columns = list(entity.keys())
        values = list(entity.values())
        placeholders = [f"${i+1}" for i in range(len(values))]
        
        query = f"""
            INSERT INTO {table} ({', '.join(columns)})
            VALUES ({', '.join(placeholders)})
            RETURNING id
        """
        
        async with self.acquire() as conn:
            result = await conn.fetchval(query, *values)
            return result
    
    async def get(self, table: str, entity_id: UUID) -> Optional[Dict[str, Any]]:
        query = f"SELECT * FROM {table} WHERE id = $1"
        
        async with self.acquire() as conn:
            row = await conn.fetchrow(query, entity_id)
            return dict(row) if row else None
    
    async def update(self, table: str, entity_id: UUID, updates: Dict[str, Any]) -> bool:
        if not updates:
            return False
        
        set_clauses = [f"{col} = ${i+2}" for i, col in enumerate(updates.keys())]
        query = f"""
            UPDATE {table}
            SET {', '.join(set_clauses)}, updated_at = NOW()
            WHERE id = $1
        """
        
        async with self.acquire() as conn:
            result = await conn.execute(query, entity_id, *updates.values())
            return result != "UPDATE 0"
    
    async def delete(self, table: str, entity_id: UUID) -> bool:
        query = f"DELETE FROM {table} WHERE id = $1"
        
        async with self.acquire() as conn:
            result = await conn.execute(query, entity_id)
            return result != "DELETE 0"
    
    async def query(self, query: str, *args) -> List[Dict[str, Any]]:
        async with self.acquire() as conn:
            rows = await conn.fetch(query, *args)
            return [dict(row) for row in rows]

class FileStorageRepository:
    def __init__(self, base_path: str = "storage"):
        self.base_path = base_path
        os.makedirs(base_path, exist_ok=True)
    
    def generate_path(self, doc_type: str, doc_id: UUID, filename: str) -> str:
        now = datetime.utcnow()
        path = f"{self.base_path}/{doc_type}/{now.year}/{now.month:02d}/{now.day:02d}/{doc_id}"
        os.makedirs(path, exist_ok=True)
        return f"{path}/{filename}"
    
    async def upload_file(self, file_data: bytes, file_path: str) -> str:
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(file_data)
        return file_path
    
    async def download_file(self, file_path: str) -> bytes:
        async with aiofiles.open(file_path, 'rb') as f:
            return await f.read()
    
    async def delete_file(self, file_path: str) -> bool:
        try:
            os.remove(file_path)
            return True
        except Exception as e:
            logger.error(f"Failed to delete file {file_path}: {e}")
            return False
    
    def file_exists(self, file_path: str) -> bool:
        return os.path.exists(file_path)

class InMemoryCache:
    def __init__(self):
        self._cache: Dict[str, Any] = {}
        logger.info("Using in-memory cache (Redis not configured)")
    
    async def connect(self):
        pass
    
    async def disconnect(self):
        self._cache.clear()
    
    async def set_job_progress(self, job_id: str, progress: int, status: str = None):
        key = f"job:progress:{job_id}"
        data = {
            "progress": progress,
            "updated_at": datetime.utcnow().isoformat()
        }
        if status:
            data["status"] = status
        self._cache[key] = data
    
    async def get_job_progress(self, job_id: str) -> Optional[Dict[str, Any]]:
        key = f"job:progress:{job_id}"
        return self._cache.get(key)
    
    async def cache_processing_result(self, doc_id: str, result: Dict[str, Any], ttl: int = 3600):
        key = f"result:{doc_id}"
        self._cache[key] = result
    
    async def get_cached_result(self, doc_id: str) -> Optional[Dict[str, Any]]:
        key = f"result:{doc_id}"
        return self._cache.get(key)
    
    async def add_to_processing_queue(self, job_data: Dict[str, Any]):
        if "processing:queue" not in self._cache:
            self._cache["processing:queue"] = []
        self._cache["processing:queue"].append(job_data)
    
    async def get_queue_size(self) -> int:
        return len(self._cache.get("processing:queue", []))

class DocumentRepository:
    def __init__(self, postgres_repo: PostgresRepository, 
                 storage_repo: FileStorageRepository, 
                 cache: InMemoryCache):
        self.postgres = postgres_repo
        self.storage = storage_repo
        self.cache = cache
    
    async def store_document(self, file_data: bytes, filename: str, 
                            file_type: str, user_id: Optional[str] = None) -> UUID:
        file_hash = hashlib.sha256(file_data).hexdigest()
        
        async with self.postgres.acquire() as conn:
            existing = await conn.fetchrow(
                "SELECT id FROM documents WHERE file_hash = $1", 
                file_hash
            )
            if existing:
                return existing['id']
        
        from uuid import uuid4
        doc_id = uuid4()
        
        storage_path = self.storage.generate_path(file_type, doc_id, filename)
        await self.storage.upload_file(file_data, storage_path)
        
        doc_data = {
            "id": doc_id,
            "original_filename": filename,
            "file_type": file_type,
            "file_size_bytes": len(file_data),
            "file_hash": file_hash,
            "storage_path": storage_path,
            "user_id": user_id
        }
        
        await self.postgres.create("documents", doc_data)
        return doc_id
    
    async def get_document(self, doc_id: UUID) -> Optional[Dict[str, Any]]:
        return await self.postgres.get("documents", doc_id)

    async def list_documents(self) -> List[Dict[str, Any]]:
        query = "SELECT * FROM documents ORDER BY created_at DESC"
        async with self.postgres.acquire() as conn:
            rows = await conn.fetch(query)
            return [dict(row) for row in rows]

    async def delete_document(self, doc_id: UUID) -> bool:
        doc = await self.get_document(doc_id)
        if not doc:
            return False
        return await self.postgres.delete("documents", doc_id)
    
    async def get_document_file(self, doc_id: UUID) -> Optional[bytes]:
        doc = await self.get_document(doc_id)
        if not doc:
            return None
        return await self.storage.download_file(doc['storage_path'])
    
    async def store_extracted_content(self, doc_id: UUID, content_type: str, 
                                     content_data: Dict[str, Any]) -> UUID:
        import json
        
        if 'image_data' in content_data:
            from uuid import uuid4
            content_id = uuid4()
            file_path = self.storage.generate_path("extracted-content", content_id, f"{content_type}.png")
            await self.storage.upload_file(content_data['image_data'], file_path)
            
            content_data['storage_path'] = file_path
            del content_data['image_data']
        
        # Convert metadata dict to JSON string for JSONB column
        if 'metadata' in content_data and isinstance(content_data['metadata'], dict):
            content_data['metadata'] = json.dumps(content_data['metadata'])
        
        content_data['document_id'] = doc_id
        content_data['extraction_type'] = content_type
        
        return await self.postgres.create("extracted_content", content_data)
    
    async def get_extracted_content(self, doc_id: UUID, 
                                   content_type: Optional[str] = None) -> List[Dict[str, Any]]:
        query = "SELECT * FROM extracted_content WHERE document_id = $1"
        params = [doc_id]
        
        if content_type:
            query += " AND extraction_type = $2"
            params.append(content_type)
        
        return await self.postgres.query(query, *params)
    
    async def create_job(self, document_id: UUID, celery_task_id: Optional[str] = None) -> UUID:
        from uuid import uuid4
        job_id = uuid4()
        
        job_data = {
            "id": job_id,
            "document_id": document_id,
            "celery_task_id": celery_task_id,
            "status": "queued",
            "progress_percentage": 0
        }
        
        await self.postgres.create("processing_jobs", job_data)
        return job_id
    
    async def update_job_status(self, job_id: UUID, status: str, 
                               error_message: Optional[str] = None,
                               progress: Optional[int] = None):
        updates = {"status": status}
        
        if error_message:
            updates["error_message"] = error_message
        
        if progress is not None:
            updates["progress_percentage"] = progress
        
        if status == "processing" and "started_at" not in updates:
            updates["started_at"] = datetime.utcnow()
        elif status in ["completed", "failed"]:
            updates["completed_at"] = datetime.utcnow()
        
        await self.postgres.update("processing_jobs", job_id, updates)
        await self.cache.set_job_progress(str(job_id), progress or 0, status)
    
    async def get_job(self, job_id: UUID) -> Optional[Dict[str, Any]]:
        return await self.postgres.get("processing_jobs", job_id)
    
    async def store_chunk(self, document_id: UUID, chunk_data: Dict[str, Any]) -> UUID:
        from uuid import uuid4
        import json
        
        chunk_id = uuid4()
        
        # Convert metadata dict to JSON string for JSONB column
        if 'metadata' in chunk_data and isinstance(chunk_data['metadata'], dict):
            chunk_data['metadata'] = json.dumps(chunk_data['metadata'])
        
        chunk_data['id'] = chunk_id
        chunk_data['document_id'] = document_id
        
        await self.postgres.create("document_chunks", chunk_data)
        return chunk_id
    
    async def store_embedding(self, chunk_id: UUID, embedding_model: str, 
                             embedding_vector: List[float], metadata: Dict[str, Any] = None) -> UUID:
        from uuid import uuid4
        import json
        
        async with self.postgres.acquire() as conn:
            await conn.execute("SET enable_seqscan = OFF;")
            
            embedding_id = uuid4()
            metadata_json = json.dumps(metadata or {})
            
            query = """
                INSERT INTO embeddings (id, chunk_id, embedding_model, embedding, metadata)
                VALUES ($1, $2, $3, $4::vector, $5)
                RETURNING id
            """
            
            vector_str = '[' + ','.join(str(x) for x in embedding_vector) + ']'
            
            result = await conn.fetchval(
                query, 
                embedding_id,
                chunk_id, 
                embedding_model, 
                vector_str,
                metadata_json
            )
            return result
    
    async def get_chunks_by_document(self, document_id: UUID) -> List[Dict[str, Any]]:
        import json
        
        query = "SELECT * FROM document_chunks WHERE document_id = $1 ORDER BY chunk_index"
        chunks = await self.postgres.query(query, document_id)
        
        for chunk in chunks:
            if chunk.get('metadata') and isinstance(chunk['metadata'], str):
                chunk['metadata'] = json.loads(chunk['metadata'])
        
        return chunks
    
    async def delete_chunks_by_document(self, document_id: UUID) -> None:
        async with self.postgres.acquire() as conn:
            await conn.execute(
                "DELETE FROM embeddings WHERE chunk_id IN (SELECT id FROM document_chunks WHERE document_id = $1)",
                document_id
            )
            await conn.execute(
                "DELETE FROM document_chunks WHERE document_id = $1",
                document_id
            )
    
    async def semantic_search(self, query_embedding: List[float], 
                             embedding_model: str,
                             limit: int = 5,
                             similarity_threshold: float = 0.5) -> List[Dict[str, Any]]:
        import json
        
        async with self.postgres.acquire() as conn:
            vector_str = '[' + ','.join(str(x) for x in query_embedding) + ']'
            
            query = """
                SELECT 
                    e.chunk_id,
                    c.document_id,
                    c.content,
                    c.start_page,
                    c.end_page,
                    c.metadata,
                    1 - (e.embedding <=> $1::vector) as similarity_score
                FROM embeddings e
                JOIN document_chunks c ON e.chunk_id = c.id
                WHERE e.embedding_model = $2
                    AND 1 - (e.embedding <=> $1::vector) >= $3
                ORDER BY e.embedding <=> $1::vector
                LIMIT $4
            """
            
            rows = await conn.fetch(query, vector_str, embedding_model, similarity_threshold, limit)
            results = []
            for row in rows:
                result = dict(row)
                if result.get('metadata') and isinstance(result['metadata'], str):
                    result['metadata'] = json.loads(result['metadata'])
                results.append(result)
            return results
