from psycopg.types.json import Jsonb
from careerlens_jobs.database import get_connection

def insert_raw_jobs(source: str, jobs: list[dict]) -> int:
    
    query = """
        INSERT INTO bronze.jobs_raw (
            source,
            external_id,
            payload
        )
        VALUES (%s, %s, %s)
    """

    records = [
        (source, str(job["id"]), Jsonb(job))
        for job in jobs
    ]

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.executemany(query, records)

    return len(records)
    