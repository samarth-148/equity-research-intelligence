# Institutional Equity AI & Analytics Platform

Trimester 1 (foundation & core feature engineering): a PostgreSQL-backed pipeline that ingests Indian equity
(NSE, `.NS`) prices and annual fundamentals from yfinance and computes ratios, valuation multiples and technical
indicators. Later trimesters build scoring (`src/intelligence`), an API (`src/api`) and a dashboard (`app/`) on top.

## Layout
```
config/        settings.py (env vars), database.py (engine, schema init)
src/ingestion/ tickers, companies, fundamentals, prices, shares
src/features/  financial_metrics, valuation_metrics, technicals
src/features/scoring.py, score_inputs.py   pillar scores (0-100 vs sector peers) and risk flags
src/intelligence/  plain-English insight engine
src/api/       FastAPI service (main, schemas, shared queries)
app/           Streamlit dashboard
scripts/       run_pipeline.py (cron entry point)
sql/schema.sql idempotent schema
tests/         pytest (unit tests + live-DB integrity checks)
src/ml/        anomaly detection (z-score, Isolation Forest, LOF) + evaluation
docs/          data dictionary, plain-English guide, data-quality & anomaly reports, deployment guide
```

## Setup
```bash
python -m venv venv && venv\Scripts\activate
pip install -r requirements.txt
```
Create `.env` (required, never commit):
```
DB_USER=equity_admin
DB_PASSWORD=<choose one>
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=equity_research
```
Start Postgres: `docker compose -f docker/docker-compose.yml --env-file .env up -d`

## Run
```bash
python scripts/run_pipeline.py init-db   # apply schema
python scripts/run_pipeline.py full      # first load / quarterly refresh
python scripts/run_pipeline.py daily     # scheduled every trading day
python -m pytest tests                   # DB tests auto-skip if Postgres is down
```
Each step is isolated; the process exits non-zero if any step fails.

## Use
```bash
python scripts/show_insight.py TCS.NS      # plain-English report for one company
uvicorn src.api.main:app --reload          # REST API, interactive docs at /docs
streamlit run app/dashboard.py             # the full app (see below)
```
Dashboard pages: **Home** (start here), **Find stocks for me** (guided filters: size, P/E, ROE, debt... plus
one-click presets and help when nothing matches), **Explore industries**, **Company report** (price, statements in
Rs crore, ratios, peers, plain-English health check), **Compare two companies**, **Learn the basics**.
API extras: `POST /find`, `GET /compare?a=&b=`, `/explore`, `/presets`, `/glossary`,
`/companies/{ticker}/snapshot|statements`.
Data science reports (written to `docs/`):
```bash
python scripts/data_quality_report.py   # completeness, duplicates, range and accounting-identity checks
python scripts/run_evaluation.py        # anomaly detection: z-score vs Isolation Forest vs LOF, benchmarked
```
Daily scheduling on Windows: see the `schtasks` line in `scripts/run_daily.bat`.
New to finance? Read `docs/plain_english_guide.md`.

## Conventions
- Prices are stored **unadjusted**, so `close * shares_outstanding` is a true market cap.
- Missing data is `NULL`, never `0` or `NaN`.
- Fiscal year = calendar year of the period end date (Indian FY ending Mar-2025 is `2025`).
- Metric definitions: see `docs/data_dictionary.md`.
