# Architectural & Design Analysis
## Document Ingestion & RAG Platform

**Analysis Date:** November 26, 2025
**Analyst Role:** Principal Software Engineer

---

## 1. Executive Summary

This application is a **document processing and Retrieval-Augmented Generation (RAG) platform** built on a modern Python async stack. It provides a complete pipeline from document ingestion (PDF, Markdown, web content) through ML-powered text extraction, semantic chunking, vector embedding, and cosine-similarity search.

The system is architected as a **layered monolith** using FastAPI, following clean separation of concerns with the Repository pattern, Factory pattern, and Pipeline pattern. PostgreSQL with the pgvector extension serves as both the relational store and vector database, avoiding the need for a separate vector DB.

**Key Strengths:** Clean abstractions, async-first design, extensible parser system, ML-powered parsing.
**Key Risks:** In-process background tasks, in-memory cache, no authentication, global singleton state.

---

## 2. High-Level Architecture

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                            SYSTEM ARCHITECTURE                               │
└──────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────────────────────┐
  │                          PRESENTATION LAYER                              │
  │                                                                          │
  │  ┌────────────────────┐    ┌──────────────────────────────────────────┐  │
  │  │   Static HTML/JS   │    │           FastAPI REST API               │  │
  │  │   (index.html)     │───►│  POST /upload  GET /search  POST /crawl │  │
  │  └────────────────────┘    └──────────────────────────────────────────┘  │
  └───────────────────────────────────────┬─────────────────────────────────┘
                                          │
  ┌───────────────────────────────────────┼─────────────────────────────────┐
  │                          SERVICE LAYER │                                 │
  │                                       ▼                                  │
  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌──────────────┐   │
  │  │  Chunking   │  │  Embedding  │  │   Crawl     │  │  Background  │   │
  │  │  Service    │  │  Service    │  │   Service   │  │  Processor   │   │
  │  │ (Docling)   │  │ (S-Trans)  │  │ (crawl4ai)  │  │  (Tasks)     │   │
  │  └─────────────┘  └─────────────┘  └─────────────┘  └──────────────┘   │
  └───────────────────────────────────────┬─────────────────────────────────┘
                                          │
  ┌───────────────────────────────────────┼─────────────────────────────────┐
  │                       DOMAIN / PARSER LAYER                              │
  │                                       ▼                                  │
  │  ┌─────────────┐  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐  │
  │  │  Parser     │  │  PDF        │  │  Markdown    │  │Preprocessing │  │
  │  │  Factory    │──│  Parser     │  │  Parser      │  │  Pipeline    │  │
  │  │             │  │  (Docling)  │  │  (Native)    │  │(TextCleaner) │  │
  │  └─────────────┘  └─────────────┘  └──────────────┘  └──────────────┘  │
  └───────────────────────────────────────┬─────────────────────────────────┘
                                          │
  ┌───────────────────────────────────────┼─────────────────────────────────┐
  │                        STORAGE / DATA LAYER                              │
  │                                       ▼                                  │
  │  ┌──────────────────────────────────────────────────────────────────┐   │
  │  │                    DocumentRepository (Facade)                    │   │
  │  │                                                                   │   │
  │  │  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────┐  │   │
  │  │  │ PostgresRepository│  │FileStorageRepo   │  │ InMemoryCache │  │   │
  │  │  │  (asyncpg)       │  │(Local Filesystem) │  │ (Dict)        │  │   │
  │  │  └────────┬─────────┘  └────────┬─────────┘  └───────┬───────┘  │   │
  │  └───────────┼─────────────────────┼─────────────────────┼──────────┘   │
  │              ▼                     ▼                     ▼              │
  │  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────────┐     │
  │  │   PostgreSQL     │  │  Local Disk      │  │  Python Dict      │     │
  │  │   + pgvector     │  │  (storage/)      │  │  (In-Process)     │     │
  │  └──────────────────┘  └──────────────────┘  └───────────────────┘     │
  └─────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Layer-by-Layer Analysis

