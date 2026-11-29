# HDB Resale Mini Pipeline

Daily-refreshable pipeline: HDB resale transactions (2017 onwards) to a median price-per-sqm dashboard.

## Problem
- Raw HDB data is a flat CSV. Prices are text, the lease is a string.
- Goal: a tested, rebuildable path from CSV to a trustworthy chart.

## Architecture
```mermaid
flowchart LR
    A[data.gov.sg API] --> B[ingest.py]
    B --> C[(DuckDB raw.hdb_resale)]
    C --> D[dbt staging view]
    D --> E[dbt mart table]
    E --> F[Streamlit]
```

## Run it
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
make run
streamlit run dashboard/app.py
```

## Design decisions
- Raw layer is all text plus `_source_file`, `_loaded_at`, `_batch_id`: nothing is lost on load.
- Load is delete-then-insert per source file in one transaction, so re-runs never duplicate.
- Retries only on 429, 5xx and timeouts; other errors fail fast.
- Median, not mean, because prices are skewed.
- Dashboard reads only the mart, read-only.

## Limitations
- Only the 2017+ file is loaded; older files have different columns.
- DuckDB allows one writer: stop Streamlit before running dbt.
- No scheduler, no data-quality gate, no CI yet.

## What I would do next
- Load the other four files.
- Add a row-count gate that fails the run on a big drop.
- Add Airflow, then GitHub Actions (ruff, sqlfluff, pytest).
- Deploy on a small cloud VM.

![Dashboard](docs/dashboard.png)