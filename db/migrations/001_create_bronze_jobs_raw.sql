CREATE SCHEMA IF NOT EXISTS bronze;

CREATE TABLE IF NOT EXISTS bronze.jobs_raw (
    id BIGINT GENERATES ALWAYS AS IDENTITY PRIMARY KEY,
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    payload JSONB NOT NULL,
    ingested_at TIMESTAMPZ NOT NULL DEFAULT NOW(),
    payload_hash VARCHAR(64) NOT NULL,
    CONSTRAINT chk_payload_hash_format CHECK (payload_hash ~ '^[0-9a-f]{64}$)
);

CREATE INDEX IF NOT EXISTS idx_jobs_raw_latest_version
    ON bronze.jobs_raw (source, external_id, ingested_at DESC, id DESC);
EOF