### 3.1 Presentation Layer

| Component | File | Responsibility |
|-----------|------|----------------|
| Static UI | `app/static/index.html` | Single-page HTML/JS client with drag-and-drop upload, crawl interface, and search |
| FastAPI App | `app/api/main.py` | REST API with 9 endpoints, CORS middleware, static file serving |
| Pydantic Models | `app/models.py` | Request/response validation and serialization |

**Observations:**
- The UI is a monolithic HTML file with embedded CSS and JavaScript (no framework)
- CORS is configured as fully permissive (`allow_origins=["*"]`)
- No authentication or authorization layer exists
- API uses FastAPI's `BackgroundTasks` for async processing rather than a distributed task queue

### 3.2 Service Layer

#### Chunking Service
| Aspect | Detail |
|--------|--------|
| **Library** | `docling-core` HybridChunker |
| **Tokenizer** | HuggingFace `all-MiniLM-L6-v2` |
| **Max Tokens** | 512 per chunk |
| **Strategy** | Hybrid (semantic + structural) with peer merging |
| **Contextualization** | Enriches chunks with surrounding heading context |

#### Embedding Service
| Aspect | Detail |
|--------|--------|
| **Library** | `sentence-transformers` |
| **Model** | `all-MiniLM-L6-v2` |
| **Dimension** | 384 |
| **Batch Size** | 32 |
| **Normalization** | L2 normalized |
| **Device** | CPU |

#### Crawl Service
| Aspect | Detail |
|--------|--------|
| **Library** | `crawl4ai` + Playwright |
| **Browser** | Headless Chromium (1280x720) |
| **Output** | Clean Markdown (LLM-optimized) |
| **Parallelism** | `asyncio.gather` for batch URLs (max 10) |
| **JS Support** | Full rendering, custom selector waiting, custom JS execution |

### 3.3 Domain / Parser Layer

```
                    ┌────────────────────┐
                    │   BaseParser (ABC) │
                    │                    │
                    │ + extract_text()   │
                    │ + extract_images() │
                    │ + get_metadata()   │
                    │ + _calculate_hash()│
                    └────────┬───────────┘
                             │
              ┌──────────────┼──────────────┐
              ▼              ▼              ▼
    ┌─────────────┐  ┌──────────────┐  ┌────────┐
    │  PDFParser  │  │MarkdownParser│  │ Future │
    │  (Docling)  │  │  (Native)    │  │Parsers │
    └─────────────┘  └──────────────┘  └────────┘
              ▲              ▲
              └──────┬───────┘
                     │
           ┌─────────────────┐
           │  ParserFactory  │
           │                 │
           │ SUPPORTED_EXTS: │
           │  .pdf → PDF     │
           │  .md  → MD      │
           └─────────────────┘
```

**Design Patterns:**
- **Factory Pattern**: `ParserFactory` maps file extensions to parser classes
- **Template Method**: `BaseParser._calculate_hash()` provides shared behavior; subclasses implement extraction
- **Open/Closed Principle**: New formats can be added by creating a new parser class and registering it in the factory

#### Preprocessing Pipeline

```
  Raw Text ──► PreprocessingPipeline ──► Cleaned Text

                 ┌──────────────────┐
                 │    Pipeline      │
                 │                  │
                 │  steps: [        │
                 │    TextCleaner   │
                 │    (future...)   │
                 │  ]               │
                 └────────┬─────────┘
                          │
                          ▼
                 ┌──────────────────┐
                 │   TextCleaner    │
                 │                  │
                 │ 1. Unicode NFKD  │
                 │ 2. Strip control │
                 │    chars         │
                 │ 3. Collapse      │
                 │    whitespace    │
                 │ 4. Remove page   │
                 │    artifacts     │
                 │ 5. Strip lone    │
                 │    numbers       │
                 └──────────────────┘
```

**Pattern:** Pipeline / Chain of Responsibility — allows adding new preprocessing steps without modifying existing code.

