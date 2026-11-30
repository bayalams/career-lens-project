from careerlens_jobs.database import get_connection
from careerlens_jobs.hashing import calculate_payload_hash


def main():

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT id, payload
            FROM bronze.jobs_raw
            WHERE payload_hash IS NULL
        """).fetchall()

        records = [
            (calculate_payload_hash(payload), row_id)
            for row_id, payload in rows
        ]

        with conn.cursor() as cursor:
            cursor.executemany("""
                UPDATE bronze.jobs_raw
                SET payload_hash = %s
                WHERE id = %s
            """, records)

    print(f"Records backfilled: {len(records)}")


if __name__ == "__main__":
    main()