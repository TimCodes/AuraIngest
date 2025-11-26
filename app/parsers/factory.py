from pathlib import Path
from typing import Optional
from .base import BaseParser
from .pdf_parser import PDFParser
from .markdown_parser import MarkdownParser


class ParserFactory:
    SUPPORTED_EXTENSIONS = {
        '.pdf': PDFParser,
        '.md': MarkdownParser,
        '.markdown': MarkdownParser,
    }
    
    @staticmethod
    def create_parser(file_path: str) -> Optional[BaseParser]:
        file_extension = Path(file_path).suffix.lower()
        
        parser_class = ParserFactory.SUPPORTED_EXTENSIONS.get(file_extension)
        if parser_class:
            return parser_class(file_path)
        
        return None
    
    @staticmethod
    def get_supported_extensions() -> list:
        return list(ParserFactory.SUPPORTED_EXTENSIONS.keys())
