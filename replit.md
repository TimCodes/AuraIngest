# Document Ingestion and Parsing Application

## Overview
A Python-based application for ingesting, parsing, and processing documents (PDF and Markdown) with a focus on data storage and extraction capabilities.

## Project Structure
```
├── app/
│   ├── api/                 # FastAPI application
│   │   └── main.py         # Main API endpoints
│   ├── parsers/            # Document parsers
│   │   ├── base.py         # Abstract parser base
│   │   ├── pdf_parser.py   # PDF parsing implementation
│   │   ├── markdown_parser.py # Markdown parsing implementation
│   │   └── factory.py      # Parser factory
│   ├── preprocessing/      # Data preprocessing
│   │   ├── pipeline.py     # Processing pipeline
│   │   └── text_cleaner.py # Text cleaning utilities
│   ├── services/           # RAG services
│   │   ├── chunking_service.py  # Document chunking with Docling
│   │   ├── embedding_service.py # Vector embeddings with sentence-transformers
│   │   └── crawl_service.py     # Web page crawling with crawl4ai
│   ├── storage/            # Data storage layer
│   │   └── repositories.py # Repository pattern implementation
│   ├── tasks/              # Background processing
│   │   └── processor.py    # Document processing tasks
│   ├── static/             # Static files
│   │   └── index.html      # Test UI with tabs for PDF and Web Crawler
│   ├── config.py           # Configuration
│   └── models.py           # Data models
├── database/
│   └── schema.sql          # PostgreSQL schema
└── main.py                 # Application entry point
```

## Architecture

### Data Storage Layer
- **PostgreSQL with pgvector**: Stores document metadata, processing jobs, extracted content, and vector embeddings
- **File Storage**: Local file system for raw documents and extracted images
- **In-Memory Cache**: Simple caching layer (Redis not required)

### Repository Pattern
- `PostgresRepository`: Database operations
- `FileStorageRepository`: File storage operations
- `DocumentRepository`: High-level document operations combining both

### Processing Pipeline
1. File upload via REST API
2. Document stored in file system and metadata in PostgreSQL
3. Background task processes document
4. PDF text and images extracted with Docling
5. Text cleaning and preprocessing
6. Results stored and cached

### RAG Pipeline
1. Chunk extracted text using Docling's HybridChunker
2. Generate embeddings using sentence-transformers
3. Store chunks and embeddings in PostgreSQL with pgvector
4. Semantic search using cosine similarity

## Database Schema
- `documents`: Stores document metadata
- `processing_jobs`: Tracks processing job status
- `extracted_content`: Stores extracted text and image references
- `document_chunks`: Stores semantic chunks of documents
- `embeddings`: Stores vector embeddings with pgvector support

## API Endpoints
- `POST /api/v1/upload`: Upload document for processing (PDF, Markdown)
- `GET /api/v1/status/{job_id}`: Check processing status
- `GET /api/v1/results/{document_id}`: Get processing results
- `POST /api/v1/chunk-and-embed/{document_id}`: Chunk and embed document for RAG
- `GET /api/v1/search`: Semantic search across all documents
- `POST /api/v1/crawl`: Crawl a single web page and extract content as markdown
- `POST /api/v1/crawl/batch`: Crawl multiple web pages in parallel (max 10)
- `POST /api/v1/crawl/save`: Save crawled markdown content as a document for RAG processing
- `GET /api/v1/health`: Health check
- `GET /`: Test UI

## Features Implemented
✅ PostgreSQL database with pgvector extension for vector similarity search
✅ Repository pattern for database and file storage operations
✅ PDF parser with text and image extraction using Docling (ML-powered document understanding)
✅ Markdown parser with text extraction and metadata analysis
✅ Text cleaning preprocessing pipeline
✅ Async document processing with progress tracking
✅ Semantic chunking using Docling's HybridChunker
✅ Vector embeddings using sentence-transformers (all-MiniLM-L6-v2)
✅ RAG-ready document storage with chunks and embeddings
✅ Semantic search API with cosine similarity matching
✅ FastAPI REST API with upload, processing, chunking, and search endpoints
✅ Web page crawling with crawl4ai:
  - Crawl single or multiple URLs in parallel
  - Extract content as clean markdown (LLM-friendly)
  - JavaScript rendering support for dynamic pages
  - Optional CSS selector waiting and custom JS execution
