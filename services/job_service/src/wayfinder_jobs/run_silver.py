import logging

from dotenv import load_dotenv

from wayfinder_jobs.silver import sync_silver_jobs

SOURCE_NAME = "radar_emprego"

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def main() -> None:
    configure_logging()
    load_dotenv()

    logger.info("Starting Silver sync for %s.", SOURCE_NAME)
    result = sync_silver_jobs(SOURCE_NAME)
    logger.info(
        "Finished Silver sync for %s: processed=%s inserted=%s updated=%s",
        SOURCE_NAME,
        result.processed,
        result.inserted,
        result.updated,
    )


if __name__ == "__main__":
    main()