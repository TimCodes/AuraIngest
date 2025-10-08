import logging
from typing import Dict, Any
from uuid import UUID
import asyncio
import os

from app.parsers.factory import ParserFactory
from app.preprocessing.pipeline import PreprocessingPipeline
from app.storage.repositories import DocumentRepository

logger = logging.getLogger(__name__)

async def process_document(job_id: UUID, file_path: str, doc_repo: DocumentRepository) -> Dict[str, Any]:
    try:
        job = await doc_repo.get_job(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")
        
        document_id = job['document_id']
        
        await doc_repo.update_job_status(job_id, 'processing', progress=10)
        
        parser = ParserFactory.create_parser(file_path)
        if not parser:
            raise ValueError(f"Unsupported file type for {file_path}")
        
        text_content = parser.extract_text()
        images = parser.extract_images()
        metadata = parser.get_metadata()
        
        await doc_repo.update_job_status(job_id, 'processing', progress=40)
        
        pipeline_data = {
            'text': text_content,
            'images': images,
            'metadata': metadata,
            'document_id': str(document_id)
        }
        
        pipeline = PreprocessingPipeline().build_default_pipeline()
        processed_data = pipeline.process(pipeline_data)
        
        await doc_repo.update_job_status(job_id, 'processing', progress=70)
        
        results = await _store_processing_results(doc_repo, document_id, processed_data)
        
        await doc_repo.update_job_status(job_id, 'completed', progress=100)
        
        await doc_repo.cache.cache_processing_result(str(document_id), results)
        
        return {
            'document_id': str(document_id),
            'status': 'completed',
            'extracted_text_length': len(text_content),
            'images_extracted': len(images),
            'metadata': metadata
        }
    
    except Exception as e:
        logger.error(f"Document processing failed for job {job_id}: {e}")
        await doc_repo.update_job_status(
            job_id, 
            'failed', 
            error_message=str(e)
        )
        raise
    
    finally:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                logger.info(f"Cleaned up temporary file: {file_path}")
            except Exception as e:
                logger.warning(f"Failed to remove temporary file {file_path}: {e}")

async def _store_processing_results(doc_repo: DocumentRepository, 
                                   doc_id: UUID, 
                                   processed_data: Dict[str, Any]) -> Dict[str, Any]:
    results = {
        'text_content': [],
        'images': []
    }
    
    if 'cleaned_text' in processed_data:
        content_id = await doc_repo.store_extracted_content(
            doc_id,
            'text',
            {'content_text': processed_data['cleaned_text']}
        )
        results['text_content'].append(str(content_id))
    
    for img_data, img_metadata in processed_data.get('images', []):
        img_id = await doc_repo.store_extracted_content(
            doc_id,
            'image',
            {
                'image_data': img_data,
                'metadata': img_metadata,
                'page_number': img_metadata.get('page_number')
            }
        )
        results['images'].append(str(img_id))
    
    return results
