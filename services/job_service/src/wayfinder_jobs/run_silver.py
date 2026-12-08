import argparse
import logging

from dotenv import load_dotenv

from wayfinder_jobs.silver import NORMALIZERS, sync_silver_jobs

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def main() -> None:
    configure_logging()
    load_dotenv()

    parser = argparse.ArgumentParser(description="Sync Bronze jobs into silver.jobs.")
    parser.add_argument(
        "--source",
        choices=list(NORMALIZERS),
        default=None,
        help="Optional single source to sync. Omit to sync all sources.",
    )
    args = parser.parse_args()

    sources = [args.source] if args.source else list(NORMALIZERS)
    for source in sources:
        logger.info("Starting Silver sync for %s.", source)
        result = sync_silver_jobs(source)
        logger.info(
            "Finished Silver sync for %s: processed=%s inserted=%s updated=%s",
            source,
            result.processed,
            result.inserted,
            result.updated,
        )


if __name__ == "__main__":
    main()