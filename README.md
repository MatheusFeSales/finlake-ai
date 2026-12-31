# FinLake AI

[![Python 3.13+](https://img.shields.io/badge/Python-3.13%2B-306998?logo=python&logoColor=white)](pyproject.toml)
[![Dependencies locked with uv](https://img.shields.io/badge/uv-locked-5B4BAB?logo=uv&logoColor=white)](uv.lock)
[![BCB series 432](https://img.shields.io/badge/BCB-SGS%20432-087568)](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom)

**A Python pipeline for Brazil’s Selic target rate.** FinLake AI retrieves daily observations from the Central Bank of Brazil (BCB) and checks that every requested calendar day appears exactly once.

The Selic target can stay unchanged for weeks. Two consecutive days at 11.75% are valid. Two records for the same date can hide a missing day, even when the row count looks right.

| Historical run | Yearly batches | Validated observations |
| :--- | ---: | ---: |
| Jan 1, 2000 – Dec 31, 2026 | 27 | **9,862** |

[Quick start](#quick-start) · [Pipeline design](#pipeline-design) · [Inspect the data](#inspect-the-data) · [Verification](#verification) · [Roadmap](#roadmap)

## Quick start

Use Git, Python 3.13 and [uv](https://docs.astral.sh/uv/getting-started/installation/). The pipeline reads from the public BCB API and requires internet access.

```bash
git clone https://github.com/MatheusFeSales/finlake-ai.git
cd finlake-ai
uv sync --locked
uv run python -m finlake_ai.ingestion.selic --start 2023-12-30 --end 2024-01-02
```

This four-day query crosses New Year’s Day. The pipeline splits it into two batches and keeps both endpoints. The log excerpt below omits timestamps, log levels and the module name.

```text
Starting SELIC ingestion pipeline.
Extracting records from 2023-12-30 to 2023-12-31
Records extracted and validated: 2
Extracting records from 2024-01-01 to 2024-01-02
Records extracted and validated: 2
Pipeline completed successfully. Total records: 4
```

The CLI reports progress and counts. Records stay in memory for the duration of each batch. File storage is the next milestone.

| Option | Default | Behavior |
| --- | --- | --- |
| `--start` | `2000-01-01` | First day to include. Earlier years are rejected. |
| `--end` | Today on the local machine | Last day to include. Must be on or after the start date. |
| `--help` | — | Prints usage without calling the API. |

Use `YYYY-MM-DD` for both dates. For a repeatable run, pass an explicit end date. If the latest observation is still pending, the coverage check will flag the incomplete batch.

## Pipeline design

```mermaid
flowchart LR
    B["Yearly batch"] --> F["Fetch SGS 432"]
    F --> V{"Valid rows and full coverage?"}
    V -->|Yes| C["Count rows"]
    V -->|No| X["Stop with error"]
    C -->|More years| B
    C -->|Last batch| T["Log total"]
```

[**BCB client**](src/finlake_ai/ingestion/bcb.py) handles HTTP and validates numeric time series. It reuses a Requests session, sets separate connect and read timeouts (5 and 30 seconds), and allows up to three retries with backoff for transient GET failures, including HTTP 429, 500, 502, 503 and 504.

[**Selic pipeline**](src/finlake_ai/ingestion/selic.py) selects series 432, clips each yearly batch to the requested interval and enforces daily coverage. Yearly requests preserve daily observations, including weekends, holidays and leap days.

### What makes a batch complete?

| Check | Example rejected |
| --- | --- |
| Each row contains `data` and `valor` as strings | A missing `valor` field |
| Dates parse correctly and fall within the batch | February 30 or a date outside the range |
| Dates increase strictly | A duplicated or out-of-order date |
| Values parse as finite numbers | `"NaN"`, `"inf"` or nonnumeric text |
| Row count equals `(end - start).days + 1` | February 2024 with only 28 rows |

Together, the date and count checks establish that each day is present exactly once. They cannot independently verify the rate published by the source.

## Inspect the data

To work with individual observations, start `uv run python` from the repository root and call the batch function directly.

```python
from datetime import date

from finlake_ai.ingestion.bcb import build_session
from finlake_ai.ingestion.selic import fetch_selic_batch

with build_session() as session:
    rows = fetch_selic_batch(session, date(2024, 1, 1), date(2024, 1, 31))

print(rows[0])  # {'data': '01/01/2024', 'valor': '11.75'}
print(len(rows))  # 31
```

The [source response](https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados?formato=json&dataInicial=01/01/2024&dataFinal=31/01/2024) uses Brazilian dates (`DD/MM/YYYY`). The pipeline preserves both strings. Here, `"11.75"` means the annual Selic target was **11.75%** on that date.

## Verification

These manual checks use [commit `43bf762`](https://github.com/MatheusFeSales/finlake-ai/commit/43bf762).

| Case | Start | End | Observed result |
| --- | --- | --- | --- |
| Single month | 2024-01-01 | 2024-01-31 | 31 records |
| Leap year | 2024-01-01 | 2024-12-31 | 366 records |
| Year boundary | 2023-12-30 | 2024-01-02 | 2 + 2 records |
| Reversed range | 2025-01-01 | 2024-01-01 | `ValueError` before any request |
| Historical run | 2000-01-01 | 2026-12-31 | 9,862 records |

Reproduce the historical run with the same dates.

```bash
uv run python -m finlake_ai.ingestion.selic --start 2000-01-01 --end 2026-12-31
```

An independent calendar check gives the same total. The interval spans 27 full years and includes seven leap days, so `27 × 365 + 7 = 9,862`.

## Roadmap

- [x] Extract Selic history in yearly batches and validate daily coverage.
- [ ] Persist raw batches in a Bronze layer. Rerunning January should preserve the rest of the year.
- [ ] Automate regression tests for missing dates, duplicate rows, leap years and retries.
- [ ] Build a typed time series for financial analysis and future model experiments.

---

Built by [Matheus Sales](https://github.com/MatheusFeSales) · [BCB open data · SGS 432](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom)
