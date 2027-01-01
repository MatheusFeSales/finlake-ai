import json
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

def batch_path(
        root: Path,
        series_id: int,
        start:date,
        end:date,
) -> Path:
    """Build the storage path for a yerly data batch."""

    if series_id <= 0:
        raise ValueError("SERIES ID must be positive")

    if start > end:
        raise ValueError("Start date cannot be after end date.")

    if start.year != end.year:
        raise ValueError("Batch must be to a single year")

    return (
        root
        / "bcb"
        / "sgs"
        / f"series_id={series_id}"
        / f"year={start.year}"
        / f"{start}_{end}.json"
    )

def write_sgs_batch(
        records: list[dict],
        series_id: int,
        start: date,
        end: date,
        *,
        root: Path = Path("data/bronze")

) -> Path:
    """Store a validated SGS batch in the bronze layer."""

    if not records:
        raise ValueError("Records cannot be empty")

    target = batch_path(
        root,
        series_id,
        start,
        end,
    )

    target.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    batch = {
        "batch_id": f"bcb-sgs-{series_id}_{start}_{end}",
        "series_id": series_id,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "records": records,
    }

    payload = {
        **batch,
        "stored_at_utc": datetime.now(UTC).isoformat(),
    }

    with TemporaryDirectory(dir=target.parent) as staging:

        temporary = Path(staging) / "batch.tmp"

        with temporary.open("w", encoding="utf-8") as file:
            json.dump(
                payload,
                file,
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            )
            file.write("\n")

        try:
            target.hardlink_to(temporary)

        except FileExistsError:

            existing = json.loads(
                target.read_text(encoding="utf-8")
            )

            existing.pop("stored_at_utc")

            if existing != batch:
                raise ValueError(
                    f"Conflicting batch preserved at {target}"
                ) from None

    return target