ALTER TABLE silver.jobs
    ADD COLUMN IF NOT EXISTS country_code TEXT,
    ADD COLUMN IF NOT EXISTS skills TEXT [] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS experience_level TEXT;

CREATE INDEX IF NOT EXISTS idx_silver_jobs_country_code
    ON silver.jobs (country_code);

CREATE INDEX IF NOT EXISTS idx_silver_jobs_country_code
    ON silver.jobs (country_code);

CREATE INDEX IF NOT EXISTS idx_silver_jobs_skills_gin
    ON silver.jobs USING GIN (skills);

UPDATE silver.jobs
SET country_code = 'PT'
WHERE source = 'radar_emprego'
    AND country_code IS NULL;