### 3.4 Storage / Data Layer

#### Repository Architecture

```
  ┌───────────────────────────────────────────────────────────────────┐
  │                  DocumentRepository (Facade)                       │
  │                                                                    │
  │  Orchestrates all storage operations:                              │
  │  • store_document() → hash + file save + DB insert                │
  │  • create_job() → processing_jobs INSERT                          │
  │  • store_chunk() → document_chunks INSERT                         │
  │  • store_embedding() → embeddings INSERT (vector type)            │
  │  • semantic_search() → pgvector cosine similarity query           │
  │                                                                    │
  │  ┌─────────────────────┐  ┌────────────────────┐  ┌───────────┐  │
  │  │ PostgresRepository  │  │FileStorageRepository│  │InMemoryCache│ │
  │  │                     │  │                    │  │           │  │
  │  │ • create(table,data)│  │ • upload_file()    │  │ • get()   │  │
  │  │ • get(table, id)    │  │ • download_file()  │  │ • set()   │  │
  │  │ • update(table,data)│  │ • delete_file()    │  │ • delete()│  │
  │  │ • delete(table, id) │  │ • generate_path()  │  │           │  │
  │  │ • query(sql, params)│  │                    │  │           │  │
  │  └─────────────────────┘  └────────────────────┘  └───────────┘  │
  └───────────────────────────────────────────────────────────────────┘
```

**Design Patterns:**
- **Facade Pattern**: `DocumentRepository` provides a unified interface over three distinct storage backends
- **Repository Pattern**: Abstracts data access logic from business logic
- **Generic Repository**: `PostgresRepository` provides table-agnostic CRUD via parameterized SQL

#### Database Entity Relationship Diagram

```
  ┌─────────────────────────────────────────────────────────────────────┐
  │                     ENTITY RELATIONSHIPS                             │
  └─────────────────────────────────────────────────────────────────────┘

  ┌────────────────────┐          ┌────────────────────────┐
  │     documents      │          │    processing_jobs     │
  ├────────────────────┤          ├────────────────────────┤
  │ PK  id (UUID)      │◄─────┐  │ PK  id (UUID)          │
  │     original_fname │      │  │ FK  document_id ────────┤
  │     file_type      │      │  │     celery_task_id      │
  │     file_size_bytes│      │  │     status (enum)       │
  │     file_hash (UQ) │      │  │     progress_percentage │
  │     storage_path   │      │  │     error_message       │
  │     user_id        │      │  │     retry_count         │
  │     metadata (JSONB)│      │  │     started_at          │
  └─────────┬──────────┘      │  │     completed_at        │
            │                  │  └────────────────────────┘
            │ 1:N              │
            │                  │
  ┌─────────▼──────────┐      │
  │  extracted_content  │      │
  ├────────────────────┤      │
  │ PK  id (UUID)      │      │
  │ FK  document_id ───┼──────┘
  │ FK  job_id         │
  │     extraction_type│
  │     content_text   │
  │     storage_path   │
  │     page_number    │
  │     bounding_box   │
  │     confidence     │
  │     metadata (JSONB)│
  └────────────────────┘

  ┌────────────────────┐         ┌──────────────────────┐
  │  document_chunks   │         │     embeddings       │
  ├────────────────────┤         ├──────────────────────┤
  │ PK  id (UUID)      │◄────── │ PK  id (UUID)        │
  │ FK  document_id    │  1:1   │ FK  chunk_id ─────── │
  │     chunk_index    │        │     embedding_model  │
  │     content        │        │     embedding (vec)  │
  │     content_hash   │        │     metadata (JSONB) │
  │     chunk_size     │        └──────────────────────┘
  │     start_page     │                  │
  │     end_page       │                  │ pgvector
  │     metadata (JSONB)│                  ▼
  └────────────────────┘        ┌──────────────────────┐
                                │  IVFFLAT INDEX       │
                                │  (cosine distance)   │
                                └──────────────────────┘
```

#### Key SQL Operations

