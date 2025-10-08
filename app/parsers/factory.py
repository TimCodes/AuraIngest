from pathlib import Path
from typing import Optional
from .base import BaseParser
from .pdf_parser import PDFParser

class ParserFactory:
    @staticmethod
    def create_parser(file_path: str) -> Optional[BaseParser]:
        file_extension = Path(file_path).suffix.lower()
        
        if file_extension == '.pdf':
            return PDFParser(file_path)
        
        return None
