CREATE OR REPLACE VIEW monitoring.v_ingestions_run_stats AS SELECT
    is AS run_id,
    source,
    status,
    started_at,
    finished_at,
    ROUND(EXTRACT(EPOCH FROM)finished_at - started_at))::numeric, 2)
AS duration_seconds,
    requests_made,
    records_retrieved,
    records_inserted,
    records_skipped,
    CASE 
        WHEN records_retrieved > 0
            THEN ROUND((records_skipped::numeric / records_retrieved))
* 100, 1)
        ELSE 0
    END AS skip_rate_pct,
    error_message
FROM monitoring.ingestion_runs;

CREATE OR REPLACE VIEW monitoring.v_source_daily_usage AS
SELECT 
    source,
    (started_at AT TIME ZONE 'UTC')::date AS day_utc,
    COUNT(*) AS total_runs,
    COUNT(*) FILTER (WHERE status = 'succeeded') AS succeeded_runs,
    COUNT(*) FILTER (WHERE status = 'failed') AS failed_runs,
    COALESCE(SUM(requests_made), 0) AS requests_used,
    COALESCE(SUM(records_retrieved), 0) AS records_retrieved,
    COALESCE(SUM(records_inserted), 0) AS records_inserted,
    COALESCE(SUM(records_skipped), 0) AS records_skipped,
    ROUND(AVG(EXTRACT(EPOCH FROM (finished_at - started_at)))::numeric, 2) AS avg_duration_seconds
FROM monitoring.ingestion_runs
GROUP BY source, (started_at AT TIME ZONE 'UTC')::date;

CREATE OR REPLACE VIEW monitoring.v_bronze_source_overview AS
SELECT
    source,
    COUNT(*) AS total_raw_rows,
    COUNT(DISTINCT external_id) AS unique_jobs,
    COUNT(DISTINCT (external_id, payload_hash)) AS unique_versions,
    MIN(ingested_at) AS first_ingested_at,
    MAX(ingested_at) AS last_ingested_at
FROM bronze.jobs_raw
GROUP BY source;

CREATE OR REPLACE VIEW monitoring.v_bronze_field_completeness AS
WITH latest_jobs AS (
    SELECT
        source,
        external_id,
        payload,
        ROW_NUMBER() OVER (
            PARTITION BY source, external_id
            ORDER BY ingested_at DESC, id DESC
        ) AS rn
    FROM bronze.jobs_raw
),
current_jobs AS (
    SELECT source, external_id, payload
    FROM latest_jobs
    WHERE rn = 1
),
source_totals AS (
    SELECT source, COUNT(*) AS total_unique_jobs
    FROM current_jobs
    GROUP BY source
),
exploded AS (
    SELECT
        cj.source,
        kv.key AS field_name,
        kv.value AS field_value
    FROM current_jobs cj
    CROSS JOIN LATERAL jsonb_each(cj.payload) AS kv(key, value)
)
SELECT
    e.source,
    e.field_name,
    st.total_unique_jobs,
    COUNT(*) FILTER (
        WHERE e.field_value IS NOT NULL
          AND e.field_value <> 'null'::jsonb
          AND e.field_value <> '""'::jsonb
          AND e.field_value <> '[]'::jsonb
          AND e.field_value <> '{}'::jsonb
    ) AS populated_jobs,
    ROUND(
        (
            COUNT(*) FILTER (
                WHERE e.field_value IS NOT NULL
                  AND e.field_value <> 'null'::jsonb
                  AND e.field_value <> '""'::jsonb
                  AND e.field_value <> '[]'::jsonb
                  AND e.field_value <> '{}'::jsonb
            )::numeric / st.total_unique_jobs
        ) * 100,
        1
    ) AS completeness_pct
FROM exploded e
JOIN source_totals st ON st.source = e.source
GROUP BY e.source, e.field_name, st.total_unique_jobs;