✅ Complete test UI with tabbed interface:
  - PDF Processing tab: Upload, process, chunk, embed, and search documents
  - Web Crawler tab: Crawl web pages and view extracted markdown content

## Technologies Used
- **FastAPI**: Web framework
- **PostgreSQL with pgvector**: Vector database
- **AsyncPG**: Async PostgreSQL client
- **Docling**: Advanced PDF parsing and semantic chunking
- **Sentence-Transformers**: Local embeddings generation (all-MiniLM-L6-v2, 384-dim)
- **crawl4ai**: LLM-friendly web crawler with JavaScript rendering support
- **Playwright**: Browser automation for web crawling
- **Pillow**: Image processing
- **Uvicorn**: ASGI server

## Recent Changes
- **2025-11-26**: Added Markdown file upload support and crawl-to-document feature
  - New markdown_parser.py for parsing Markdown files
  - Extracts text content, metadata (title, headings, links, code blocks)
  - Supports local image extraction from Markdown
  - Upload endpoint now accepts .md and .markdown files
  - Full RAG pipeline support for Markdown documents
  - New "Save to Documents" button after crawling web pages
  - Crawled content is saved as Markdown with source metadata
  - New API: POST /api/v1/crawl/save to save crawled content as document

- **2025-11-25**: Added web page crawling feature with crawl4ai
  - New crawl_service.py for web page crawling
  - Crawl single URLs or multiple URLs in parallel
  - Extract content as clean markdown (optimized for LLMs)
  - JavaScript rendering support for dynamic web pages
  - Optional CSS selector waiting and custom JS execution
  - New API: POST /api/v1/crawl for single URL crawling
  - New API: POST /api/v1/crawl/batch for batch crawling
  - Updated UI with tabbed interface (PDF Processing / Web Crawler)

- **2025-10-13**: Added RAG capabilities with chunking, embeddings, and semantic search
  - Enabled pgvector extension for vector similarity search
  - Implemented semantic chunking using Docling's HybridChunker (512 token chunks)
  - Added vector embeddings using sentence-transformers (all-MiniLM-L6-v2)
  - Created chunk and embedding storage with PostgreSQL pgvector
  - Added semantic search endpoint with cosine similarity
  - New API: POST /api/v1/chunk-and-embed/{document_id}
  - New API: GET /api/v1/search for semantic search

- **2025-10-10**: Refactored PDF parsing to use Docling library
  - Replaced PyPDF2, pdfplumber, and PyMuPDF with unified Docling library
  - Improved text extraction with ML-powered document understanding
  - Enhanced image extraction using Docling's picture detection
  - Better handling of complex PDF layouts and structures

## RAG Workflow Example
1. Upload document (PDF or Markdown): `POST /api/v1/upload`
2. Process document: Background task extracts text and images
3. Chunk and embed: `POST /api/v1/chunk-and-embed/{document_id}`
4. Search: `GET /api/v1/search?query=your question&limit=5`

## Supported File Formats
- **PDF** (.pdf) - ML-powered extraction with Docling
- **Markdown** (.md, .markdown) - Native text extraction with metadata analysis

## Future Enhancements
- Add LLM integration for complete RAG pipeline (question answering)
- Implement hybrid search (vector + keyword matching)
- Add re-ranking for better search results
- Leverage Docling's VLM pipeline for visual language model capabilities
- Add table extraction using Docling's table detection
- Implement OCR with Docling's EasyOCR integration
- Add support for DOCX, PowerPoint, and other formats
- Implement Celery for distributed processing
- Add Redis for proper caching and job queue
- Integrate Replit Object Storage for scalable file storage
- Add monitoring and metrics collection
