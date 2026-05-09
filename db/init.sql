CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS api_chunks (
    id          BIGSERIAL PRIMARY KEY,
    endpoint    TEXT,
    method      TEXT,
    chunk_text  TEXT NOT NULL,
    embedding   vector(384),
    metadata    JSONB DEFAULT '{}',
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS api_chunks_embedding_idx
    ON api_chunks
    USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS api_chunks_metadata_idx
    ON api_chunks
    USING gin (metadata);

CREATE TABLE IF NOT EXISTS task_runs (
    id           BIGSERIAL PRIMARY KEY,
    task_id      TEXT NOT NULL UNIQUE,
    query        TEXT,
    status       TEXT DEFAULT 'PENDING',
    exit_code    INT,
    duration_ms  INT,
    created_at   TIMESTAMPTZ DEFAULT NOW(),
    updated_at   TIMESTAMPTZ DEFAULT NOW()
);