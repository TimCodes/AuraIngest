# Library Comparison Report
## Current Stack vs. 2026 Recommendations

**Analysis Date:** March 7, 2026
**Analyst Role:** Principal Software Engineer

---

## 1. Executive Summary

This report compares the libraries currently used in this application against the latest available versions and recommended alternatives as of March 2026. The application was originally built in late 2025, and the ecosystem has evolved since then. Several libraries are now behind current releases, and in one critical area (embedding models), significantly better options are available.

### Quick Verdict

| Library | Current Version | Latest Version | Status | Action |
|---------|----------------|----------------|--------|--------|
| FastAPI | 0.118.2 | 0.135.1 | Behind | Upgrade recommended |
| sentence-transformers | 5.1.1 | 5.2.3 | Behind | Upgrade recommended |
| Embedding Model (all-MiniLM-L6-v2) | — | — | Outdated | Replace with BGE-M3 or similar |
| Docling | 2.55.1 | 2.76.0 | Behind | Upgrade recommended |
| Crawl4AI | 0.7.7 | 0.8.0 | Behind | Upgrade recommended |
| asyncpg | 0.30.0 | 0.31.0 | Behind | Upgrade recommended |
| Pydantic | 2.12.0 | 2.12.0 | Current | No action |
| aiofiles | 24.1.0 | 24.1.0 | Current | No action |
| Uvicorn | 0.37.0 | 0.37.0 | Current | No action |
| Pillow | 11.3.0 | 11.3.0 | Current | No action |
| pgvector | — | — | Good choice | Stay, add pgvectorscale |

---

## 2. Detailed Library Analysis

### 2.1 FastAPI — Web Framework

| Aspect | Current | Latest | Delta |
|--------|---------|--------|-------|
| **Version** | 0.118.2 | 0.135.1 | 17 versions behind |
| **Python Support** | 3.8+ | 3.10+ | Update minimum |

**What changed since our version:**
- **Server-Sent Events (SSE)**: Native SSE support for real-time streaming — useful for streaming processing progress or search results
- **Streaming JSON Lines & Binary Data**: New `yield`-based streaming
- **Strict Content-Type Checking**: JSON requests now require valid `Content-Type` header by default
- **Python 3.14 support**: Full compatibility added
- **Starlette upgraded**: From >=0.40.0 to >=0.46.0 for better exception handling
- **Python 3.8 support dropped**: Minimum is now 3.10+

**Recommendation:** **Upgrade**. SSE support is particularly valuable for this application — it could replace the polling-based job status checking with real-time progress streaming.

**Alternatives considered:**
| Framework | Verdict |
|-----------|---------|
| Litestar | Strong alternative, better dependency injection, but smaller ecosystem |
| Django Ninja | Good if you need Django ORM, overkill here |
| Starlette (raw) | FastAPI adds enough value (validation, docs) to justify staying |

**Verdict: Stay with FastAPI**, upgrade to latest.

---

### 2.2 Embedding Model — all-MiniLM-L6-v2

| Aspect | Current | Recommended | Delta |
|--------|---------|-------------|-------|
| **Model** | all-MiniLM-L6-v2 | BGE-M3 or Qwen3-Embedding | Significant quality gap |
| **Dimensions** | 384 | 1024 (BGE-M3) | 2.7x more expressive |
| **Context Window** | 256 tokens | 8,192 tokens (BGE-M3) | 32x larger |
| **Parameters** | 22M | 560M (BGE-M3) | Larger but dramatically better |
| **Multilingual** | Limited | 100+ languages (BGE-M3) | Major improvement |

**The landscape has shifted significantly.** all-MiniLM-L6-v2 was a good choice for prototyping in 2025, but the 2026 embedding landscape offers dramatically better options:

**Top Recommendations (ranked by use case):**

