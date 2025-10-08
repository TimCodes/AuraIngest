-- Database: aura_trading_system

-- Enum types
CREATE TYPE document_type AS ENUM ('pdf', 'docx', 'txt', 'video', 'image');
CREATE TYPE processing_status AS ENUM ('queued', 'processing', 'completed', 'failed', 'partial');
CREATE TYPE extraction_type AS ENUM ('text', 'image', 'frame', 'ocr_text');

-- Main documents table
CREATE TABLE documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    original_filename VARCHAR(255) NOT NULL,
    file_type document_type NOT NULL,
    file_size_bytes BIGINT NOT NULL,
    file_hash VARCHAR(64) NOT NULL, -- SHA-256 hash for deduplication
    s3_bucket VARCHAR(255) NOT NULL,
    s3_key VARCHAR(500) NOT NULL,
    upload_timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    user_id VARCHAR(255), -- Reference to user system
    metadata JSONB DEFAULT '{}', -- Flexible metadata storage
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(file_hash) -- Prevent duplicate uploads
);

-- Processing jobs table
CREATE TABLE processing_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    celery_task_id VARCHAR(255) UNIQUE,
    status processing_status NOT NULL DEFAULT 'queued',
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,
    progress_percentage INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Extracted content table
CREATE TABLE extracted_content (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    job_id UUID REFERENCES processing_jobs(id) ON DELETE SET NULL,
    extraction_type extraction_type NOT NULL,
    content_text TEXT, -- For extracted text
    s3_bucket VARCHAR(255), -- For extracted images/frames
    s3_key VARCHAR(500),
    page_number INTEGER, -- For PDFs
    frame_number INTEGER, -- For videos
    timestamp_ms INTEGER, -- Video timestamp in milliseconds
    bounding_box JSONB, -- {"x": 0, "y": 0, "width": 100, "height": 100}
    confidence_score FLOAT, -- For OCR confidence
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Chart detection results
CREATE TABLE detected_charts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    source_content_id UUID REFERENCES extracted_content(id) ON DELETE CASCADE,
    chart_type VARCHAR(100), -- 'candlestick', 'line', 'bar', etc.
    s3_bucket VARCHAR(255) NOT NULL,
    s3_key VARCHAR(500) NOT NULL,
    bounding_box JSONB NOT NULL,
    confidence_score FLOAT,
    detected_indicators TEXT[], -- Array of detected indicator names
    timeframe VARCHAR(20), -- '1H', '1D', etc.
    symbol VARCHAR(50), -- Detected trading symbol
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- OCR results table
CREATE TABLE ocr_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    chart_id UUID REFERENCES detected_charts(id) ON DELETE CASCADE,
    content_id UUID REFERENCES extracted_content(id) ON DELETE CASCADE,
    extracted_text TEXT NOT NULL,
    confidence_score FLOAT,
    language_code VARCHAR(10),
    bounding_boxes JSONB, -- Array of bounding boxes for each word
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Processing metrics table for monitoring
CREATE TABLE processing_metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES processing_jobs(id) ON DELETE CASCADE,
    metric_name VARCHAR(100) NOT NULL,
    metric_value FLOAT NOT NULL,
    unit VARCHAR(50),
    recorded_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX idx_documents_user_id ON documents(user_id);
CREATE INDEX idx_documents_upload_timestamp ON documents(upload_timestamp DESC);
CREATE INDEX idx_processing_jobs_status ON processing_jobs(status);
CREATE INDEX idx_processing_jobs_document_id ON processing_jobs(document_id);
CREATE INDEX idx_extracted_content_document_id ON extracted_content(document_id);
CREATE INDEX idx_extracted_content_type ON extracted_content(extraction_type);
CREATE INDEX idx_detected_charts_document_id ON detected_charts(document_id);
CREATE INDEX idx_processing_metrics_job_id ON processing_metrics(job_id);
CREATE INDEX idx_documents_metadata ON documents USING GIN (metadata);
CREATE INDEX idx_extracted_content_metadata ON extracted_content USING GIN (metadata);

-- Trigger to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_documents_updated_at BEFORE UPDATE ON documents
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_processing_jobs_updated_at BEFORE UPDATE ON processing_jobs
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();