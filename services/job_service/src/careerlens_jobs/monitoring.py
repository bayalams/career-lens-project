from careerlens_jobs.database import get_connection


def get_requests_used_today(source: str) -> int:
    """Return total API requests recorded for a source since 00:00 UTC today."""
    query = """
        SELECT COALESCE(SUM(requests_made), 0)
        FROM monitoring.ingestion_runs
        WHERE source = %s
          AND started_at >= DATE_TRUNC('day', NOW() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
    """
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(query, (source,))
            return int(cursor.fetchone()[0])


def calculate_allowed_pages(
    requested_pages: int,
    used_today: int,
    daily_limit: int,
) -> int:
    """Cap requested pages to the remaining daily request budget."""
    if requested_pages <= 0:
        return 0
    remaining = max(0, daily_limit - used_today)
    return min(requested_pages, remaining)


def start_ingestion_run(source: str) -> int:
    """Insert a new 'running' ingestion run and return its ID."""
    query = """
        INSERT INTO monitoring.ingestion_runs (source, status)
        VALUES (%s, 'running')
        RETURNING id
    """
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(query, (source,))
            return int(cursor.fetchone()[0])


def finish_ingestion_run(
    run_id: int,
    *,
    status: str,
    requests_made: int,
    records_retrieved: int = 0,
    records_inserted: int = 0,
    records_skipped: int = 0,
    error_message: str | None = None,
) -> None:
    """Update an ingestion run with final status, counts, and optional error."""
    query = """
        UPDATE monitoring.ingestion_runs
        SET finished_at = NOW(),
            status = %s,
            requests_made = %s,
            records_retrieved = %s,
            records_inserted = %s,
            records_skipped = %s,
            error_message = %s
        WHERE id = %s
    """
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                query,
                (
                    status,
                    requests_made,
                    records_retrieved,
                    records_inserted,
                    records_skipped,
                    error_message,
                    run_id,
                ),
            )


def sanitize_error_message(
    exc: Exception,
    secrets: tuple[str, ...] = (),
    max_length: int = 1000,
) -> str:
    """Format an exception message with secrets redacted and length bounded."""
    message = f"{type(exc).__name__}: {exc}"
    for secret in secrets:
        if secret:
            message = message.replace(secret, "***")
    if len(message) > max_length:
        return message[: max_length - 3] + "..."
    return message