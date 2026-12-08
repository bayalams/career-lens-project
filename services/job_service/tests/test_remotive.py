from datetime import date

import pytest
import requests

from wayfinder_jobs.connectors.remotive import RemotiveConnector
from wayfinder_jobs.silver import normalize_remotive_job


def test_normalize_remotive_full_payload():
    payload = {
        "id": 12345,
        "url": "https://remotive.com/remote-jobs/data/data-engineer-12345",
        "title": "  Data Engineer  ",
        "company_name": "RemoteCo",
        "category": "Data",
        "tags": ["Python", "PostgreSQL", "  "],
        "job_type": "full_time",
        "publication_date": "2026-12-07T14:30:00",
        "candidate_required_location": "Europe, Worldwide",
        "salary": "$90k - $110k",
        "description": "<p>Build <b>data</b> pipelines &amp; analytics.</p>",
    }

    clean = normalize_remotive_job(payload)

    assert clean["title"] == "Data Engineer"
    assert clean["company_name"] == "RemoteCo"
    assert clean["area_label"] == "Data"
    assert clean["work_mode"] == "remote"
    assert clean["country_code"] is None
    assert clean["locations"] == ["Europe", "Worldwide"]
    assert clean["schedule"] == ["full-time"]
    assert clean["skills"] == ["Python", "PostgreSQL"]
    assert clean["summary"] == "Build data pipelines & analytics."
    assert clean["posted_at"] == date(2026, 12, 7)
    assert clean["is_active"] is True


def test_remotive_connector_fetches_and_counts_request(monkeypatch):
    connector = RemotiveConnector()

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"jobs": [{"id": 1}, {"id": 2}]}

    monkeypatch.setattr(connector.session, "get", lambda *a, **kw: FakeResponse())

    jobs = connector.fetch_batch(max_pages=1, limit=200)

    assert len(jobs) == 2
    assert connector.requests_made == 1


def test_remotive_connector_zero_pages_makes_no_request():
    connector = RemotiveConnector()

    assert connector.fetch_batch(max_pages=0, limit=200) == []
    assert connector.requests_made == 0


def test_remotive_connector_counts_failed_request(monkeypatch):
    connector = RemotiveConnector()

    class FailingResponse:
        def raise_for_status(self):
            raise requests.HTTPError("429 Too Many Requests")

    monkeypatch.setattr(connector.session, "get", lambda *a, **kw: FailingResponse())

    with pytest.raises(requests.HTTPError):
        connector.fetch_batch(max_pages=1, limit=200)

    assert connector.requests_made == 1