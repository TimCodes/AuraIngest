# PDF Ingestion and Parsing Application

## Overview
A Python-based application for ingesting, parsing, and processing PDF documents with a focus on data storage and extraction capabilities.

## Project Structure
```
├── app/
│   ├── api/                 # FastAPI application
│   │   └── main.py         # Main API endpoints
│   ├── parsers/            # Document parsers
│   │   ├── base.py         # Abstract parser base
│   │   ├── pdf_parser.py   # PDF parsing implementation
│   │   └── factory.py      # Parser factory
│   ├── preprocessing/      # Data preprocessing
│   │   ├── pipeline.py     # Processing pipeline
│   │   └── text_cleaner.py # Text cleaning utilities
│   ├── storage/            # Data storage layer
│   │   └── repositories.py # Repository pattern implementation
│   ├── tasks/              # Background processing
│   │   └── processor.py    # Document processing tasks
│   ├── static/             # Static files
│   │   └── index.html      # Test UI
│   ├── config.py           # Configuration
│   └── models.py           # Data models
├── database/
│   └── schema.sql          # PostgreSQL schema
└── main.py                 # Application entry point
```

## Architecture

### Data Storage Layer
- **PostgreSQL**: Stores document metadata, processing jobs, and extracted content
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
4. PDF text and images extracted
5. Text cleaning and preprocessing
6. Results stored and cached

## Database Schema
- `documents`: Stores document metadata
- `processing_jobs`: Tracks processing job status
- `extracted_content`: Stores extracted text and image references

## API Endpoints
- `POST /api/v1/upload`: Upload PDF for processing
- `GET /api/v1/status/{job_id}`: Check processing status
- `GET /api/v1/results/{document_id}`: Get processing results
- `GET /api/v1/health`: Health check
- `GET /`: Test UI

## Features Implemented
✅ PostgreSQL database schema with documents, processing_jobs, and extracted_content tables
✅ Repository pattern for database and file storage operations
✅ PDF parser with text and image extraction using Docling (modern ML-powered document understanding)
✅ Text cleaning preprocessing pipeline
✅ Async document processing with progress tracking
✅ FastAPI REST API with upload, status, and results endpoints
✅ Simple test UI for uploading and tracking PDF processing

## Technologies Used
- **FastAPI**: Web framework
- **PostgreSQL**: Database
- **AsyncPG**: Async PostgreSQL client
- **Docling**: Advanced PDF parsing with ML-powered document understanding
- **Pillow**: Image processing
- **Uvicorn**: ASGI server

## Recent Changes
- **2025-10-10**: Refactored PDF parsing to use Docling library
  - Replaced PyPDF2, pdfplumber, and PyMuPDF with unified Docling library
  - Improved text extraction with ML-powered document understanding
  - Enhanced image extraction using Docling's picture detection
  - Better handling of complex PDF layouts and structures

## Future Enhancements
- Leverage Docling's VLM pipeline for visual language model capabilities
- Add table extraction using Docling's table detection
- Implement OCR with Docling's EasyOCR integration
- Add support for DOCX, PowerPoint, and other formats (Docling supports multiple formats)
- Implement Celery for distributed processing
- Add Redis for proper caching and job queue
- Integrate Replit Object Storage for scalable file storage
- Add monitoring and metrics collection
