from abc import ABC, abstractmethod
from typing import Dict, Any, List, Tuple
import hashlib
from pathlib import Path

class BaseParser(ABC):
    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self.file_hash = self._calculate_hash()
    
    def _calculate_hash(self) -> str:
        sha256_hash = hashlib.sha256()
        with open(self.file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    
    @abstractmethod
    def extract_text(self) -> str:
        pass
    
    @abstractmethod
    def extract_images(self) -> List[Tuple[bytes, Dict[str, Any]]]:
        pass
    
    @abstractmethod
    def get_metadata(self) -> Dict[str, Any]:
        pass
