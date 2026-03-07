from typing import Dict, Any, List, Tuple
from pathlib import Path
import logging
import re
from datetime import datetime

from .base import BaseParser

logger = logging.getLogger(__name__)


class MarkdownParser(BaseParser):
    def __init__(self, file_path: str):
        super().__init__(file_path)
        self._content = None
    
    def _get_content(self) -> str:
        if self._content is None:
            try:
                with open(self.file_path, 'r', encoding='utf-8') as f:
                    self._content = f.read()
            except UnicodeDecodeError:
                with open(self.file_path, 'r', encoding='latin-1') as f:
                    self._content = f.read()
        return self._content
    
    def extract_text(self) -> str:
        try:
            content = self._get_content()
            
            if not content:
                logger.warning(f"No text content in {self.file_path}")
                return ""
            
            logger.info(f"Successfully extracted {len(content)} characters from Markdown")
            return content
            
        except Exception as e:
            logger.error(f"Error extracting text from Markdown: {e}")
            return ""
    
    def extract_images(self) -> List[Tuple[bytes, Dict[str, Any]]]:
        images = []
        try:
            content = self._get_content()
            
            image_pattern = r'!\[([^\]]*)\]\(([^)]+)\)'
            matches = re.findall(image_pattern, content)
            
            for idx, (alt_text, image_path) in enumerate(matches):
                if image_path.startswith(('http://', 'https://')):
                    continue
                
                full_path = (self.file_path.parent / image_path).resolve()
                base_dir = self.file_path.parent.resolve()
                if not str(full_path).startswith(str(base_dir)):
                    logger.warning(f"Blocked path traversal attempt: {image_path}")
                    continue
                
                if full_path.exists():
                    try:
                        with open(full_path, 'rb') as img_file:
                            image_data = img_file.read()
                            metadata = {
                                'index': idx,
                                'alt_text': alt_text,
                                'original_path': image_path,
                                'format': Path(image_path).suffix.lower().lstrip('.')
                            }
                            images.append((image_data, metadata))
                            logger.info(f"Extracted image: {image_path}")
                    except Exception as e:
                        logger.warning(f"Failed to read image {image_path}: {e}")
            
            logger.info(f"Found {len(images)} local images in Markdown")
            return images
            
        except Exception as e:
            logger.error(f"Error extracting images from Markdown: {e}")
            return []
    
    def get_metadata(self) -> Dict[str, Any]:
        try:
            content = self._get_content()
            file_stat = self.file_path.stat()
            
            title = None
            title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
            if title_match:
                title = title_match.group(1).strip()
            
            headings = re.findall(r'^#{1,6}\s+(.+)$', content, re.MULTILINE)
            
            links = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', content)
            
            code_blocks = re.findall(r'```(\w*)\n', content)
            
            word_count = len(content.split())
            line_count = len(content.splitlines())
            
            metadata = {
                'filename': self.file_path.name,
                'title': title,
                'file_size_bytes': file_stat.st_size,
                'created_at': datetime.fromtimestamp(file_stat.st_ctime).isoformat(),
                'modified_at': datetime.fromtimestamp(file_stat.st_mtime).isoformat(),
                'word_count': word_count,
                'line_count': line_count,
                'heading_count': len(headings),
                'link_count': len(links),
                'code_block_languages': list(set(code_blocks)) if code_blocks else [],
                'file_hash': self.file_hash
            }
            
            logger.info(f"Extracted metadata from Markdown: {metadata}")
            return metadata
            
        except Exception as e:
            logger.error(f"Error getting Markdown metadata: {e}")
            return {
                'filename': self.file_path.name,
                'error': str(e)
            }
