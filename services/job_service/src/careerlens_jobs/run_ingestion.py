import logging
import os

from dotenv import load_dotenv

from careerlens_jobs.connectors.radar_emprego import RadarEmpregoConnector
from careerlens_jobs.ingestion import insert_raw_jobs
from careerlens_jobs.monitoring import (
    calculate_allowed_pages,
    finish_ingestion_run,
    get_requests_used_today,
    sanitize_error_message,
    start_ingestion_run,
)


SOURCE_NAME = "radar_emprego"
DAILY_REQUEST_LIMIT = 100
DEFAULT_MAX_PAGES = 3
PAGE_LIMIT = 20

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def main() -> None:
    configure_logging()
    load_dotenv()

    api_key = os.environ["JOB_API_KEY"]
    used_today = get_requests_used_today(SOURCE_NAME)
    allowed_pages = calculate_allowed_pages(
        requested_pages=DEFAULT_MAX_PAGES,
        used_today=used_today,
        daily_limit=DAILY_REQUEST_LIMIT,
    )

    if allowed_pages == 0:
        logger.warning(
            "Daily quota reached for %s (%s/%s used today UTC); skipping run.",
            SOURCE_NAME,
            used_today,
            DAILY_REQUEST_LIMIT,
        )
        return

    if allowed_pages < DEFAULT_MAX_PAGES:
        logger.warning(
            "Reducing max_pages from %s to %s for %s (%s/%s used today UTC).",
            DEFAULT_MAX_PAGES,
            allowed_pages,
            SOURCE_NAME,
            used_today,
            DAILY_REQUEST_LIMIT,
        )

    run_id = start_ingestion_run(SOURCE_NAME)
    connector = RadarEmpregoConnector(api_key)
    logger.info(
        "Started ingestion run %s for %s (max_pages=%s, used_today=%s/%s).",
        run_id,
        SOURCE_NAME,
        allowed_pages,
        used_today,
        DAILY_REQUEST_LIMIT,
    )

    try:
        jobs = connector.fetch_batch(max_pages=allowed_pages, limit=PAGE_LIMIT)
        result = insert_raw_jobs(
            source=SOURCE_NAME,
            jobs=jobs,
            run_id=run_id,
        )
    except Exception as exc:
        error_message = sanitize_error_message(
            exc,
            secrets=(api_key, os.environ.get("POSTGRES_PASSWORD", "")),
        )
        finish_ingestion_run(
            run_id,
            status="failed",
            requests_made=connector.requests_made,
            error_message=error_message,
        )
        logger.exception(
            "Ingestion run %s for %s failed after %s request(s).",
            run_id,
            SOURCE_NAME,
            connector.requests_made,
        )
        raise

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
        SOURCE_NAME,
        connector.requests_made,
        result.retrieved,
        result.inserted,
        result.skipped,
    )


if __name__ == "__main__":
    main()