import hashlib
from typing import List, Dict, Any
from docling_core.transforms.chunker import HybridChunker
from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer
from transformers import AutoTokenizer
from docling_core.types import Document as DoclingDocument
import logging

logger = logging.getLogger(__name__)

class ChunkingService:
    def __init__(
        self,
        embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2",
        max_tokens: int = 512,
        merge_peers: bool = True
    ):
        self.embedding_model = embedding_model
        self.max_tokens = max_tokens
        
        hf_tokenizer = AutoTokenizer.from_pretrained(embedding_model)
        tokenizer = HuggingFaceTokenizer(
            tokenizer=hf_tokenizer,
            max_tokens=max_tokens
        )
        
        self.chunker = HybridChunker(
            tokenizer=tokenizer,
            merge_peers=merge_peers
        )
        
        logger.info(f"ChunkingService initialized with model: {embedding_model}, max_tokens: {max_tokens}")
    
    def chunk_document(self, docling_doc: DoclingDocument) -> List[Dict[str, Any]]:
        chunks = []
        
        try:
            chunk_iter = self.chunker.chunk(dl_doc=docling_doc)
            
            for idx, chunk in enumerate(chunk_iter):
                enriched_text = self.chunker.contextualize(chunk)
                
                chunk_data = {
                    "chunk_index": idx,
                    "content": enriched_text,
                    "content_hash": hashlib.sha256(enriched_text.encode()).hexdigest(),
                    "chunk_size": len(enriched_text.split()),
                    "metadata": {
                        "original_text": chunk.text,
                        "heading": chunk.meta.headings[0] if chunk.meta.headings else None,
                        "has_context": enriched_text != chunk.text
                    }
                }
                
                if hasattr(chunk.meta, 'doc_items') and chunk.meta.doc_items:
                    first_item = chunk.meta.doc_items[0]
                    if hasattr(first_item, 'prov') and first_item.prov:
                        for prov in first_item.prov:
                            if hasattr(prov, 'page_no'):
                                chunk_data["start_page"] = prov.page_no
                                chunk_data["end_page"] = prov.page_no
                                break
                
                chunks.append(chunk_data)
            
            logger.info(f"Successfully chunked document into {len(chunks)} chunks")
            return chunks
            
        except Exception as e:
            logger.error(f"Error chunking document: {str(e)}")
            raise
    
    def chunk_text(self, text: str) -> List[Dict[str, Any]]:
        from docling_core.types import Document as DoclingDocument, DoclingComponentType
        from docling_core.types.doc import TextItem, NodeItem
        
        doc = DoclingDocument(name="text_document")
        
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
        
        for para in paragraphs:
            text_item = TextItem(text=para)
            doc.add_text(parent=doc.body, text=text_item)
        
        return self.chunk_document(doc)
