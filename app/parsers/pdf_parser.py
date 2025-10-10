from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling_core.types.doc import PictureItem
from typing import Dict, Any, List, Tuple
from PIL import Image
import logging
import io
from .base import BaseParser

logger = logging.getLogger(__name__)

class PDFParser(BaseParser):
    def __init__(self, file_path: str):
        super().__init__(file_path)
        self._converter = None
        self._result = None
    
    def _get_converter(self):
        """Lazy initialization of DocumentConverter with image generation enabled"""
        if self._converter is None:
            # Configure pipeline to generate images for pictures
            pipeline_options = PdfPipelineOptions()
            pipeline_options.generate_picture_images = True
            pipeline_options.images_scale = 2.0  # Higher resolution
            
            self._converter = DocumentConverter(
                format_options={
                    InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
                }
            )
        return self._converter
    
    def _get_result(self):
        """Lazy conversion of PDF document"""
        if self._result is None:
            converter = self._get_converter()
            self._result = converter.convert(str(self.file_path))
        return self._result
    
    def extract_text(self) -> str:
        """Extract text using docling's DocumentConverter"""
        try:
            result = self._get_result()
            
            # Export to markdown format for structured text
            text_content = result.document.export_to_markdown()
            
            if not text_content:
                logger.warning(f"No text content extracted from {self.file_path}")
                return ""
            
            logger.info(f"Successfully extracted {len(text_content)} characters from PDF")
            return text_content
            
        except Exception as e:
            logger.error(f"Error extracting text with docling: {e}")
            return ""
    
    def extract_images(self) -> List[Tuple[bytes, Dict[str, Any]]]:
        """Extract images using docling's picture extraction"""
        images = []
        
        try:
            result = self._get_result()
            doc = result.document
            
            picture_counter = 0
            # Iterate through all document elements
            for element, _level in doc.iterate_items():
                # Check if element is a picture
                if isinstance(element, PictureItem):
                    try:
                        picture_counter += 1
                        # Get PIL image from the element
                        pil_image = element.get_image(doc)
                        
                        if pil_image:
                            # Convert PIL Image to bytes
                            img_byte_arr = io.BytesIO()
                            pil_image.save(img_byte_arr, format='PNG')
                            img_bytes = img_byte_arr.getvalue()
                            
                            # Create metadata
                            # Try to get page number from element if available
                            page_num = getattr(element, 'page_no', picture_counter)
                            
                            metadata = {
                                "page_number": page_num,
                                "image_index": picture_counter - 1,
                                "width": pil_image.width,
                                "height": pil_image.height
                            }
                            
                            images.append((img_bytes, metadata))
                            logger.info(f"Extracted picture {picture_counter}")
                    except Exception as e:
                        logger.error(f"Error extracting picture {picture_counter}: {e}")
            
            logger.info(f"Total images extracted: {len(images)}")
            
        except Exception as e:
            logger.error(f"Error extracting images with docling: {e}")
        
        return images
    
    def get_metadata(self) -> Dict[str, Any]:
        """Extract PDF metadata using docling"""
        metadata = {
            "file_path": str(self.file_path),
            "file_hash": self.file_hash
        }
        
        try:
            result = self._get_result()
            doc = result.document
            
            # Get basic metadata
            metadata["page_count"] = len(doc.pages)
            
            # Get document metadata if available
            if hasattr(doc, 'metadata') and doc.metadata:
                metadata["title"] = getattr(doc.metadata, 'title', '')
                metadata["author"] = getattr(doc.metadata, 'author', '')
                metadata["subject"] = getattr(doc.metadata, 'subject', '')
                metadata["creator"] = getattr(doc.metadata, 'creator', '')
            
            # Add docling-specific metadata
            if hasattr(result, 'status'):
                metadata["conversion_status"] = str(result.status)
            
            logger.info(f"Extracted metadata for {self.file_path}")
            
        except Exception as e:
            logger.error(f"Error extracting PDF metadata with docling: {e}")
        
        return metadata
