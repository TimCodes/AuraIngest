# storage/repositories.py
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any, BinaryIO
from uuid import UUID
import asyncio
import aioboto3
import asyncpg
from datetime import datetime
import json
import logging
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)

class BaseRepository(ABC):
    """Abstract base repository"""
    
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
    """PostgreSQL repository implementation"""
    
    def __init__(self, connection_pool: asyncpg.Pool):
        self.pool = connection_pool
    
    @asynccontextmanager
    async def acquire(self):
        """Acquire a connection from the pool"""
        async with self.pool.acquire() as connection:
            yield connection
    
    async def create(self, table: str, entity: Dict[str, Any]) -> UUID:
        """Create a new entity"""
        columns = entity.keys()
        values = entity.values()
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
        """Get entity by ID"""
        query = f"SELECT * FROM {table} WHERE id = $1"
        
        async with self.acquire() as conn:
            row = await conn.fetchrow(query, entity_id)
            return dict(row) if row else None
    
    async def update(self, table: str, entity_id: UUID, updates: Dict[str, Any]) -> bool:
        """Update an entity"""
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
        """Delete an entity"""
        query = f"DELETE FROM {table} WHERE id = $1"
        
        async with self.acquire() as conn:
            result = await conn.execute(query, entity_id)
            return result != "DELETE 0"

class S3Repository:
    """S3/MinIO repository for file storage"""
    
    def __init__(self, endpoint_url: str, access_key: str, secret_key: str, 
                 bucket_name: str, region: str = 'us-east-1'):
        self.endpoint_url = endpoint_url
        self.access_key = access_key
        self.secret_key = secret_key
        self.bucket_name = bucket_name
        self.region = region
        self.session = aioboto3.Session()
    
    @asynccontextmanager
    async def get_client(self):
        """Get S3 client"""
        async with self.session.client(
            's3',
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
            region_name=self.region
        ) as client:
            yield client
    
    async def upload_file(self, file_data: bytes, key: str, 
                         metadata: Optional[Dict[str, str]] = None) -> str:
        """Upload file to S3"""
        async with self.get_client() as client:
            await client.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=file_data,
                Metadata=metadata or {}
            )
            return f"s3://{self.bucket_name}/{key}"
    
    async def download_file(self, key: str) -> bytes:
        """Download file from S3"""
        async with self.get_client() as client:
            response = await client.get_object(
                Bucket=self.bucket_name,
                Key=key
            )
            return await response['Body'].read()
    
    async def delete_file(self, key: str) -> bool:
        """Delete file from S3"""
        try:
            async with self.get_client() as client:
                await client.delete_object(
                    Bucket=self.bucket_name,
                    Key=key
                )
            return True
        except Exception as e:
            logger.error(f"Failed to delete S3 object {key}: {e}")
            return False
    
    async def list_files(self, prefix: str, max_keys: int = 1000) -> List[str]:
        """List files with prefix"""
        async with self.get_client() as client:
            response = await client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=prefix,
                MaxKeys=max_keys
            )
            
            if 'Contents' not in response:
                return []
            
            return [obj['Key'] for obj in response['Contents']]
    
    async def file_exists(self, key: str) -> bool:
        """Check if file exists"""
        try:
            async with self.get_client() as client:
                await client.head_object(
                    Bucket=self.bucket_name,
                    Key=key
                )
            return True
        except:
            return False
    
    def generate_key(self, doc_type: str, doc_id: UUID, filename: str) -> str:
        """Generate S3 key for document"""
        now = datetime.utcnow()
        return f"{doc_type}/{now.year}/{now.month:02d}/{now.day:02d}/{doc_id}/{filename}"