| Operation | SQL Pattern |
|-----------|-------------|
| **Deduplication** | `SELECT id FROM documents WHERE file_hash = $1` |
| **Semantic Search** | `SELECT ... 1 - (embedding <=> $1::vector) AS similarity FROM embeddings e JOIN document_chunks c ON e.chunk_id = c.id WHERE similarity >= $threshold ORDER BY embedding <=> $1::vector LIMIT $n` |
| **Cascade Cleanup** | `DELETE FROM embeddings WHERE chunk_id IN (SELECT id FROM document_chunks WHERE document_id = $1)` |
| **Progress Tracking** | `UPDATE processing_jobs SET progress_percentage = $1, status = $2 WHERE id = $3` |

---

## 4. Design Patterns Summary

| Pattern | Location | Purpose |
|---------|----------|---------|
| **Repository** | `storage/repositories.py` | Abstracts data persistence from business logic |
| **Facade** | `DocumentRepository` | Unified interface over Postgres, File System, and Cache |
| **Factory** | `parsers/factory.py` | Runtime parser instantiation based on file type |
| **Template Method** | `parsers/base.py` | Shared hash calculation; subclasses implement extraction |
| **Pipeline** | `preprocessing/pipeline.py` | Sequential, composable data transformation steps |
| **Strategy** | `TextCleaner` | Interchangeable cleaning strategies within the pipeline |
| **Background Worker** | `tasks/processor.py` | Async document processing without blocking API |
| **Singleton (Informal)** | `api/main.py` globals | Single-instance services initialized at startup |

---

## 5. End-to-End Data Flow

### Document Ingestion Flow

```
  Client                API                    Storage              Background
    │                    │                       │                     │
    │  POST /upload      │                       │                     │
    │  (file binary) ───►│                       │                     │
    │                    │  validate ext/size    │                     │
    │                    │──────────────────────►│                     │
    │                    │  store_document()     │                     │
    │                    │  ┌──────────────────┐ │                     │
    │                    │  │ 1. SHA-256 hash  │ │                     │
    │                    │  │ 2. Check dedup   │ │                     │
    │                    │  │ 3. Save to disk  │ │                     │
    │                    │  │ 4. INSERT docs   │ │                     │
    │                    │  └──────────────────┘ │                     │
    │                    │  create_job()         │                     │
    │                    │──────────────────────►│                     │
    │  {doc_id, job_id}  │                       │                     │
    │◄───────────────────│                       │                     │
    │                    │  add_background_task  │                     │
    │                    │──────────────────────────────────────────► │
    │                    │                       │   process_document()│
    │                    │                       │                     │
    │                    │                       │   ParserFactory     │
    │                    │                       │   ┌───────────┐    │
    │                    │                       │   │ .pdf→PDF  │    │
    │                    │                       │   │ .md →MD   │    │
    │                    │                       │   └───────────┘    │
    │                    │                       │                     │
    │                    │                       │   extract_text()    │
    │                    │                       │   extract_images()  │
    │                    │                       │   get_metadata()    │
    │                    │                       │                     │
    │                    │                       │   PreprocessPipeline│
    │                    │                       │   ┌───────────┐    │
    │                    │                       │   │TextCleaner│    │
    │                    │                       │   └───────────┘    │
    │                    │                       │                     │
    │                    │                       │◄──store results     │
    │                    │                       │   (extracted_content│
    │                    │                       │    + cache)         │
    │                    │                       │                     │
    │  GET /status/{id}  │                       │                     │
    │───────────────────►│  query job progress  │                     │
    │  {progress: 100%}  │◄──────────────────── │                     │
    │◄───────────────────│                       │                     │
```

### RAG Pipeline Flow

