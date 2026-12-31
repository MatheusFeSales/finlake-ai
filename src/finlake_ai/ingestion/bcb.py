"""HTTP client for numeric time series from the Central Bank of Brazil."""

from datetime import date, datetime
from math import isfinite

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


BASE_URL = "https://api.bcb.gov.br/dados/serie"
DATE_FORMAT = "%d/%m/%Y"


def build_session() -> requests.Session:
    """Reuse connections and retry transient GET failures."""

    retry = Retry(
        total=3,
        backoff_factor=1,
        allowed_methods={"GET"},
        status_forcelist=(429, 500, 502, 503, 504),
        raise_on_status=False,
    )

    session = requests.Session()

    session.mount(
        "https://api.bcb.gov.br/",
        HTTPAdapter(max_retries=retry),
    )

    return session


def validate_records(
    records: list[dict],
    start: date,
    end: date,
) -> None:
    """Validate numeric observations without modifying raw values."""

    previous = None

    for index, row in enumerate(records):

        if not isinstance(row, dict) or not {"data", "valor"} <= row.keys():
            raise ValueError(f"Missing SGS fields at row {index}")

        if not isinstance(row["data"], str) or not isinstance(row["valor"], str):
            raise TypeError(f"Expected SGS strings at row {index}")

        day = datetime.strptime(row["data"], DATE_FORMAT).date()

        if not start <= day <= end:
            raise ValueError(f"Out-of-range date: {day}")

        if previous is not None and day <= previous:
            raise ValueError(f"Duplicate or out-of-order date: {day}")

        if not isfinite(float(row["valor"])):
            raise ValueError(f"Non-finite value on {day}")

        previous = day


def fetch_sgs_series(
    session: requests.Session,
    series_id: int,
    start: date,
    end: date,
) -> list[dict]:
    """Fetch one inclusive interval from the SGS API."""

    if series_id <= 0 or start > end:
        raise ValueError("Expected a positive series ID and start <= end")

    url = f"{BASE_URL}/bcdata.sgs.{series_id}/dados"

    params = {
        "formato": "json",
        "dataInicial": start.strftime(DATE_FORMAT),
        "dataFinal": end.strftime(DATE_FORMAT),
    }

    response = session.get(
        url,
        params=params,
        timeout=(5, 30),
    )

    response.raise_for_status()

    records = response.json()

    if not isinstance(records, list):
        raise TypeError(f"Expected a list for SGS {series_id}")

    validate_records(records, start, end)

    return records