"""Extract and validate historical SELIC target rates."""

import argparse
import logging
from datetime import date

import requests

from finlake_ai.ingestion.bcb import build_session, fetch_sgs_series
from finlake_ai.storage.bronze import write_sgs_batch


SELIC_TARGET_SERIES_ID = 432
START_YEAR = 2000

logger = logging.getLogger(__name__)


def fetch_selic_batch(
    session: requests.Session,
    start: date,
    end: date,
) -> list[dict]:
    """Fetch SELIC records and validate calendar coverage."""

    records = fetch_sgs_series(
        session,
        SELIC_TARGET_SERIES_ID,
        start,
        end,
    )

    expected = (end - start).days + 1

    if len(records) != expected:
        raise ValueError(
            f"Incomplete SELIC batch from {start} to {end}. "
            f"Expected {expected} records, received {len(records)}."
        )

    return records


def run(start: date, end: date) -> int:
    """Extract, validate and persist SELIC records in yearly batches."""

    if start.year < START_YEAR:
        raise ValueError(
            f"Start year must be at least {START_YEAR}."
        )

    if start > end:
        raise ValueError(
            "Start date cannot be after end date."
        )

    count_records = 0

    with build_session() as session:

        for year in range(start.year, end.year + 1):

            batch_start = max(start, date(year, 1, 1))
            batch_end = min(end, date(year, 12, 31))

            logger.info(
                "Extracting records from %s to %s",
                batch_start,
                batch_end,
            )

            records = fetch_selic_batch(
                session,
                batch_start,
                batch_end,
            )

            path = write_sgs_batch(
                records=records,
                series_id=SELIC_TARGET_SERIES_ID,
                start=batch_start,
                end=batch_end,
            )

            logger.info(
                "Bronze batch available at %s",
                path,
            )

            count_records += len(records)

            logger.info(
                "Records processed: %d",
                len(records),
            )

    return count_records


def main() -> None:
    """Parse command-line arguments and execute the pipeline."""

    parser = argparse.ArgumentParser(
        description="Extract historical SELIC target rates from BCB."
    )

    parser.add_argument(
        "--start",
        type=date.fromisoformat,
        default=date(START_YEAR, 1, 1),
        help="Start date in YYYY-MM-DD format.",
    )

    parser.add_argument(
        "--end",
        type=date.fromisoformat,
        default=date.today(),
        help="End date in YYYY-MM-DD format.",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    logger.info("Starting SELIC ingestion pipeline.")

    total_records = run(args.start, args.end)

    logger.info(
        "Pipeline completed successfully. Total records: %d",
        total_records,
    )


if __name__ == "__main__":
    main()