```
  Client                API              Services               Database
    │                    │                   │                      │
    │ POST /chunk-embed  │                   │                      │
    │───────────────────►│                   │                      │
    │                    │ get extracted text │                      │
    │                    │──────────────────────────────────────────►│
    │                    │◄─────────────────────────────────────────│
    │                    │                   │                      │
    │                    │  ChunkingService  │                      │
    │                    │──────────────────►│                      │
    │                    │                   │ HybridChunker        │
    │                    │                   │ ┌────────────────┐   │
    │                    │                   │ │1. Tokenize     │   │
    │                    │                   │ │2. Split (512t) │   │
    │                    │                   │ │3. Merge peers  │   │
    │                    │                   │ │4. Contextualize│   │
    │                    │                   │ └────────────────┘   │
    │                    │ chunks[]         │                      │
    │                    │◄─────────────────│                      │
    │                    │                   │                      │
    │                    │ EmbeddingService  │                      │
    │                    │──────────────────►│                      │
    │                    │                   │ SentenceTransformer  │
    │                    │                   │ ┌────────────────┐   │
    │                    │                   │ │1. Batch encode │   │
    │                    │                   │ │2. Normalize L2 │   │
    │                    │                   │ │3. → 384d vecs  │   │
    │                    │                   │ └────────────────┘   │
    │                    │ embeddings[]     │                      │
    │                    │◄─────────────────│                      │
    │                    │                   │                      │
    │                    │ store chunks + embeddings                │
    │                    │─────────────────────────────────────────►│
    │ {chunks, model}    │                   │                      │
    │◄───────────────────│                   │                      │
    │                    │                   │                      │
    │ GET /search?q=...  │                   │                      │
    │───────────────────►│                   │                      │
    │                    │ encode_single(q)  │                      │
    │                    │──────────────────►│                      │
    │                    │ query_vec (384d)  │                      │
    │                    │◄─────────────────│                      │
    │                    │                   │                      │
    │                    │ SELECT ... 1-(emb <=> q) AS sim          │
    │                    │ WHERE sim >= threshold                   │
    │                    │ ORDER BY emb <=> q LIMIT n               │
    │                    │─────────────────────────────────────────►│
    │                    │◄─────────────────────────────────────────│
    │ {results: [...]}   │                   │                      │
    │◄───────────────────│                   │                      │
```

### Web Crawl → Document Save Flow

```
  Client                API              CrawlService         Database
    │                    │                   │                    │
    │ POST /crawl        │                   │                    │
    │ {url: "..."}       │                   │                    │
    │───────────────────►│                   │                    │
    │                    │ crawl_url()       │                    │
    │                    │──────────────────►│                    │
    │                    │                   │ AsyncWebCrawler    │
    │                    │                   │ ┌────────────────┐ │
    │                    │                   │ │1. Launch       │ │
    │                    │                   │ │   Chromium     │ │
    │                    │                   │ │2. Navigate     │ │
    │                    │                   │ │3. Wait/Exec JS │ │
    │                    │                   │ │4. Extract HTML │ │
    │                    │                   │ │5. → Markdown   │ │
    │                    │                   │ └────────────────┘ │
    │                    │ {markdown, title} │                    │
    │                    │◄─────────────────│                    │
    │ {success, md, url} │                   │                    │
    │◄───────────────────│                   │                    │
    │                    │                   │                    │
    │ [User clicks       │                   │                    │
    │  "Save to Docs"]   │                   │                    │
    │                    │                   │                    │
    │ POST /crawl/save   │                   │                    │
    │ {md, title, url}   │                   │                    │
    │───────────────────►│                   │                    │
    │                    │ prepend YAML frontmatter               │
    │                    │ store_document(content, "title.md")    │
    │                    │───────────────────────────────────────►│
    │                    │ create_job() + background process      │
    │ {doc_id, job_id}   │                   │                    │
    │◄───────────────────│                   │                    │
    │                    │                   │                    │
    │ [Same RAG pipeline │                   │                    │
    │  as above applies] │                   │                    │
```

---

## 6. Technology Stack Matrix