class RedisCache:
    """Redis cache for temporary data and job tracking"""
    
    def __init__(self, redis_url: str):
        import aioredis
        self.redis_url = redis_url
        self.redis = None
    
    async def connect(self):
        """Connect to Redis"""
        import aioredis
        self.redis = await aioredis.from_url(self.redis_url, decode_responses=True)
    
    async def disconnect(self):
        """Disconnect from Redis"""
        if self.redis:
            await self.redis.close()
    
    async def set_job_progress(self, job_id: str, progress: int, status: str = None):
        """Update job progress"""
        key = f"job:progress:{job_id}"
        data = {
            "progress": progress,
            "updated_at": datetime.utcnow().isoformat()
        }
        if status:
            data["status"] = status
        
        await self.redis.hset(key, mapping=data)
        await self.redis.expire(key, 86400)  # Expire after 24 hours
    
    async def get_job_progress(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get job progress"""
        key = f"job:progress:{job_id}"
        data = await self.redis.hgetall(key)
        return data if data else None
    
    async def cache_processing_result(self, doc_id: str, result: Dict[str, Any], 
                                     ttl: int = 3600):
        """Cache processing results temporarily"""
        key = f"result:{doc_id}"
        await self.redis.set(key, json.dumps(result), ex=ttl)
    
    async def get_cached_result(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Get cached processing result"""
        key = f"result:{doc_id}"
        data = await self.redis.get(key)
        return json.loads(data) if data else None
    
    async def add_to_processing_queue(self, job_data: Dict[str, Any]):
        """Add job to processing queue"""
        await self.redis.lpush("processing:queue", json.dumps(job_data))
    
    async def get_queue_size(self) -> int:
        """Get processing queue size"""
        return await self.redis.llen("processing:queue")

class DocumentRepository:
    """High-level repository for document operations"""
    
    def __init__(self, postgres_repo: PostgresRepository, 
                 s3_repo: S3Repository, 
                 redis_cache: RedisCache):
        self.postgres = postgres_repo
        self.s3 = s3_repo
        self.cache = redis_cache
    
    async def store_document(self, file_data: bytes, filename: str, 
                            file_type: str, user_id: Optional[str] = None) -> UUID:
        """Store document and create database record"""
        import hashlib
        
        # Calculate file hash
        file_hash = hashlib.sha256(file_data).hexdigest()
        
        # Check for duplicate
        async with self.postgres.acquire() as conn:
            existing = await conn.fetchrow(
                "SELECT id FROM documents WHERE file_hash = $1", 
                file_hash
            )
            if existing:
                return existing['id']
        
        # Generate document ID
        from uuid import uuid4
        doc_id = uuid4()
        
        # Upload to S3
        s3_key = self.s3.generate_key(file_type, doc_id, filename)
        await self.s3.upload_file(file_data, s3_key)
        
        # Create database record
        doc_data = {
            "id": doc_id,
            "original_filename": filename,
            "file_type": file_type,
            "file_size_bytes": len(file_data),
            "file_hash": file_hash,
            "s3_bucket": self.s3.bucket_name,
            "s3_key": s3_key,
            "user_id": user_id
        }
        
        await self.postgres.create("documents", doc_data)
        
        return doc_id
    
    async def get_document(self, doc_id: UUID) -> Optional[Dict[str, Any]]:
        """Get document metadata"""
        return await self.postgres.get("documents", doc_id)
    
    async def get_document_file(self, doc_id: UUID) -> Optional[bytes]:
        """Get document file data"""
        doc = await self.get_document(doc_id)
        if not doc:
            return None
        
        return await self.s3.download_file(doc['s3_key'])
    
    async def store_extracted_content(self, doc_id: UUID, content_type: str, 
                                     content_data: Dict[str, Any]) -> UUID:
        """Store extracted content"""
        # Store file data in S3 if present
        if 'image_data' in content_data:
            from uuid import uuid4
            content_id = uuid4()
            s3_key = f"extracted-content/{doc_id}/{content_type}/{content_id}.png"
            await self.s3.upload_file(content_data['image_data'], s3_key)
            
            content_data['s3_bucket'] = self.s3.bucket_name
            content_data['s3_key'] = s3_key
            del content_data['image_data']
        
        content_data['document_id'] = doc_id
        content_data['extraction_type'] = content_type
        
        return await self.postgres.create("extracted_content", content_data)
    
    async def get_extracted_content(self, doc_id: UUID, 
                                   content_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get extracted content for document"""
        query = "SELECT * FROM extracted_content WHERE document_id = $1"
        params = [doc_id]
        
        if content_type:
            query += " AND extraction_type = $2"
            params.append(content_type)
        
        async with self.postgres.acquire() as conn:
            rows = await conn.fetch(query, *params)
            return [dict(row) for row in rows]
    
    async def update_job_status(self, job_id: UUID, status: str, 
                               error_message: Optional[str] = None,
                               progress: Optional[int] = None):
        """Update processing job status"""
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
        
        # Also update Redis cache
        await self.cache.set_job_progress(str(job_id), progress or 0, status)