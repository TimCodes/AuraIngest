# rag/chunking.py
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass
import hashlib
import re
import nltk
from nltk.tokenize import sent_tokenize, word_tokenize
import tiktoken
from abc import ABC, abstractmethod
import logging

# Download required NLTK data
nltk.download('punkt', quiet=True)

logger = logging.getLogger(__name__)

@dataclass
class ChunkMetadata:
    """Metadata for a document chunk"""
    chunk_index: int
    start_char: int
    end_char: int
    start_page: Optional[int] = None
    end_page: Optional[int] = None
    chunk_type: str = "text"  # 'text', 'table', 'list', 'code'
    heading: Optional[str] = None
    section: Optional[str] = None
    tokens: Optional[int] = None

@dataclass
class DocumentChunk:
    """Represents a single chunk of a document"""
    content: str
    metadata: ChunkMetadata
    content_hash: str
    
    def __post_init__(self):
        if not self.content_hash:
            self.content_hash = hashlib.sha256(self.content.encode()).hexdigest()

class ChunkingStrategy(ABC):
    """Abstract base class for chunking strategies"""
    
    @abstractmethod
    def chunk(self, text: str, metadata: Dict[str, Any] = None) -> List[DocumentChunk]:
        pass

class SemanticChunker(ChunkingStrategy):
    """Semantic-aware chunking that respects document structure"""
    
    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 128,
        min_chunk_size: int = 100,
        tokenizer_model: str = "cl100k_base"  # OpenAI tokenizer
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size
        self.tokenizer = tiktoken.get_encoding(tokenizer_model)
        
        # Trading-specific section markers
        self.section_patterns = {
            'entry_rules': r'(?i)(entry\s+rules?|entry\s+conditions?|when\s+to\s+enter)',
            'exit_rules': r'(?i)(exit\s+rules?|exit\s+conditions?|when\s+to\s+exit)',
            'stop_loss': r'(?i)(stop\s+loss|stop-loss|sl\s+rules?)',
            'take_profit': r'(?i)(take\s+profit|tp\s+rules?|profit\s+target)',
            'risk_management': r'(?i)(risk\s+management|position\s+sizing|money\s+management)',
            'indicators': r'(?i)(indicators?|technical\s+indicators?)',
            'timeframe': r'(?i)(time\s*frames?|trading\s+hours|market\s+sessions?)',
            'examples': r'(?i)(examples?|case\s+study|case\s+studies)',
        }
    
    def chunk(self, text: str, metadata: Dict[str, Any] = None) -> List[DocumentChunk]:
        """Chunk text semantically with overlap"""
        chunks = []
        
        # First, identify document structure
        sections = self._identify_sections(text)
        
        # Process each section
        for section_name, section_text, start_pos in sections:
            section_chunks = self._chunk_section(
                section_text, 
                section_name, 
                start_pos,
                metadata
            )
            chunks.extend(section_chunks)
        
        # Ensure minimum chunk size and handle overlap
        chunks = self._apply_overlap(chunks)
        chunks = self._merge_small_chunks(chunks)
        
        return chunks
    
    def _identify_sections(self, text: str) -> List[Tuple[str, str, int]]:
        """Identify logical sections in the document"""
        sections = []
        current_section = "general"
        section_start = 0
        section_text = []
        
        lines = text.split('\n')
        char_position = 0
        
        for line in lines:
            # Check if line matches any section pattern
            matched_section = None
            for section_name, pattern in self.section_patterns.items():
                if re.search(pattern, line):
                    matched_section = section_name
                    break
            
            if matched_section and section_text:
                # Save previous section
                sections.append((
                    current_section,
                    '\n'.join(section_text),
                    section_start
                ))
                # Start new section
                current_section = matched_section
                section_start = char_position
                section_text = [line]
            else:
                section_text.append(line)
            
            char_position += len(line) + 1  # +1 for newline
        
        # Add final section
        if section_text:
            sections.append((
                current_section,
                '\n'.join(section_text),
                section_start
            ))
        
        return sections if sections else [("general", text, 0)]
    
    def _chunk_section(
        self, 
        text: str, 
        section_name: str, 
        start_position: int,
        metadata: Dict[str, Any] = None
    ) -> List[DocumentChunk]:
        """Chunk a section of text"""
        chunks = []
        sentences = sent_tokenize(text)
        
        current_chunk = []
        current_tokens = 0
        chunk_start_char = start_position
        chunk_index = len(chunks)
        
        for sentence in sentences:
            sentence_tokens = len(self.tokenizer.encode(sentence))
            
            # Check if adding sentence would exceed chunk size
            if