# parsers/base.py
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Tuple
import hashlib
from pathlib import Path

class BaseParser(ABC):
    """Abstract base class for all document parsers"""
    
    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self.file_hash = self._calculate_hash()
    
    def _calculate_hash(self) -> str:
        """Calculate SHA-256 hash of the file"""
        sha256_hash = hashlib.sha256()
        with open(self.file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    
    @abstractmethod
    def extract_text(self) -> str:
        """Extract text content from the document"""
        pass
    
    @abstractmethod
    def extract_images(self) -> List[Tuple[bytes, Dict[str, Any]]]:
        """Extract images from the document
        Returns: List of tuples (image_bytes, metadata)
        """
        pass
    
    @abstractmethod
    def get_metadata(self) -> Dict[str, Any]:
        """Extract document metadata"""
        pass

# parsers/pdf_parser.py
import PyPDF2
import pdfplumber
import fitz  # PyMuPDF for better image extraction
from typing import Dict, Any, List, Tuple
from io import BytesIO
from PIL import Image
import logging

logger = logging.getLogger(__name__)

class PDFParser(BaseParser):
    """Parser for PDF documents using multiple libraries for robustness"""
    
    def extract_text(self) -> str:
        """Extract text using pdfplumber for better table handling"""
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
                        # Fallback to PyPDF2
                        text_content.append(self._extract_text_pypdf2(page_num))
        except Exception as e:
            logger.error(f"pdfplumber failed, falling back to PyPDF2: {e}")
            return self._extract_all_text_pypdf2()
        
        return "\n\n".join(text_content)
    
    def _extract_text_pypdf2(self, page_num: int) -> str:
        """Fallback text extraction using PyPDF2"""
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
        """Extract all text using PyPDF2"""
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
        """Extract images using PyMuPDF (fitz)"""
        images = []
        
        try:
            pdf_document = fitz.open(self.file_path)
            
            for page_num in range(len(pdf_document)):
                page = pdf_document[page_num]
                image_list = page.get_images()
                
                for img_index, img in enumerate(image_list):
                    try:
                        # Extract image
                        xref = img[0]
                        pix = fitz