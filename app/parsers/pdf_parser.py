import PyPDF2
import pdfplumber
import fitz
from typing import Dict, Any, List, Tuple
from io import BytesIO
from PIL import Image
import logging
from .base import BaseParser

logger = logging.getLogger(__name__)

class PDFParser(BaseParser):
    def extract_text(self) -> str:
        text_content = []
        
        try:
            with pdfplumber.open(self.file_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    try:
                        page_text = page.extract_text()
                        if page_text:
                            text_content.append(f"--- Page {page_num} ---\n{page_text}")
                    except Exception as e:
                        logger.error(f"Error extracting text from page {page_num}: {e}")
                        text_content.append(self._extract_text_pypdf2(page_num))
        except Exception as e:
            logger.error(f"pdfplumber failed, falling back to PyPDF2: {e}")
            return self._extract_all_text_pypdf2()
        
        return "\n\n".join(text_content)
    
    def _extract_text_pypdf2(self, page_num: int) -> str:
        try:
            with open(self.file_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                if page_num <= len(reader.pages):
                    page = reader.pages[page_num - 1]
                    return page.extract_text()
        except Exception as e:
            logger.error(f"PyPDF2 extraction failed for page {page_num}: {e}")
        return ""
    
    def _extract_all_text_pypdf2(self) -> str:
        text_content = []
        try:
            with open(self.file_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                for page_num, page in enumerate(reader.pages, 1):
                    text = page.extract_text()
                    if text:
                        text_content.append(f"--- Page {page_num} ---\n{text}")
        except Exception as e:
            logger.error(f"Complete PyPDF2 extraction failed: {e}")
        
        return "\n\n".join(text_content)
    
    def extract_images(self) -> List[Tuple[bytes, Dict[str, Any]]]:
        images = []
        
        try:
            pdf_document = fitz.open(self.file_path)
            
            for page_num in range(len(pdf_document)):
                page = pdf_document[page_num]
                image_list = page.get_images()
                
                for img_index, img in enumerate(image_list):
                    try:
                        xref = img[0]
                        pix = fitz.Pixmap(pdf_document, xref)
                        
                        if pix.n - pix.alpha < 4:
                            img_bytes = pix.tobytes("png")
                        else:
                            pix = fitz.Pixmap(fitz.csRGB, pix)
                            img_bytes = pix.tobytes("png")
                        
                        metadata = {
                            "page_number": page_num + 1,
                            "image_index": img_index,
                            "width": pix.width,
                            "height": pix.height
                        }
                        
                        images.append((img_bytes, metadata))
                        pix = None
                        
                    except Exception as e:
                        logger.error(f"Error extracting image {img_index} from page {page_num}: {e}")
            
            pdf_document.close()
            
        except Exception as e:
            logger.error(f"Error extracting images from PDF: {e}")
        
        return images
    
    def get_metadata(self) -> Dict[str, Any]:
        metadata = {
            "file_path": str(self.file_path),
            "file_hash": self.file_hash
        }
        
        try:
            with open(self.file_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                metadata["page_count"] = len(reader.pages)
                
                if reader.metadata:
                    metadata["title"] = reader.metadata.get('/Title', '')
                    metadata["author"] = reader.metadata.get('/Author', '')
                    metadata["subject"] = reader.metadata.get('/Subject', '')
                    metadata["creator"] = reader.metadata.get('/Creator', '')
        except Exception as e:
            logger.error(f"Error extracting PDF metadata: {e}")
        
        return metadata
