import psycopg
import pytest

from careerlens_jobs.database import get_connection
from careerlens_jobs.hashing import calculate_payload_hash
from careerlens_jobs.ingestion import IngestionResult, insert_raw_jobs

TEST_SOURCE = "__test_ingestion__"


def _delete_test_rows() -> None:
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM bronze.jobs_raw WHERE source = %s",
                (TEST_SOURCE,),
            )


def _fetch_stored_rows(external_id: str) -> list[tuple[dict, str]]:
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT payload, payload_hash
                FROM bronze.jobs_raw
                WHERE source = %s AND external_id = %s
                ORDER BY ingested_at ASC, id ASC
                """,
                (TEST_SOURCE, external_id),
            )
            return cursor.fetchall()


@pytest.fixture
def clean_test_source():
    _delete_test_rows()
    yield
    _delete_test_rows()


def test_empty_batch_returns_zero_counts():
    result = insert_raw_jobs(source=TEST_SOURCE, jobs=[])

    assert result == IngestionResult(retrieved=0, inserted=0, skipped=0)


@pytest.mark.parametrize(
    "bad_job",
    [
        {"title": "Missing ID"},
        {"id": None, "title": "Null ID"},
        {"id": "   ", "title": "Blank ID"},
    ],
)
def test_invalid_job_id_raises_value_error(bad_job):
    with pytest.raises(ValueError):
        insert_raw_jobs(source=TEST_SOURCE, jobs=[bad_job])


def test_inserts_new_and_skips_unchanged_job(clean_test_source):
    job_a = {"id": "101", "title": "Data Engineer", "remote": True}
    job_a_reordered = {"remote": True, "title": "Data Engineer", "id": "101"}

    first = insert_raw_jobs(source=TEST_SOURCE, jobs=[job_a])
    second = insert_raw_jobs(source=TEST_SOURCE, jobs=[job_a_reordered])

    assert first == IngestionResult(retrieved=1, inserted=1, skipped=0)
    assert second == IngestionResult(retrieved=1, inserted=0, skipped=1)

    rows = _fetch_stored_rows("101")
    assert len(rows) == 1
    assert rows[0] == (job_a, calculate_payload_hash(job_a))


def test_inserts_modified_and_reverted_versions_across_runs(clean_test_source):
    job_a = {"id": "102", "title": "Data Analyst", "salary": 30000}
    job_b = {"id": "102", "title": "Data Analyst", "salary": 35000}

    r1 = insert_raw_jobs(source=TEST_SOURCE, jobs=[job_a])
    r2 = insert_raw_jobs(source=TEST_SOURCE, jobs=[job_b])
    r3 = insert_raw_jobs(source=TEST_SOURCE, jobs=[job_a])
    r4 = insert_raw_jobs(source=TEST_SOURCE, jobs=[job_a])

    assert r1 == IngestionResult(retrieved=1, inserted=1, skipped=0)
    assert r2 == IngestionResult(retrieved=1, inserted=1, skipped=0)
    assert r3 == IngestionResult(retrieved=1, inserted=1, skipped=0)
    assert r4 == IngestionResult(retrieved=1, inserted=0, skipped=1)

    rows = _fetch_stored_rows("102")
    assert [payload for payload, _ in rows] == [job_a, job_b, job_a]


def test_skips_duplicate_within_same_batch(clean_test_source):
    job_a = {"id": "103", "title": "Backend Engineer"}

    result = insert_raw_jobs(source=TEST_SOURCE, jobs=[job_a, job_a])

    assert result == IngestionResult(retrieved=2, inserted=1, skipped=1)
    assert len(_fetch_stored_rows("103")) == 1


def test_handles_reversion_within_same_batch(clean_test_source):
    job_a = {"id": "104", "title": "ML Engineer", "salary": 40000}
    job_b = {"id": "104", "title": "ML Engineer", "salary": 45000}

    first = insert_raw_jobs(source=TEST_SOURCE, jobs=[job_a, job_b, job_a])
    follow_up = insert_raw_jobs(source=TEST_SOURCE, jobs=[job_a])

    assert first == IngestionResult(retrieved=3, inserted=3, skipped=0)
    assert follow_up == IngestionResult(retrieved=1, inserted=0, skipped=1)

    rows = _fetch_stored_rows("104")
    assert [payload for payload, _ in rows] == [job_a, job_b, job_a]


def test_rolls_back_entire_batch_on_db_error(clean_test_source, monkeypatch):
    job_1 = {"id": "105", "title": "Valid job"}
    job_2 = {"id": "106", "title": "Triggers CHECK constraint failure"}

    def fake_hash(payload: dict) -> str:
        if payload["id"] == "106":
            return "invalid-hash"
        return calculate_payload_hash(payload)

    monkeypatch.setattr("careerlens_jobs.ingestion.calculate_payload_hash", fake_hash)

    with pytest.raises(psycopg.errors.CheckViolation):
        insert_raw_jobs(source=TEST_SOURCE, jobs=[job_1, job_2])

    assert _fetch_stored_rows("105") == []
    assert _fetch_stored_rows("106") == []
    