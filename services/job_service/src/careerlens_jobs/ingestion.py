from dataclasses import dataclass

from psycopg.types.json import Jsonb

from careerlens_jobs.database import get_connection
from careerlens_jobs.hashing import calculate_payload_hash

@dataclass(frozen=True)
class IngestionResult:
    """Summary counts for a single raw-job ingestion batch."""

    retrieved: int
    inserted: int
    skipped: int

def _extract_external_id(job: dict) -> str:
    raw_id = job.get("id")
    if raw_id is None or not str(raw_id).strip():
        raise ValueError("Job payload must contain a non-empty 'id' field.")
    return str(raw_id)

def insert_raw_jobs(source: str, jobs: list[dict], run_id: int | None = None) -> IngestionResult:
    """Insert new or changed job payloads into bronze.jobs_raw."""
    if not jobs:
        return IngestionResult(retrieved=0, inserted=0, skipped=0)

    #Validate and hash in Python before opening the transaction so the lock is held briefly.
    prepared = [
        (_extract_external_id(job), job, calculate_payload_hash(job))
        for job in jobs
    ]
    external_ids = list({ext_id for ext_id, _, _ in prepared})

    lastest_hashes_query = """
        WITH ranked AS (
            SELECT
                external_id,
                payload_hash,
                ROW_NUMBER() OVER (
                    PARTITION BY external_id
                    ORDER BY ingested_at DESC, id DESC
                ) AS rn
            FROM bronze.jobs_raw
            WHERE source = %s
                AND external_id = ANY(%s)
        )
        SELECT external_id, payload_hash
        FROM ranked
        WHERE rn = 1
    """

    insert_query = """
        INSERT INTO bronze.jobs_raw (
        source,
        external_id,
        payload,
        payload_hash,
        run_id
        )
        VALUES (%s, %s, %s, %s, %s)
    """

    with get_connection() as conn:
        with conn.cursor() as cursor:
            #serialize concurrent ingestion runs for the same source
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (source,))
            cursor.execute(lastest_hashes_query, (source, external_ids))
            lastest_hashes = dict(cursor.fetchall())

            records_to_insert = []
            skipped = 0

            for ext_id, job, payload_hash in prepared:
                if lastest_hashes.get(ext_id) == payload_hash:
                    skipped +=1
                    continue

                records_to_insert.append(
                    (source, ext_id, Jsonb(job), payload_hash, run_id)
                )
                lastest_hashes[ext_id] = payload_hash

            if records_to_insert:
                cursor.executemany(insert_query, records_to_insert)

        return IngestionResult(
            retrieved=len(jobs),
            inserted=len(records_to_insert),
            skipped=skipped
        )
        