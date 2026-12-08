import argparse
import logging
import os

from dotenv import load_dotenv

from wayfinder_jobs.connectors.okemprego import OkEmpregoConnector
from wayfinder_jobs.connectors.radar_emprego import RadarEmpregoConnector
from wayfinder_jobs.connectors.remotive import RemotiveConnector
from wayfinder_jobs.ingestion import insert_raw_jobs
from wayfinder_jobs.monitoring import (
    calculate_allowed_pages,
    finish_ingestion_run,
    get_requests_used_today,
    sanitize_error_message,
    start_ingestion_run,
)

SOURCE_CONFIGS = {
    "radar_emprego": {
        "max_pages": 10,
        "page_limit": 20,
        "daily_limit": 100,
    },
    "okemprego": {
        "max_pages": 4,
        "page_limit": 50,
        "daily_limit": None,
    },
     "remotive": {
        "max_pages": 1,
        "page_limit": 200,
        "daily_limit": 4,
    },
}

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def _build_connector(source: str) -> tuple[object, tuple[str, ...]]:
    db_password = os.environ.get("POSTGRES_PASSWORD", "")
    if source == "radar_emprego":
        api_key = os.environ["JOB_API_KEY"]
        return RadarEmpregoConnector(api_key), (api_key, db_password)
    if source == "okemprego":
        return OkEmpregoConnector(country="PT"), (db_password,)
    if source == "remotive":
        return RemotiveConnector(), (db_password,)
    raise ValueError(f"Unsupported source: {source}")


def run_source(source: str) -> None:
    config = SOURCE_CONFIGS[source]
    requested_pages = config["max_pages"]
    page_limit = config["page_limit"]
    daily_limit = config["daily_limit"]

    if daily_limit is not None:
        used_today = get_requests_used_today(source)
        allowed_pages = calculate_allowed_pages(
            requested_pages=requested_pages,
            used_today=used_today,
            daily_limit=daily_limit,
        )
        if allowed_pages == 0:
            logger.warning(
                "Daily quota reached for %s (%s/%s used today UTC); skipping run.",
                source,
                used_today,
                daily_limit,
            )
            return
        if allowed_pages < requested_pages:
            logger.warning(
                "Reducing max_pages from %s to %s for %s (%s/%s used today UTC).",
                requested_pages,
                allowed_pages,
                source,
                used_today,
                daily_limit,
            )
    else:
        allowed_pages = requested_pages

    connector, secrets = _build_connector(source)
    run_id = start_ingestion_run(source)
    logger.info(
        "Started ingestion run %s for %s (max_pages=%s).",
        run_id,
        source,
        allowed_pages,
    )

    try:
        jobs = connector.fetch_batch(max_pages=allowed_pages, limit=page_limit)
        result = insert_raw_jobs(
            source=source,
            jobs=jobs,
            run_id=run_id,
        )
    except Exception as exc:
        error_message = sanitize_error_message(exc, secrets=secrets)
        finish_ingestion_run(
            run_id,
            status="failed",
            requests_made=connector.requests_made,
            error_message=error_message,
        )
        logger.exception(
            "Ingestion run %s for %s failed after %s request(s).",
            run_id,
            source,
            connector.requests_made,
        )
        return

    finish_ingestion_run(
        run_id,
        status="succeeded",
        requests_made=connector.requests_made,
        records_retrieved=result.retrieved,
        records_inserted=result.inserted,
        records_skipped=result.skipped,
    )
    logger.info(
        "Finished run %s for %s: requests=%s retrieved=%s inserted=%s skipped=%s",
        run_id,
        source,
        connector.requests_made,
        result.retrieved,
        result.inserted,
        result.skipped,
    )


def main() -> None:
    configure_logging()
    load_dotenv()

    parser = argparse.ArgumentParser(description="Run Wayfinder Bronze job ingestion.")
    parser.add_argument(
        "--source",
        choices=list(SOURCE_CONFIGS),
        default=None,
        help="Optional single source to ingest. Omit to run all sources.",
    )
    args = parser.parse_args()

    sources = [args.source] if args.source else list(SOURCE_CONFIGS)
    for source in sources:
        run_source(source)


if __name__ == "__main__":
    main()