| Layer | Technology | Version/Model | Purpose |
|-------|------------|---------------|---------|
| **Web Framework** | FastAPI | 1.x | Async REST API |
| **Server** | Uvicorn | — | ASGI server |
| **Database** | PostgreSQL + pgvector | — | Relational + vector storage |
| **DB Driver** | asyncpg | — | Non-blocking Postgres access |
| **PDF Parsing** | Docling | — | ML-powered document understanding |
| **Chunking** | docling-core HybridChunker | — | Semantic text segmentation |
| **Embeddings** | sentence-transformers | all-MiniLM-L6-v2 (384d) | Dense vector representations |
| **Web Crawling** | crawl4ai + Playwright | 0.7.7 | JS-rendered web scraping |
| **Data Validation** | Pydantic | v2 | Request/response models |
| **File I/O** | aiofiles | — | Non-blocking file operations |
| **ML Tokenizer** | HuggingFace transformers | — | Token counting for chunking |

---

## 7. Strengths

- **Clean Separation of Concerns**: Each layer has a single responsibility. Parsers don't know about storage; services don't know about HTTP.
- **Async-First Architecture**: Every I/O operation uses `async/await` — database queries via `asyncpg`, file operations via `aiofiles`, and web crawling via `crawl4ai`.
- **Extensible Parser System**: Adding a new document type requires only creating a parser class and adding one line to the factory map. No existing code needs modification (Open/Closed Principle).
- **ML-Powered Parsing**: Using Docling instead of traditional PDF libraries (PyPDF2, pdfplumber) provides significantly better handling of complex layouts, tables, and multi-column documents.
- **Unified Vector Store**: Using pgvector in PostgreSQL avoids operational overhead of a separate vector database (Pinecone, Weaviate, etc.) while supporting production-grade similarity search.
- **Document Deduplication**: SHA-256 hashing prevents duplicate document storage.
- **Semantic Chunking**: HybridChunker preserves document structure and context, producing higher quality chunks than naive fixed-size splitting.
- **Type Safety**: Pydantic models enforce API contracts at the boundary.

---

## 8. Architectural Risks & Recommendations

### 8.1 Critical

| Risk | Impact | Recommendation |
|------|--------|----------------|
| **In-Process Background Tasks** | Long-running PDF processing blocks the event loop; no retry on crash; lost on server restart | Migrate to Celery + Redis (schema already has `celery_task_id` column — infrastructure was planned but not implemented) |
| **In-Memory Cache** | Cache is lost on restart; cannot scale horizontally to multiple instances | Replace `InMemoryCache` with Redis — the class already has a Redis-compatible interface |
| **No Authentication** | Any client can upload, crawl, and search | Add authentication (Replit Auth, OAuth2, or API keys) |
| **Global Mutable State** | `db_pool`, `doc_repo`, etc. are module-level globals mutated at startup | Use FastAPI's dependency injection system (`Depends()`) for cleaner lifecycle management |

### 8.2 High

| Risk | Impact | Recommendation |
|------|--------|----------------|
| **No Rate Limiting** | Crawl and embedding endpoints are compute-heavy; vulnerable to abuse | Add rate limiting middleware (e.g., `slowapi`) |
| **Permissive CORS** | `allow_origins=["*"]` allows any origin to call the API | Restrict to known origins in production |
| **No Input Sanitization on Crawl** | Server-Side Request Forgery (SSRF) possible via `/crawl` endpoint | Add URL allowlist/blocklist; block private IP ranges |
| **Temp File Cleanup** | `tempfile.NamedTemporaryFile(delete=False)` creates files that are never explicitly cleaned up | Add cleanup in processor after processing completes |

### 8.3 Medium

| Risk | Impact | Recommendation |
|------|--------|----------------|
| **CPU-bound ML on Event Loop** | Embedding generation blocks async workers | Offload to thread pool executor or separate worker process |
| **No Connection Pool Limits** | `asyncpg.create_pool()` without `min_size`/`max_size` configuration | Configure pool sizing for production workloads |
| **No Health Check Depth** | Health endpoint doesn't verify database connectivity | Add actual DB ping and model availability checks |
| **Generic Error Responses** | `str(e)` exposed in HTTP 500 responses | Use structured error responses; log details server-side; return safe messages to client |
| **No Observability** | No metrics, tracing, or structured logging | Add Prometheus metrics, OpenTelemetry tracing, structured JSON logging |

