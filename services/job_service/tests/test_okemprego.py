from datetime import date
from decimal import Decimal

import pytest
import requests

from wayfinder_jobs.connectors.okemprego import OkEmpregoConnector
from wayfinder_jobs.silver import normalize_okemprego_job


def test_normalize_okemprego_full_payload():
    payload = {
        "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
        "url": "https://www.okemprego.com/pt/empregos/data-engineer-123",
        "title": "  Data Engineer  ",
        "description": "Build analytics pipelines.",
        "company": "Acme Lda",
        "country": "pt",
        "city": "Lisboa",
        "region": "Lisboa",
        "location": {"municipality": {"name": "Lisboa"}},
        "remote": "full",
        "category": "it-data",
        "industry": "Software",
        "hoursType": "full-time",
        "experienceLevel": "Mid",
        "skills": ["Python", "SQL", "  "],
        "salary": {"min": 2500, "max": 3500, "currency": "eur", "period": "Monthly"},
        "postedAt": "2026-12-08T09:00:00Z",
        "validThrough": "2027-01-08T09:00:00Z",
    }

    clean = normalize_okemprego_job(payload)

    assert clean["title"] == "Data Engineer"
    assert clean["company_name"] == "Acme Lda"
    assert clean["country_code"] == "PT"
    assert clean["locations"] == ["Lisboa"]
    assert clean["work_mode"] == "remote"
    assert clean["area_code"] == "it-data"
    assert clean["area_label"] == "Software"
    assert clean["schedule"] == ["full-time"]
    assert clean["skills"] == ["Python", "SQL"]
    assert clean["experience_level"] == "mid"
    assert clean["summary"] == "Build analytics pipelines."
    assert clean["is_active"] is True
    assert clean["salary_min"] == Decimal("2500")
    assert clean["salary_max"] == Decimal("3500")
    assert clean["salary_currency"] == "EUR"
    assert clean["salary_period"] == "monthly"
    assert clean["posted_at"] == date(2026, 12, 8)
    assert clean["closes_on"] == date(2027, 1, 8)


def test_normalize_okemprego_fallbacks_and_sparse_fields():
    payload = {
        "id": "abc-123",
        "title": "Analyst",
        "city": "Porto",
        "remote": None,
        "salary": {},
    }

    clean = normalize_okemprego_job(payload)

    assert clean["locations"] == ["Porto"]
    assert clean["work_mode"] == "unknown"
    assert clean["salary_min"] is None
    assert clean["salary_currency"] is None
    assert clean["skills"] == []


def test_okemprego_connector_stops_when_no_next_link(monkeypatch):
    connector = OkEmpregoConnector(country="PT")
    pages = [
        {"data": [{"id": "1"}], "links": {"next": "https://example.com?page=2"}},
        {"data": [{"id": "2"}], "links": {"next": None}},
    ]

    class FakeResponse:
        def __init__(self, body):
            self._body = body

        def raise_for_status(self):
            return None

        def json(self):
            return self._body

    def fake_get(url, params, timeout):
        return FakeResponse(pages[params["page"] - 1])

    monkeypatch.setattr(connector.session, "get", fake_get)

    jobs = connector.fetch_batch(max_pages=4, per_page=50)

    assert [job["id"] for job in jobs] == ["1", "2"]
    assert connector.requests_made == 2


def test_okemprego_connector_counts_failed_page(monkeypatch):
    connector = OkEmpregoConnector(country="PT")

    class FakeResponse:
        def __init__(self, body, fail=False):
            self._body = body
            self._fail = fail

        def raise_for_status(self):
            if self._fail:
                raise requests.HTTPError("500 Server Error")

        def json(self):
            return self._body

    def fake_get(url, params, timeout):
        if params["page"] == 1:
            return FakeResponse({"data": [{"id": "1"}], "links": {"next": "page-2"}})
        return FakeResponse({}, fail=True)

    monkeypatch.setattr(connector.session, "get", fake_get)

    with pytest.raises(requests.HTTPError):
        connector.fetch_batch(max_pages=4, per_page=50)

    assert connector.requests_made == 2