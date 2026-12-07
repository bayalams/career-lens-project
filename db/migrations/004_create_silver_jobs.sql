CREATE SCHEMA IF NOT EXISTS silver;

CREATE TABLE IF NOT EXISTS silver.jobs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,

    -- Core job attributes (source-agnostic for future sources)
    title TEXT NOT NULL,
    company_name TEXT,
    company_external_id TEXT,
    company_kind TEXT,
    area_code TEXT,
    area_label TEXT,
    profession TEXT,
    isco_code TEXT,
    isco_label TEXT,
    locations TEXT[] NOT NULL DEFAULT '{}',
    work_mode TEXT NOT NULL DEFAULT 'unknown',
    schedule TEXT[] NOT NULL DEFAULT '{}',
    summary TEXT,
    url TEXT,
    is_active BOOLEAN,

    -- Compensation (nullable; populated on ~10% of listings)
    salary_min NUMERIC(12, 2),
    salary_max NUMERIC(12, 2),
    salary_currency TEXT,
    salary_period TEXT,
    salary_confirmed BOOLEAN,

    -- Dates & language requirements
    posted_at DATE,
    closes_on DATE,
    portuguese_requirement TEXT,

    -- Lineage & incremental sync metadata
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_bronze_id BIGINT NOT NULL REFERENCES bronze.jobs_raw(id),
    last_bronze_ingested_at TIMESTAMPTZ NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    transformed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_silver_jobs_source_external_id
        UNIQUE (source, external_id),
    CONSTRAINT chk_silver_jobs_work_mode
        CHECK (work_mode IN ('remote', 'hybrid', 'onsite', 'unknown')),
    CONSTRAINT chk_silver_jobs_salary_range
        CHECK (
            (salary_min IS NULL OR salary_min >= 0)
            AND (salary_max IS NULL OR salary_max >= 0)
            AND (salary_min IS NULL OR salary_max IS NULL OR salary_max >= salary_min)
        ),
    CONSTRAINT chk_silver_jobs_payload_hash_format
        CHECK (payload_hash ~ '^[0-9a-f]{64}$')
);

CREATE INDEX IF NOT EXISTS idx_silver_jobs_work_mode
    ON silver.jobs (work_mode);

CREATE INDEX IF NOT EXISTS idx_silver_jobs_posted_at
    ON silver.jobs (posted_at DESC);

CREATE INDEX IF NOT EXISTS idx_silver_jobs_locations_gin
    ON silver.jobs USING GIN (locations);