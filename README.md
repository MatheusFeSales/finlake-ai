# FinLake AI

**Brazilian market data for analytics and AI**

[![Python 3.13+](https://img.shields.io/badge/Python-3.13%2B-306998?logo=python&logoColor=white)](pyproject.toml)
[![Dependencies locked with uv](https://img.shields.io/badge/uv-locked-5B4BAB?logo=uv&logoColor=white)](uv.lock)
[![BCB series 432](https://img.shields.io/badge/BCB-SGS%20432-087568)](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom)

FinLake AI is a financial data platform under development for analysts and engineers researching Brazilian markets. Its goal is to connect economic indicators, investment fund disclosures and market prices in a single historical record. SQL queries, dashboards, APIs and an AI research assistant will share the same metric definitions and source history.

[Architecture](#architecture) · [Data sources](#data-sources) · [Research assistant](#research-assistant) · [Quick start](#quick-start) · [Roadmap](#roadmap)

> **Available today** · The Python CLI extracts the Central Bank of Brazil’s daily Selic target, validates each batch in memory and logs the counts. A historical run covered **9,862 calendar days** in **27 yearly batches** from 2000 through 2026. Persistent storage is next.

## From policy rates to fund flows

> In months when the Selic target fell, which Brazilian fixed-income funds attracted the most net inflows?

The Central Bank publishes a rate that can stay unchanged for weeks. Brazil’s securities regulator (CVM) collects fund disclosures with subscriptions and redemptions that accumulate over time. The proposed monthly report combines these sources in four steps.

1. Compare each month’s closing Selic target with the previous month’s close.
2. Calculate net inflows per fund as total subscriptions minus total redemptions for the month.
3. For each month with a lower closing target, rank fixed-income funds by net inflows using only complete reports.
4. Return the ranking with the source records, reporting period and coverage gaps.

A dashboard and a natural-language answer should read from the same monthly ranking. An analyst can then reproduce the result in SQL.

## Architecture

The **Medallion architecture** separates what the source published, how each observation is represented and how metrics are calculated. Solid arrows show the working path. Dotted arrows show planned flows.

```mermaid
flowchart TD
    BCB["BCB · Selic target"] --> ING["Python ingestion checks"]
    SRC["Additional financial sources"] -.-> ING
    ING --> CLI["CLI · validation report"]
    ING -.-> B["Bronze · raw batches"]
    B -.-> S["Silver · typed observations"]
    S -.-> G["Gold · analytical tables"]
    G -.-> SQL["SQL and dashboards"]
    G -.-> API["FastAPI"]
    API -.-> AI["Research assistant"]
    DOC["Official publications"] -.-> AI

    classDef live fill:#09594F,stroke:#087568,color:#FFFFFF
    classDef planned fill:#EFF5FC,stroke:#7794B5,color:#18344F
    classDef bronze fill:#FAEBDD,stroke:#B5743B,color:#652D10
    classDef silver fill:#EDF1F5,stroke:#8699AE,color:#213449
    classDef gold fill:#FFF4CF,stroke:#C39723,color:#573B00
    class BCB,ING,CLI live
    class SRC,SQL,API,DOC,AI planned
    class B bronze
    class S silver
    class G gold
```

| Planned layer | What it stores | Design requirement |
| --- | --- | --- |
| **Bronze** | Original payloads (JSON for SGS), request window, retrieval time and batch ID | A partial backfill preserves earlier history. Identical retries do not create duplicate batches. |
| **Silver** | Typed Parquet records with source identifiers, dates, units and revision metadata | Each observation can be traced to its source. Validation follows the calendar and frequency of each dataset. |
| **Gold** | Monthly indicators and fund flows, with one row per indicator or fund per month | SQL, APIs and dashboards share the same aggregation rules and metric definitions. |

### Point-in-time analysis

A monthly inflation figure has a reference month, a publication date and a time when the platform collected it. The planned model keeps these separate. A point-in-time query should use the latest revision published by its cutoff date. If the publication date or revision history is unknown, the result should disclose that limitation.

## Data sources

| Provider | Coverage | Intended use | Status |
| --- | --- | --- | --- |
| Central Bank of Brazil (BCB) | [Selic target · SGS 432](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom) | Daily policy rate and changes in basis points | **Implemented** |
| BCB | CDI, exchange rates and credit | Benchmark and credit analysis | Planned |
| IBGE | IPCA, GDP and unemployment | Inflation, activity and labor market indicators | Planned |
| CVM | Investment fund disclosures | Net flows, assets and fund comparisons | Planned |
| National Treasury | Government bond prices and yields | Yield history by instrument and maturity | Planned |
| B3 | Eligible market datasets | Historical market comparisons | Subject to data access and licensing |

## Research assistant

The assistant is planned as a read-only interface to the platform. It will use two kinds of evidence.

- **Numbers** come from read-only queries against Gold tables. SQL or Python calculates changes, rankings and aggregates. The answer includes the series, units, date range and data cutoff.
- **Explanations** use retrieval-augmented generation (RAG) over official documents such as the minutes of Brazil’s Monetary Policy Committee (Copom). Each claim links to a dated passage. Missing evidence is flagged.

For a question about a rate change, the query establishes **how much the target moved**. The meeting minutes provide **the committee’s stated rationale**. Neither source establishes that the rate decision caused any particular fund’s inflows.

## Quick start

Run the Selic pipeline with Git, Python 3.13, [uv](https://docs.astral.sh/uv/getting-started/installation/) and access to the public BCB API.

```bash
git clone https://github.com/MatheusFeSales/finlake-ai.git
cd finlake-ai
uv sync --locked
uv run python -m finlake_ai.ingestion.selic --start 2024-01-01 --end 2024-12-31
```

The 2024 run includes February 29. The log below omits timestamps and prefixes.

```text
Starting SELIC ingestion pipeline.
Extracting records from 2024-01-01 to 2024-12-31
Records extracted and validated: 366
Pipeline completed successfully. Total records: 366
```

Both endpoints are inclusive. The CLI defaults to `2000-01-01` through today in the local time zone. Specify a completed period for repeatable results. A pending observation for today can cause the coverage check to fail.

### Calculate a rate change in Python

**How much did the Selic target change in 2024?** Run `uv run python` from the repository root and enter the following code.

```python
from datetime import date
from decimal import Decimal

from finlake_ai.ingestion.bcb import build_session
from finlake_ai.ingestion.selic import fetch_selic_batch

with build_session() as session:
    rows = fetch_selic_batch(session, date(2024, 1, 1), date(2024, 12, 31))

start = Decimal(rows[0]["valor"])
end = Decimal(rows[-1]["valor"])
change_bps = (end - start) * 100
print(f"{len(rows)} days | {start}% to {end}% | {change_bps:+.0f} bps")
```

```text
366 days | 11.75% to 12.25% | +50 bps
```

The [BCB response](https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados?formato=json&dataInicial=01/01/2024&dataFinal=31/12/2024) expresses the annual target as a percentage. The first and last observations differ by 0.50 percentage points, equivalent to 50 basis points.

<details>
<summary><strong>Implementation and data quality checks</strong></summary>

The [BCB client](src/finlake_ai/ingestion/bcb.py) reuses a Requests session, sets connect and read timeouts of 5 and 30 seconds, and allows up to three retries with backoff for eligible GET failures. It validates the response while preserving the original `data` and `valor` strings.

The [Selic pipeline](src/finlake_ai/ingestion/selic.py) splits the requested range at year boundaries. A batch passes only if dates are strictly increasing, within bounds and cover all `(end - start).days + 1` calendar days. Values must parse as finite numbers. A repeated rate is valid. A repeated date is an error.

**Manual checks** at [commit `43bf762`](https://github.com/MatheusFeSales/finlake-ai/commit/43bf762)

| Case | Inclusive interval | Observed result |
| --- | --- | --- |
| Single month | 2024-01-01 to 2024-01-31 | 31 records |
| Leap year | 2024-01-01 to 2024-12-31 | 366 records |
| Year boundary | 2023-12-30 to 2024-01-02 | Two batches of two records |
| Reversed dates | 2025-01-01 to 2024-01-01 | `ValueError` before the HTTP request |
| Historical run | 2000-01-01 to 2026-12-31 | 9,862 records across 27 batches |

```bash
uv run python -m finlake_ai.ingestion.selic --help
uv run python -m finlake_ai.ingestion.selic --start 2000-01-01 --end 2026-12-31
```

</details>

## Roadmap

| Milestone | Deliverable | Acceptance check |
| --- | --- | --- |
| **01 · Implemented** | Selic extraction and validation | A four-day query spanning two years yields two valid batches and a total count of four. |
| **02 · Next** | Bronze storage and automated regression tests | Replaying January preserves February through December and introduces no duplicates. |
| **03 · Planned** | Silver datasets and additional connectors | Each typed row resolves to a raw batch. Different publication calendars pass separate checks. |
| **04 · Planned** | Gold models, orchestration and serving | A scheduled rebuild from the same inputs produces identical monthly metrics in SQL, the API and a dashboard. |
| **05 · Planned** | Research assistant and evaluation | Numeric answers match reference queries. Document claims cite the relevant publication. |

### Technology choices

The current runtime uses **Python, Requests and urllib3**. [uv.lock](uv.lock) pins the dependency versions. The tools below are candidates for later milestones.

| Area | Proposed tools and responsibilities |
| --- | --- |
| Development and scheduling | Docker for reproducible services, Apache Airflow for scheduled runs and backfills |
| Storage and transformation | Parquet for typed datasets, PostgreSQL for serving, dbt for SQL models and tests |
| Cloud and distributed processing | Amazon S3 for object storage, PySpark on Databricks if workloads outgrow local processing |
| Applications and AI | FastAPI for data access, Ollama for local inference, LangGraph for coordinating research tools |

---

Maintained by [Matheus Sales](https://github.com/MatheusFeSales)
