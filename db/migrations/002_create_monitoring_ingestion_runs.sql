CREATE SCHEMA IF NOT EXISTS monitoring;

CREATE TABLE IF NOT EXISTS monitoring.ingestion_runs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'running',
    requests_made INTEGER NOT NULL DEFAULT 0,
    records_retrieved INTEGER NOT NULL DEFAULT 0,
    records_inserted INTEGER NOT NULL DEFAULT 0,
    records_skipped INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    CONSTRAINT chk_ingestion_runs_status
        CHECK (status IN ('running', 'succeeded', 'failed')),
    CONSTRAINT chk_ingestion_runs_non_negative_counts
        CHECK (
            requests_made >= 0
            AND records_retrieved >= 0
            AND records_inserted >= 0
            AND records_skipped >= 0
        )
);

CREATE INDEX IF NOT EXISTS idx_ingestion_runs_source_started_at
    ON monitoring.ingestion_runs (source, started_at DESC);

ALTER TABLE bronze.jobs_raw
    ADD COLUMN IF NOT EXISTS run_id BIGINT REFERENCES monitoring.ingestion_runs(id);

CREATE INDEX IF NOT EXISTS idx_jobs_raw_run_id
    ON bronze.jobs_raw (run_id);