from datetime import date
from decimal import Decimal

import pytest

from wayfinder_jobs.database import get_connection
from wayfinder_jobs.ingestion import insert_raw_jobs
from wayfinder_jobs.silver import (
    NORMALIZERS,
    SilverSyncResult,
    normalize_radar_emprego_job,
    sync_silver_jobs,
)

TEST_SOURCE = "__test_silver__"


def _delete_test_rows() -> None:
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM silver.jobs WHERE source = %s",
                (TEST_SOURCE,),
            )
            cursor.execute(
                "DELETE FROM bronze.jobs_raw WHERE source = %s",
                (TEST_SOURCE,),
            )


@pytest.fixture
def clean_silver_source(monkeypatch):
    monkeypatch.setitem(NORMALIZERS, TEST_SOURCE, normalize_radar_emprego_job)
    _delete_test_rows()
    yield
    _delete_test_rows()


def test_normalize_radar_emprego_full_payload():
    payload = {
        "id": 9001,
        "title": "  Data Engineer  ",
        "company": {"id": 42, "name": "Acme PT", "kind": "employer"},
        "area": {"code": "tech", "label": "Tecnologia"},
        "profession": "Engenheiro de Dados",
        "isco": {"code": "2512", "label": "Software developers"},
        "concelhos": ["Lisboa", "Porto", "  "],
        "remote": "hybrid",
        "schedule": ["full-time"],
        "summary": "Build clean data pipelines.",
        "url": "https://example.com/jobs/9001",
        "active": True,
        "salary": {
            "gross_monthly_min": 2500,
            "gross_monthly_max": 3200,
            "confirmed": True,
        },
        "posted_at": "2026-12-07",
        "closes_on": "2026-12-31",
        "portuguese": "not_required",
    }

    clean = normalize_radar_emprego_job(payload)

    assert clean["title"] == "Data Engineer"
    assert clean["company_name"] == "Acme PT"
    assert clean["company_external_id"] == "42"
    assert clean["company_kind"] == "employer"
    assert clean["area_code"] == "tech"
    assert clean["isco_code"] == "2512"
    assert clean["locations"] == ["Lisboa", "Porto"]
    assert clean["work_mode"] == "hybrid"
    assert clean["schedule"] == ["full-time"]
    assert clean["is_active"] is True
    assert clean["salary_min"] == Decimal("2500")
    assert clean["salary_max"] == Decimal("3200")
    assert clean["salary_currency"] == "EUR"
    assert clean["salary_period"] == "monthly"
    assert clean["salary_confirmed"] is True
    assert clean["posted_at"] == date(2026, 12, 7)
    assert clean["closes_on"] == date(2026, 12, 31)
    assert clean["portuguese_requirement"] == "not_required"


def test_normalize_handles_messy_and_sparse_values():
    payload = {
        "id": 9002,
        "title": "Analyst",
        "remote": "unexpected_value",
        "salary": {"gross_monthly_min": 4000, "gross_monthly_max": 3000},
        "posted_at": "not-a-date",
        "concelhos": None,
    }

    clean = normalize_radar_emprego_job(payload)

    assert clean["work_mode"] == "unknown"
    assert clean["salary_min"] == Decimal("3000")
    assert clean["salary_max"] == Decimal("4000")
    assert clean["posted_at"] is None
    assert clean["locations"] == []
    assert clean["company_name"] is None


def test_normalize_missing_title_raises_value_error():
    with pytest.raises(ValueError):
        normalize_radar_emprego_job({"id": 9003, "title": "   "})


def test_sync_silver_unknown_source_raises_value_error():
    with pytest.raises(ValueError):
        sync_silver_jobs("__unregistered_source__")


def test_sync_silver_jobs_inserts_skips_unchanged_and_updates(clean_silver_source):
    job_v1 = {
        "id": "501",
        "title": "Junior Data Engineer",
        "company": {"id": 10, "name": "Wayfinder Labs", "kind": "employer"},
        "remote": "remote",
        "concelhos": ["Porto"],
        "salary": {"gross_monthly_min": 2000, "gross_monthly_max": 2500, "confirmed": True},
        "posted_at": "2026-12-01",
    }
    job_v2 = {
        **job_v1,
        "title": "Data Engineer",
        "salary": {"gross_monthly_min": 2500, "gross_monthly_max": 3000, "confirmed": True},
    }

    insert_raw_jobs(source=TEST_SOURCE, jobs=[job_v1])

    first_sync = sync_silver_jobs(TEST_SOURCE)
    second_sync = sync_silver_jobs(TEST_SOURCE)

    assert first_sync == SilverSyncResult(processed=1, inserted=1, updated=0)
    assert second_sync == SilverSyncResult(processed=0, inserted=0, updated=0)

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT title, salary_min, first_seen_at, last_bronze_id
                FROM silver.jobs
                WHERE source = %s AND external_id = '501'
                """,
                (TEST_SOURCE,),
            )
            title_1, salary_1, first_seen_1, bronze_id_1 = cursor.fetchone()

    assert title_1 == "Junior Data Engineer"
    assert salary_1 == Decimal("2000.00")

    insert_raw_jobs(source=TEST_SOURCE, jobs=[job_v2])
    third_sync = sync_silver_jobs(TEST_SOURCE)

    assert third_sync == SilverSyncResult(processed=1, inserted=0, updated=1)

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT title, salary_min, first_seen_at, last_bronze_id
                FROM silver.jobs
                WHERE source = %s AND external_id = '501'
                """,
                (TEST_SOURCE,),
            )
            title_2, salary_2, first_seen_2, bronze_id_2 = cursor.fetchone()

    assert title_2 == "Data Engineer"
    assert salary_2 == Decimal("2500.00")
    assert first_seen_2 == first_seen_1
    assert bronze_id_2 > bronze_id_1