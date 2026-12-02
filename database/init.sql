-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Store uploaded documents
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    filename VARCHAR(255) NOT NULL,
    content BYTEA NOT NULL,
    file_size BIGINT NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',
    version INTEGER DEFAULT 1,
    region VARCHAR(50) NOT NULL,
    category VARCHAR(30) NOT NULL DEFAULT 'company_policy',
    scope VARCHAR(10) NOT NULL DEFAULT 'regional',
    allowed_roles TEXT[] NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Store document chunks and embeddings
CREATE TABLE IF NOT EXISTS document_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL
        REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding VECTOR(384),
    UNIQUE (document_id, chunk_index)
);

