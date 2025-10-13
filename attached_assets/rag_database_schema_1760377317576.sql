-- Additional tables for RAG support

-- Document chunks table
CREATE TABLE document_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    content_hash VARCHAR(64) NOT NULL, -- For deduplication
    chunk_size INTEGER NOT NULL, -- Number of tokens
    start_page INTEGER,
    end_page INTEGER,
    start_char INTEGER, -- Character position in original document
    end_char INTEGER,
    metadata JSONB DEFAULT '{}', -- Additional chunk metadata
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(document_id, chunk_index)
);

-- Embeddings table
CREATE TABLE embeddings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    chunk_id UUID NOT NULL REFERENCES document_chunks(id) ON DELETE CASCADE,
    embedding_model VARCHAR(100) NOT NULL, -- 'openai-ada-002', 'sentence-transformers/all-MiniLM-L6-v2', etc.
    embedding_version VARCHAR(20) NOT NULL,
    vector_dimension INTEGER NOT NULL,
    vector_id VARCHAR(100), -- ID in vector database
    collection_name VARCHAR(100), -- Vector DB collection/index name
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(chunk_id, embedding_model, embedding_version)
);

-- Trading context table (domain-specific enhancements)
CREATE TABLE trading_context (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    chunk_id UUID NOT NULL REFERENCES document_chunks(id) ON DELETE CASCADE,
    identified_instruments TEXT[], -- ['EUR/USD', 'ES', etc.]
    identified_indicators TEXT[], -- ['SMA', 'RSI', etc.]
    identified_patterns TEXT[], -- ['head_and_shoulders', 'breakout', etc.]
    timeframes TEXT[], -- ['1H', '1D', etc.]
    strategy_type VARCHAR(100), -- 'trend_following', 'mean_reversion', etc.
    risk_parameters JSONB, -- {stop_loss: 0.02, take_profit: 0.05, etc.}
    confidence_score FLOAT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Chunk relationships table (for maintaining document structure)
CREATE TABLE chunk_relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parent_chunk_id UUID NOT NULL REFERENCES document_chunks(id) ON DELETE CASCADE,
    child_chunk_id UUID NOT NULL REFERENCES document_chunks(id) ON DELETE CASCADE,
    relationship_type VARCHAR(50), -- 'sequential', 'hierarchical', 'reference'
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(parent_chunk_id, child_chunk_id, relationship_type)
);

-- Query logs for RAG analytics
CREATE TABLE rag_query_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    query_text TEXT NOT NULL,
    query_embedding_id UUID REFERENCES embeddings(id),
    retrieved_chunks UUID[], -- Array of chunk IDs
    relevance_scores FLOAT[], -- Similarity scores for each chunk
    reranked_chunks UUID[], -- After reranking
    final_context_size INTEGER, -- Tokens in final context
    response_generated BOOLEAN DEFAULT false,
    user_feedback VARCHAR(20), -- 'helpful', 'not_helpful', null
    latency_ms INTEGER,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Embedding generation jobs
CREATE TABLE embedding_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    job_type VARCHAR(50) NOT NULL, -- 'initial', 'update', 'reindex'
    status VARCHAR(20) NOT NULL DEFAULT 'pending', -- 'pending', 'processing', 'completed', 'failed'
    total_chunks INTEGER,
    processed_chunks INTEGER DEFAULT 0,
    failed_chunks INTEGER DEFAULT 0,
    embedding_model VARCHAR(100),
    error_message TEXT,
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Cached semantic search results
CREATE TABLE semantic_cache (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    query_hash VARCHAR(64) NOT NULL, -- Hash of query for lookup
    query_text TEXT NOT NULL,
    result_chunks UUID[], -- Cached chunk IDs
    relevance_scores FLOAT[],
    embedding_model VARCHAR(100),
    expires_at TIMESTAMP WITH TIME ZONE,
    hit_count INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_accessed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(query_hash, embedding_model)
);

-- Indexes for performance
CREATE INDEX idx_document_chunks_document_id ON document_chunks(document_id);
CREATE INDEX idx_document_chunks_content_hash ON document_chunks(content_hash);
CREATE INDEX idx_embeddings_chunk_id ON embeddings(chunk_id);
CREATE INDEX idx_embeddings_vector_id ON embeddings(vector_id);
CREATE INDEX idx_embeddings_collection ON embeddings(collection_name);
CREATE INDEX idx_trading_context_chunk_id ON trading_context(chunk_id);
CREATE INDEX idx_trading_context_instruments ON trading_context USING GIN (identified_instruments);
CREATE INDEX idx_trading_context_indicators ON trading_context USING GIN (identified_indicators);
CREATE INDEX idx_chunk_relationships_parent ON chunk_relationships(parent_chunk_id);
CREATE INDEX idx_chunk_relationships_child ON chunk_relationships(child_chunk_id);
CREATE INDEX idx_rag_query_logs_created ON rag_query_logs(created_at DESC);
CREATE INDEX idx_embedding_jobs_document_id ON embedding_jobs(document_id);
CREATE INDEX idx_embedding_jobs_status ON embedding_jobs(status);
CREATE INDEX idx_semantic_cache_query_hash ON semantic_cache(query_hash);
CREATE INDEX idx_semantic_cache_expires ON semantic_cache(expires_at);

-- Function to clean expired cache entries
CREATE OR REPLACE FUNCTION clean_expired_cache() RETURNS void AS $$
BEGIN
    DELETE FROM semantic_cache WHERE expires_at < NOW();
END;
$$ LANGUAGE plpgsql;

-- Materialized view for embedding statistics
CREATE MATERIALIZED VIEW embedding_statistics AS
SELECT 
    d.id as document_id,
    d.original_filename,
    COUNT(DISTINCT dc.id) as total_chunks,
    COUNT(DISTINCT e.id) as total_embeddings,
    ARRAY_AGG(DISTINCT e.embedding_model) as embedding_models,
    MAX(e.created_at) as last_embedded_at,
    AVG(dc.chunk_size) as avg_chunk_size
FROM documents d
LEFT JOIN document_chunks dc ON d.id = dc.document_id
LEFT JOIN embeddings e ON dc.id = e.chunk_id
GROUP BY d.id, d.original_filename;

-- Refresh the materialized view periodically
CREATE INDEX idx_embedding_statistics_document_id ON embedding_statistics(document_id);