| Model | Params | Dims | Context | Best For |
|-------|--------|------|---------|----------|
| **BGE-M3** | 560M | 1024 | 8,192 | Best overall — unified dense/sparse/multi-vector, 100+ languages, hybrid search ready |
| **Qwen3-Embedding-0.6B** | 600M | Flexible | 8K+ | Lightweight multilingual, instruction-aware |
| **Nomic Embed Text V2** | 475M (305M active) | 768→256 (Matryoshka) | Long context | MoE architecture, efficient, ~100 languages |
| **jina-embeddings-v5-text** | 200-600M | 768 | 8K | Feb 2026 release, SOTA on MMTEB |
| **all-MiniLM-L6-v2** (current) | 22M | 384 | 256 | Ultra-lightweight prototyping only |

**Why BGE-M3 is the strongest upgrade path:**
1. **Unified retrieval**: Dense + Sparse + Multi-Vector in one model — enables hybrid search without a separate BM25 index
2. **8K context window**: Can embed entire document chunks without truncation (current model truncates at 256 tokens, but our chunks are 512 tokens — meaning we're already losing data)
3. **100+ languages**: Future-proofs for international content
4. **MTEB top performer**: Consistently ranks in top 5 across benchmarks

**Critical finding: Our current 512-token chunks are being truncated to 256 tokens by the model.** This means roughly half of each chunk's content is ignored during embedding. Upgrading to BGE-M3 (8K context) would immediately fix this data loss.

**Impact of switching:**
- Requires re-embedding all existing documents
- Embedding dimension changes from 384 to 1024 (database schema update needed)
- Inference will be slower (560M vs 22M params) but dramatically more accurate
- Could consider GPU offloading or API-based alternatives

**Recommendation:** **Replace**. This is the highest-impact upgrade available.

---

### 2.3 sentence-transformers — Embedding Library

| Aspect | Current | Latest | Delta |
|--------|---------|--------|-------|
| **Version** | 5.1.1 | 5.2.3 | 3 minor versions behind |

**What changed:**
- **Sparse Encoder models** (v5.0+): SparseEncoder class for 30K+ dimension sparse embeddings — enables hybrid search with SPLADE-style models
- **CrossEncoder multi-processing**: Faster reranking at inference time
- **Transformers v5 support**: Backward compatible with v4.x
- **Multilingual NanoBEIR evaluators**: Better evaluation tools

**Recommendation:** **Upgrade**. The Sparse Encoder feature is particularly relevant — it could enable hybrid search (dense + sparse) using BGE-M3's unified architecture without a separate BM25 index.

---

### 2.4 Docling — PDF Parser

| Aspect | Current | Latest | Delta |
|--------|---------|--------|-------|
| **Version** | 2.55.1 | 2.76.0 | 21 minor versions behind |

**What changed:**
- **Audio support**: WAV/MP3 parsing added
- **PPTX/XLSX support**: PowerPoint and Excel parsing
- **VLM OCR support**: Visual Language Model integration for OCR
- **RapidOCR support**: Additional OCR engine
- **Python 3.9 dropped**: Now requires Python 3.10+
- **Performance improvements**: Faster page parsing

**Alternatives evaluated:**

| Tool | Type | Verdict |
|------|------|---------|
| **Docling** (current) | Open-source SDK | Best choice — free, local, ML-powered, active development |
| LlamaParse | Cloud API | Good accuracy but $0.03/page, cloud-only |
| Gemini 2.5 Pro | LLM API | Excellent on complex tables but expensive at scale |
| Nanonets-OCR | Open-source | Top accuracy but very slow (~83s/doc), needs 17GB+ VRAM |
| Google Document AI | Cloud API | Good for Google ecosystem, limited customization |

**Verdict: Stay with Docling**, upgrade to latest. It remains the best open-source choice for self-hosted PDF parsing. The added PPTX/XLSX support is a bonus if format expansion is planned.

---

### 2.5 Crawl4AI — Web Crawler

| Aspect | Current | Latest | Delta |
|--------|---------|--------|-------|
| **Version** | 0.7.7 | 0.8.0 | 1 minor version behind |

**What changed in 0.8.0:**
- **Crash Recovery**: `resume_state` and `on_state_change` callbacks for deep crawls
- **Prefetch Mode**: 5-10x faster URL discovery with `prefetch=True`
- **Security**: Hooks disabled by default in Docker; `file://` URLs blocked
- **Python 3.10-3.13 support**

**Alternatives evaluated:**

| Tool | Type | Verdict |
|------|------|---------|
| **Crawl4AI** (current) | OSS Framework | Best for LLM-ready output, self-hosted, free |
| Firecrawl | Cloud API | Faster setup but $49+/mo, less control |
| Scrapy | OSS Framework | Better for large-scale structured crawls, no JS rendering |
| Playwright (raw) | Browser Driver | Already used under the hood by Crawl4AI |
| ScrapingBee | API Service | Managed CAPTCHA/proxy handling, $49+/mo |

**Verdict: Stay with Crawl4AI**, upgrade to 0.8.0. The prefetch mode (5-10x faster) and crash recovery are directly useful. No alternative offers a better combination of LLM-ready output + self-hosted + free.

---

### 2.6 asyncpg — PostgreSQL Driver

| Aspect | Current | Latest | Delta |
|--------|---------|--------|-------|
| **Version** | 0.30.0 | 0.31.0 | 1 minor version behind |

**Alternatives evaluated:**

| Driver | Performance | ORM | Verdict |
|--------|-------------|-----|---------|
| **asyncpg** (current) | Fastest (45% faster than alternatives) | No | Best for this use case |
| psycopg3 (async) | Very good (20-30% slower) | No | Good alternative, DBAPI-compliant |
| SQLAlchemy 2.0 + asyncpg | Good (ORM overhead) | Yes | Use if you need ORM/migrations |

**Verdict: Stay with asyncpg.** It remains the fastest async PostgreSQL driver. However, consider adding SQLAlchemy for schema migrations (via Alembic) while keeping asyncpg for hot-path queries. The hybrid approach is common in production.

---

### 2.7 pgvector — Vector Storage

| Aspect | Current | 2026 Status |
|--------|---------|-------------|
| **Extension** | pgvector | Still the pragmatic default for <50M vectors |
| **Index Type** | IVFFLAT | HNSW is now recommended |
| **Enhancement** | None | pgvectorscale available (11.4x throughput improvement) |

**2026 vector DB landscape:**

| Database | Best For | Pricing |
|----------|----------|---------|
| **pgvector** (current) | <50M vectors, ACID needed, existing Postgres | Free |
| pgvector + pgvectorscale | <50M vectors, need higher throughput | Free |
| Qdrant | Sub-10ms latency requirements | Free self-hosted, ~$65/mo managed |
| Pinecone | Zero-ops, compliance requirements | $100-$2000+/mo |
| Milvus | Billion+ vectors, GPU infrastructure | Free self-hosted, ~$65/mo managed |
| Weaviate | Hybrid search (BM25+vector), multi-modal | Free self-hosted, ~$25/mo managed |

**Key finding: pgvector + pgvectorscale now delivers 471 QPS at 99% recall on 50M vectors** — 11.4x better than Qdrant and 28x lower latency than Pinecone.

**Verdict: Stay with pgvector.** Consider:
1. Switching index type from IVFFLAT to HNSW (better recall/latency trade-off)
2. Adding pgvectorscale for production workloads
3. This is the right architecture — no need for a separate vector database at this scale

---

## 3. Priority Upgrade Roadmap

### Tier 1: High Impact, Do Now

| # | Action | Impact | Effort |
|---|--------|--------|--------|
| 1 | **Replace all-MiniLM-L6-v2 with BGE-M3** | Critical — current model truncates 512-token chunks to 256 tokens, losing ~50% of content | Medium — requires re-embedding all documents, schema change (384→1024 dims) |
| 2 | **Upgrade sentence-transformers to 5.2.3** | Enables SparseEncoder for hybrid search | Low — pip upgrade |
| 3 | **Upgrade FastAPI to 0.135.1** | SSE support for real-time progress streaming | Low — pip upgrade, test endpoints |

### Tier 2: Important, Plan Soon

| # | Action | Impact | Effort |
|---|--------|--------|--------|
| 4 | **Upgrade Docling to 2.76.0** | PPTX/XLSX support, VLM OCR, performance improvements | Low — pip upgrade |
| 5 | **Upgrade Crawl4AI to 0.8.0** | 5-10x faster prefetch, crash recovery | Low — pip upgrade |
| 6 | **Switch pgvector index from IVFFLAT to HNSW** | Better recall/latency at same cost | Low — recreate index |
| 7 | **Upgrade asyncpg to 0.31.0** | Bug fixes, compatibility | Low — pip upgrade |

### Tier 3: Nice to Have, Future

| # | Action | Impact | Effort |
|---|--------|--------|--------|
| 8 | **Add pgvectorscale** | 11.4x throughput improvement on vector queries | Medium — install extension, configure |
| 9 | **Consider hybrid search (BGE-M3 sparse + dense)** | Better retrieval quality (BM25-style keyword matching + semantic) | High — requires sparse encoder integration |
| 10 | **Add Alembic for schema migrations** | Safer database schema changes | Medium — setup + migration scripts |
| 11 | **Evaluate jina-embeddings-v5** | Feb 2026 release, SOTA on MMTEB | Medium — benchmark against BGE-M3 |

---

## 4. Embedding Model Deep Dive

This is the most impactful area for improvement. Here's a detailed comparison:

```
                    EMBEDDING MODEL COMPARISON
  ┌──────────────────────────────────────────────────────────────┐
  │                                                              │
  │  Current: all-MiniLM-L6-v2                                   │
  │  ├── Parameters: 22M (tiny)                                  │
  │  ├── Dimensions: 384                                         │
  │  ├── Context: 256 tokens ◄── PROBLEM: chunks are 512 tokens │
  │  ├── Languages: English-focused                              │
  │  └── MTEB Rank: Low                                          │
  │                                                              │
  │  Recommended: BGE-M3                                         │
  │  ├── Parameters: 560M (25x larger)                           │
  │  ├── Dimensions: 1024 (2.7x more expressive)                 │
  │  ├── Context: 8,192 tokens ◄── Covers full chunks            │
  │  ├── Languages: 100+ languages                               │
  │  ├── MTEB Rank: Top 5                                        │
  │  └── Bonus: Dense + Sparse + Multi-Vector in one model       │
  │                                                              │
  │  Upgrade Impact:                                              │
  │  ┌────────────────────────────────────────────────────────┐  │
  │  │  Before: 512-token chunk → truncated to 256 → 384d vec│  │
  │  │  After:  512-token chunk → full 512 used  → 1024d vec │  │
  │  │                                                        │  │
  │  │  Result: ~2x more content captured per chunk           │  │
  │  │          ~2.7x more expressive vector space            │  │
  │  │          Hybrid search capability unlocked             │  │
  │  └────────────────────────────────────────────────────────┘  │
  └──────────────────────────────────────────────────────────────┘
```

**Migration steps:**
1. Upgrade sentence-transformers to 5.2.3
2. Update `EmbeddingService` to use `BAAI/bge-m3`
3. Update `ChunkingService` tokenizer to match BGE-M3
4. Alter database: `ALTER TABLE embeddings ALTER COLUMN embedding TYPE vector(1024)`
5. Re-embed all existing documents
6. Rebuild pgvector index for new dimensions

---

## 5. Version Upgrade Commands

```bash
pip install --upgrade \
    "fastapi[standard]==0.135.1" \
    "sentence-transformers==5.2.3" \
    "docling==2.76.0" \
    "crawl4ai==0.8.0" \
    "asyncpg==0.31.0"
```

---

## 6. Conclusion

The application's technology choices were sound when it was built. The most critical finding is the **embedding model mismatch**: the current all-MiniLM-L6-v2 model has a 256-token context window but is being fed 512-token chunks, meaning roughly half of each chunk's semantic content is being silently discarded during embedding. Upgrading to BGE-M3 would immediately fix this data loss and dramatically improve search quality.

All other library choices remain the right ones for this use case. The primary action is upgrading to current versions to pick up performance improvements, security fixes, and new features (particularly FastAPI's SSE support and Crawl4AI's prefetch mode).
