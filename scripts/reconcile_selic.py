import json

from datetime import date
from decimal import Decimal
from pathlib import Path

from finlake_ai.ingestion.bcb import validate_records
from finlake_ai.storage.bronze import batch_path

def read_batch(start:date, end: date) -> dict[str, Decimal]:
    """Read and validate a stored SELIC batch."""

    path = batch_path(
        Path("data/bronze"),
        series_id=432,
        start=start,
        end=end,
    )

    batch = json.loads(path.read_text(encoding="utf-8")
    )

    rows = batch["records"]

    validate_records(rows, start, end)

    expected = (end - start).days + 1

    if len(rows) != expected:
        raise ValueError(f"Incomplete batch in {path}")

    return {
        row["data"]: Decimal(row["valor"])
        for row in rows
    }

if __name__ == "__main__":

    history = {}

    for year in range(2000, 2027):

        start = date(year, 1, 1)
        end = date(year, 12, 31)

        batch = read_batch(start, end)

        history.update(batch)

    january = read_batch(
        date(2024, 1, 1),
        date(2024, 1, 31),
    )

    conflicts = []

    for day in january:

        if january[day] != history[day]:
            conflicts.append(day)

    print("Raw records:", len(history) + len(january))
    print("Unique dates:", len(history))
    print("Overlapping records:", len(january))
    print("Conflicting dates:", conflicts)

    if conflicts:
        raise SystemExit("Reconciliation failed")

    print("Reconciliation completed successfully.")
