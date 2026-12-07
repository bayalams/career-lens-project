import pytest
import requests

from careerlens_jobs.connectors.radar_emprego import RadarEmpregoConnector
from careerlens_jobs.database import get_connection
from careerlens_jobs.ingestion import insert_raw_jobs
from careerlens_jobs.monitoring import (
    calculate_allowed_pages,
    finish_ingestion_run,
    get_requests_used_today,
    sanitize_error_message,
    start_ingestion_run,
)   

TEST_SOURCE = "__test_monitoring__"

def _delete_test_rows() -> None:
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM bronze.jobs_raw WHERE source = %s",
                (TEST_SOURCE,),
            )
            cursor.execute(
                "DELETE FROM monitoring.ingestion_runs WHERE source = %s",
                (TEST_SOURCE,),
            )


@pytest.fixture
def clean_monitoring_source():
    _delete_test_rows()
    yield
    _delete_test_rows()


@pytest.mark.parametrize(
    ("requested", "used", "limit", "expected"),
    [
        (3, 0, 100, 3),
        (3, 98, 100, 2),
        (3, 100, 100, 0),
        (3, 105, 100, 0),
        (0, 0, 100, 0),
    ],
)
def test_calculate_allowed_pages(requested, used, limit, expected):
    assert calculate_allowed_pages(requested, used, limit) == expected


def test_sanitize_error_message_redacts_secrets_and_truncates():
    exc = RuntimeError("Auth failed for key=secret-api-key and pw=db-pass " + "x" * 100)

    cleaned = sanitize_error_message(
        exc,
        secrets=("secret-api-key", "db-pass"),
        max_length=70,
    )

    assert "secret-api-key" not in cleaned
    assert "db-pass" not in cleaned
    assert "***" in cleaned
    assert len(cleaned) == 70
    assert cleaned.endswith("...")


def test_ingestion_run_lifecycle_in_postgres(clean_monitoring_source):
    run_id = start_ingestion_run(TEST_SOURCE)

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT status, finished_at, requests_made
                FROM monitoring.ingestion_runs
                WHERE id = %s
                """,
                (run_id,),
            )
            assert cursor.fetchone() == ("running", None, 0)

    finish_ingestion_run(
        run_id,
        status="succeeded",
        requests_made=3,
        records_retrieved=60,
        records_inserted=12,
        records_skipped=48,
    )

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT status, requests_made, records_retrieved,
                       records_inserted, records_skipped, error_message
                FROM monitoring.ingestion_runs
                WHERE id = %s
                """,
                (run_id,),
            )
            assert cursor.fetchone() == ("succeeded", 3, 60, 12, 48, None)


def test_get_requests_used_today_sums_only_current_utc_day(clean_monitoring_source):
    run_1 = start_ingestion_run(TEST_SOURCE)
    finish_ingestion_run(run_1, status="succeeded", requests_made=3)

    run_2 = start_ingestion_run(TEST_SOURCE)
    finish_ingestion_run(run_2, status="failed", requests_made=2, error_message="Timeout")

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO monitoring.ingestion_runs (source, started_at, status, requests_made)
                VALUES (%s, NOW() - INTERVAL '2 days', 'succeeded', 50)
                """,
                (TEST_SOURCE,),
            )

    assert get_requests_used_today(TEST_SOURCE) == 5


def test_insert_raw_jobs_links_rows_to_run_id(clean_monitoring_source):
    run_id = start_ingestion_run(TEST_SOURCE)
    insert_raw_jobs(
        source=TEST_SOURCE,
        jobs=[{"id": "201", "title": "Data Engineer"}],
        run_id=run_id,
    )

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT run_id
                FROM bronze.jobs_raw
                WHERE source = %s AND external_id = '201'
                """,
                (TEST_SOURCE,),
            )
            assert cursor.fetchone() == (run_id,)


def test_connector_counts_requests_even_when_page_fails(monkeypatch):
    connector = RadarEmpregoConnector("fake-key")
    calls = 0

    class FakeResponse:
        def __init__(self, payload, should_fail=False):
            self._payload = payload
            self._should_fail = should_fail

        def raise_for_status(self):
            if self._should_fail:
                raise requests.HTTPError("500 Server Error")

        def json(self):
            return self._payload

    def fake_get(url, params, timeout):
        nonlocal calls
        calls += 1
        if calls == 1:
            return FakeResponse({"jobs": [{"id": "1"}], "limit": 20, "next": "page-2"})
        return FakeResponse({}, should_fail=True)

    monkeypatch.setattr(connector.session, "get", fake_get)

    with pytest.raises(requests.HTTPError):
        connector.fetch_batch(max_pages=3, limit=20)

    assert connector.requests_made == 2