---

## 9. Scalability Assessment

```
  Current State                          Target State
  ┌────────────────────┐                ┌──────────────────────────┐
  │  Single Process    │                │  Horizontally Scalable   │
  │                    │                │                          │
  │  ┌──────────────┐  │                │  ┌──────────┐           │
  │  │  FastAPI      │  │                │  │ FastAPI  │ x N       │
  │  │  + BG Tasks   │  │    ──────►    │  │ (API)    │           │
  │  │  + Cache      │  │                │  └────┬─────┘           │
  │  │  + ML Models  │  │                │       │                 │
  │  └──────────────┘  │                │  ┌────▼─────┐           │
  │                    │                │  │  Redis   │           │
  │  ┌──────────────┐  │                │  │  Cache   │           │
  │  │  PostgreSQL   │  │                │  │  + Queue │           │
  │  └──────────────┘  │                │  └────┬─────┘           │
  │                    │                │       │                 │
  │  ┌──────────────┐  │                │  ┌────▼─────┐           │
  │  │  Local Disk   │  │                │  │ Celery   │ x N      │
  │  └──────────────┘  │                │  │ Workers  │           │
  └────────────────────┘                │  │ (ML/GPU) │           │
                                        │  └──────────┘           │
                                        │                         │
                                        │  ┌──────────┐           │
                                        │  │PostgreSQL│ (Primary  │
                                        │  │+ Replicas│  + Read)  │
                                        │  └──────────┘           │
                                        │                         │
                                        │  ┌──────────┐           │
                                        │  │  Object  │           │
                                        │  │  Storage │           │
                                        │  └──────────┘           │
                                        └──────────────────────────┘
```

**Current Bottlenecks:**
1. **ML Inference (CPU)**: Embedding generation is CPU-bound on the API process
2. **Single Process**: Background tasks share the same process as API handlers
3. **Local Storage**: Files stored on local disk; not shareable across instances
4. **In-Memory Cache**: Cannot be shared across multiple API instances

---

## 10. Code Quality Metrics

| Metric | Assessment | Notes |
|--------|------------|-------|
| **Modularity** | Strong | Clear separation into packages with well-defined responsibilities |
| **Testability** | Moderate | Repository pattern enables mocking, but global state makes unit testing harder |
| **Error Handling** | Adequate | Try/except blocks at API layer; could benefit from custom exception hierarchy |
| **Logging** | Basic | Uses `logging` module consistently; lacks structured logging |
| **Type Safety** | Strong | Pydantic models + type hints throughout |
| **Documentation** | Minimal | No docstrings on most functions; API endpoints lack detailed descriptions |
| **DRY Principle** | Good | Shared base parser, generic repository methods |
| **Security** | Weak | No auth, SSRF risk on crawl, permissive CORS, raw error exposure |

---

## 11. Conclusion

This application demonstrates **solid architectural fundamentals** for a document processing and RAG platform. The layered architecture with clean abstractions (Repository, Factory, Pipeline patterns) provides a maintainable and extensible codebase. The technology choices are well-aligned — using pgvector avoids operational complexity while Docling provides superior document understanding compared to traditional PDF libraries.

The primary architectural gap is the **lack of production hardening**: no authentication, no distributed task processing, in-memory caching, and no observability. These are common in early-stage applications and are straightforward to address given the existing abstractions (the `InMemoryCache` already has a Redis-compatible interface; the schema already has a `celery_task_id` column).

**Recommended Priority Path:**
1. Add authentication
2. Replace in-memory cache with Redis
3. Enable Celery for background processing
4. Add rate limiting and SSRF protection
5. Implement observability (metrics + tracing)
6. Move file storage to object storage for horizontal scalability
