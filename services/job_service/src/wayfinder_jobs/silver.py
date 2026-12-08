from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from wayfinder_jobs.database import get_connection

import html
import re

VALID_WORK_MODES = {"remote", "hybrid", "onsite", "unknown"}


@dataclass(frozen=True)
class SilverSyncResult:
    """Summary counts for a Bronze-to-Silver synchronization run."""

    processed: int
    inserted: int
    updated: int

def _strip_html(value: object) -> str | None:
    text = _clean_str(value)
    if not text:
        return None
    no_tags = re.sub(r"<[^>]+>", " ", text)
    collapsed = re.sub(r"\s+", " ", html.unescape(no_tags)).strip()
    return collapsed or None


def _clean_str(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


def _clean_str_list(values: object) -> list[str]:
    if not isinstance(values, list):
        return []
    return [cleaned for item in values if (cleaned := _clean_str(item)) is not None]


def _parse_date(value: object) -> date | None:
    text = _clean_str(value)
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _parse_decimal(value: object) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    return amount if amount >= 0 else None


def _normalize_work_mode(raw_value: object) -> str:
    mode = (_clean_str(raw_value) or "unknown").lower()
    if mode == "full":
        return "remote"
    return mode if mode in VALID_WORK_MODES else "unknown"


def normalize_radar_emprego_job(payload: dict) -> dict:
    """Transform a raw radar_emprego JSONB payload into silver.jobs fields."""
    title = _clean_str(payload.get("title"))
    if not title:
        raise ValueError("Job payload is missing a non-empty 'title' field.")

    company = payload.get("company") if isinstance(payload.get("company"), dict) else {}
    area = payload.get("area") if isinstance(payload.get("area"), dict) else {}
    isco = payload.get("isco") if isinstance(payload.get("isco"), dict) else {}
    salary = payload.get("salary") if isinstance(payload.get("salary"), dict) else {}

    salary_min = _parse_decimal(salary.get("gross_monthly_min"))
    salary_max = _parse_decimal(salary.get("gross_monthly_max"))
    if salary_min is not None and salary_max is not None and salary_max < salary_min:
        salary_min, salary_max = salary_max, salary_min

    has_salary = salary_min is not None or salary_max is not None
    salary_confirmed = (
        salary.get("confirmed") if isinstance(salary.get("confirmed"), bool) else None
    )
    is_active = (
        payload.get("active") if isinstance(payload.get("active"), bool) else None
    )

    return {
        "title": title,
        "company_name": _clean_str(company.get("name")),
        "company_external_id": _clean_str(company.get("id")),
        "company_kind": _clean_str(company.get("kind")),
        "area_code": _clean_str(area.get("code")),
        "area_label": _clean_str(area.get("label")),
        "profession": _clean_str(payload.get("profession")),
        "isco_code": _clean_str(isco.get("code")),
        "isco_label": _clean_str(isco.get("label")),
        "country_code": "PT",
        "locations": _clean_str_list(payload.get("concelhos")),
        "work_mode": _normalize_work_mode(payload.get("remote")),
        "schedule": _clean_str_list(payload.get("schedule")),
        "skills": [],
        "experience_level": None,
        "summary": _clean_str(payload.get("summary")),
        "url": _clean_str(payload.get("url")),
        "is_active": is_active,
        "salary_min": salary_min,
        "salary_max": salary_max,
        "salary_currency": "EUR" if has_salary else None,
        "salary_period": "monthly" if has_salary else None,
        "salary_confirmed": salary_confirmed,
        "posted_at": _parse_date(payload.get("posted_at")),
        "closes_on": _parse_date(payload.get("closes_on")),
        "portuguese_requirement": _clean_str(payload.get("portuguese")),
    }


def normalize_okemprego_job(payload: dict) -> dict:
    """Transform a raw okemprego JSONB payload into silver.jobs fields."""
    title = _clean_str(payload.get("title"))
    if not title:
        raise ValueError("Job payload is missing a non-empty 'title' field.")

    salary = payload.get("salary") if isinstance(payload.get("salary"), dict) else {}
    location = payload.get("location") if isinstance(payload.get("location"), dict) else {}
    municipality = (
        location.get("municipality")
        if isinstance(location.get("municipality"), dict)
        else {}
    )

    city = (
        _clean_str(municipality.get("name"))
        or _clean_str(payload.get("city"))
        or _clean_str(payload.get("region"))
    )
    locations = [city] if city else []

    hours_type = _clean_str(payload.get("hoursType"))
    schedule = [hours_type] if hours_type else []

    salary_min = _parse_decimal(salary.get("min"))
    salary_max = _parse_decimal(salary.get("max"))
    if salary_min is not None and salary_max is not None and salary_max < salary_min:
        salary_min, salary_max = salary_max, salary_min

    has_salary = salary_min is not None or salary_max is not None
    raw_country = _clean_str(payload.get("country"))
    raw_exp = _clean_str(payload.get("experienceLevel"))
    raw_currency = _clean_str(salary.get("currency"))
    raw_period = _clean_str(salary.get("period"))

    return {
        "title": title,
        "company_name": _clean_str(payload.get("company")),
        "company_external_id": None,
        "company_kind": None,
        "area_code": _clean_str(payload.get("category")),
        "area_label": _clean_str(payload.get("industry")),
        "profession": None,
        "isco_code": None,
        "isco_label": None,
        "country_code": raw_country.upper() if raw_country else None,
        "locations": locations,
        "work_mode": _normalize_work_mode(payload.get("remote")),
        "schedule": schedule,
        "skills": _clean_str_list(payload.get("skills")),
        "experience_level": raw_exp.lower() if raw_exp else None,
        "summary": _clean_str(payload.get("description")),
        "url": _clean_str(payload.get("url")),
        "is_active": True,
        "salary_min": salary_min,
        "salary_max": salary_max,
        "salary_currency": raw_currency.upper() if (has_salary and raw_currency) else None,
        "salary_period": raw_period.lower() if (has_salary and raw_period) else None,
        "salary_confirmed": None,
        "posted_at": _parse_date(payload.get("postedAt")),
        "closes_on": _parse_date(payload.get("validThrough")),
        "portuguese_requirement": None,
    }

def normalize_remotive_job(payload: dict) -> dict:
    """Transform a raw remotive JSONB payload into silver.jobs fields."""
    title = _clean_str(payload.get("title"))
    if not title:
        raise ValueError("Job payload is missing a non-empty 'title' field.")

    raw_location = _clean_str(payload.get("candidate_required_location"))
    locations = (
        [part.strip() for part in raw_location.split(",") if part.strip()]
        if raw_location
        else []
    )

    raw_job_type = _clean_str(payload.get("job_type"))
    schedule = [raw_job_type.replace("_", "-").lower()] if raw_job_type else []

    return {
        "title": title,
        "company_name": _clean_str(payload.get("company_name")),
        "company_external_id": None,
        "company_kind": None,
        "area_code": None,
        "area_label": _clean_str(payload.get("category")),
        "profession": None,
        "isco_code": None,
        "isco_label": None,
        "country_code": None,
        "locations": locations,
        "work_mode": "remote",
        "schedule": schedule,
        "skills": _clean_str_list(payload.get("tags")),
        "experience_level": None,
        "summary": _strip_html(payload.get("description")),
        "url": _clean_str(payload.get("url")),
        "is_active": True,
        "salary_min": None,
        "salary_max": None,
        "salary_currency": None,
        "salary_period": None,
        "salary_confirmed": None,
        "posted_at": _parse_date(payload.get("publication_date")),
        "closes_on": None,
        "portuguese_requirement": None,
    }

NORMALIZERS = {
    "radar_emprego": normalize_radar_emprego_job,
    "okemprego": normalize_okemprego_job,
    "remotive": normalize_remotive_job
}


def sync_silver_jobs(source: str) -> SilverSyncResult:
    """Incrementally transform and upsert latest Bronze jobs into silver.jobs."""
    normalizer = NORMALIZERS.get(source)
    if normalizer is None:
        raise ValueError(f"No Silver normalizer registered for source '{source}'.")

    fetch_pending_query = """
        WITH ranked AS (
            SELECT
                id AS bronze_id,
                source,
                external_id,
                payload,
                payload_hash,
                ingested_at,
                MIN(ingested_at) OVER (PARTITION BY source, external_id) AS first_seen_at,
                ROW_NUMBER() OVER (
                    PARTITION BY source, external_id
                    ORDER BY ingested_at DESC, id DESC
                ) AS rn
            FROM bronze.jobs_raw
            WHERE source = %s
        )
        SELECT
            r.bronze_id,
            r.external_id,
            r.payload,
            r.payload_hash,
            r.ingested_at,
            r.first_seen_at,
            (s.id IS NOT NULL) AS exists_in_silver
        FROM ranked r
        LEFT JOIN silver.jobs s
          ON s.source = r.source
         AND s.external_id = r.external_id
        WHERE r.rn = 1
          AND (s.id IS NULL OR s.payload_hash <> r.payload_hash)
        ORDER BY r.bronze_id ASC
    """

    upsert_query = """
        INSERT INTO silver.jobs (
            source,
            external_id,
            title,
            company_name,
            company_external_id,
            company_kind,
            area_code,
            area_label,
            profession,
            isco_code,
            isco_label,
            country_code,
            locations,
            work_mode,
            schedule,
            skills,
            experience_level,
            summary,
            url,
            is_active,
            salary_min,
            salary_max,
            salary_currency,
            salary_period,
            salary_confirmed,
            posted_at,
            closes_on,
            portuguese_requirement,
            first_seen_at,
            last_bronze_id,
            last_bronze_ingested_at,
            payload_hash
        )
        VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
            %s, %s
        )
        ON CONFLICT (source, external_id) DO UPDATE SET
            title = EXCLUDED.title,
            company_name = EXCLUDED.company_name,
            company_external_id = EXCLUDED.company_external_id,
            company_kind = EXCLUDED.company_kind,
            area_code = EXCLUDED.area_code,
            area_label = EXCLUDED.area_label,
            profession = EXCLUDED.profession,
            isco_code = EXCLUDED.isco_code,
            isco_label = EXCLUDED.isco_label,
            country_code = EXCLUDED.country_code,
            locations = EXCLUDED.locations,
            work_mode = EXCLUDED.work_mode,
            schedule = EXCLUDED.schedule,
            skills = EXCLUDED.skills,
            experience_level = EXCLUDED.experience_level,
            summary = EXCLUDED.summary,
            url = EXCLUDED.url,
            is_active = EXCLUDED.is_active,
            salary_min = EXCLUDED.salary_min,
            salary_max = EXCLUDED.salary_max,
            salary_currency = EXCLUDED.salary_currency,
            salary_period = EXCLUDED.salary_period,
            salary_confirmed = EXCLUDED.salary_confirmed,
            posted_at = EXCLUDED.posted_at,
            closes_on = EXCLUDED.closes_on,
            portuguese_requirement = EXCLUDED.portuguese_requirement,
            first_seen_at = LEAST(silver.jobs.first_seen_at, EXCLUDED.first_seen_at),
            last_bronze_id = EXCLUDED.last_bronze_id,
            last_bronze_ingested_at = EXCLUDED.last_bronze_ingested_at,
            payload_hash = EXCLUDED.payload_hash,
            transformed_at = NOW()
    """

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"silver:{source}",))
            cursor.execute(fetch_pending_query, (source,))
            pending_rows = cursor.fetchall()

            if not pending_rows:
                return SilverSyncResult(processed=0, inserted=0, updated=0)

            records = []
            inserted = 0
            updated = 0

            for (
                bronze_id,
                external_id,
                payload,
                payload_hash,
                ingested_at,
                first_seen_at,
                exists_in_silver,
            ) in pending_rows:
                clean = normalizer(payload)
                records.append(
                    (
                        source,
                        external_id,
                        clean["title"],
                        clean["company_name"],
                        clean["company_external_id"],
                        clean["company_kind"],
                        clean["area_code"],
                        clean["area_label"],
                        clean["profession"],
                        clean["isco_code"],
                        clean["isco_label"],
                        clean["country_code"],
                        clean["locations"],
                        clean["work_mode"],
                        clean["schedule"],
                        clean["skills"],
                        clean["experience_level"],
                        clean["summary"],
                        clean["url"],
                        clean["is_active"],
                        clean["salary_min"],
                        clean["salary_max"],
                        clean["salary_currency"],
                        clean["salary_period"],
                        clean["salary_confirmed"],
                        clean["posted_at"],
                        clean["closes_on"],
                        clean["portuguese_requirement"],
                        first_seen_at,
                        bronze_id,
                        ingested_at,
                        payload_hash,
                    )
                )
                if exists_in_silver:
                    updated += 1
                else:
                    inserted += 1

            cursor.executemany(upsert_query, records)

    return SilverSyncResult(
        processed=len(records),
        inserted=inserted,
        updated=updated,
    )