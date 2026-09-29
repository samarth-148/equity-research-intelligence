# Equity Research Intelligence

A data science project that turns raw financial data of Indian listed companies into plain-English research that anyone can read, even without a finance background.

## Problem

Financial statements and stock screeners are hard to read. A beginner sees numbers like P/E, ROCE or debt-to-equity and has no idea whether they are good or bad, and the answer changes from one industry to another. Analysts spend a lot of time collecting data, calculating ratios and checking whether a number is misleading (for example a one-off profit that will not repeat).

## Idea

Automate that work and explain the result. The project collects market and financial data, calculates the standard ratios, scores every company against its own sector peers, flags unusual or risky patterns, and describes everything in simple sentences, so a user can understand a company in a few minutes.

## Features

- **Company report** with price, 52-week range, key ratios, yearly income statement, balance sheet and cash flow (in Rs crore), price chart and peers
- **Traffic-light health check** that explains each ratio in one plain sentence
- **Pillar scores (0-100)** for profitability, growth, financial health, valuation and momentum, ranked against companies in the same sector
- **Risk flags** such as negative equity, one-off profit jumps and heavy debt
- **Stock finder** with filters (large / mid / small, P/E range, ROE, debt and more), ready-made ideas and hints when nothing matches
- **Industry explorer** to browse a sector or industry and see who leads it
- **Compare two companies** side by side with a written verdict
- **Anomaly detection** (robust z-score, Isolation Forest, Local Outlier Factor) that points out unusual company-years, with a benchmark comparing the three methods
- **Data quality report** that checks completeness, duplicates and accounting consistency
- Light and dark theme, and a REST API for the same data

## Tech stack

| Area | Tools |
|---|---|
| Language | Python 3.12 |
| Data | pandas, NumPy, yfinance |
| Database | PostgreSQL, SQLAlchemy |
| Machine learning | scikit-learn |
| API | FastAPI, Pydantic |
| Dashboard | Streamlit, Plotly |
| Testing | pytest |
| Automation | GitHub Actions, Docker |

## How it works

```
yfinance  ->  ingestion  ->  PostgreSQL  ->  feature engineering  ->  scores, flags, anomalies
                                                                            |
                                                              API (FastAPI) and dashboard (Streamlit)
```

1. **Ingestion** downloads prices, annual statements and company details. It checks the reporting currency and converts it to INR where needed, and every load is safe to repeat.
2. **Features** calculate ratios, technical indicators, valuation at today's price and a per-company snapshot table.
3. **Scoring** ranks each metric as a percentile within the sector and combines them into five pillar scores.
4. **Intelligence** turns numbers into sentences, risk flags, comparisons and finder results.
5. **ML** looks for unusual company-years compared with sector peers.

## Project structure

```
app/            Streamlit dashboard (pages in app/views)
config/         settings and database connection
docs/           data dictionary, guides, data quality and anomaly reports
scripts/        pipeline runner and report scripts
sql/            database schema
src/api/        FastAPI service
src/features/   ratios, technicals, valuation, scoring, snapshot
src/ingestion/  data loading and quality checks
src/intelligence/  insights, glossary, finder, comparison
src/ml/         anomaly detection
tests/          automated tests
```

## Getting started

You need Python 3.12 and PostgreSQL (Docker is the easiest way to get it).

```bash
# 1. install
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt

# 2. configure: copy .env.example to .env and set DB_PASSWORD
# 3. start the database
docker compose -f docker/docker-compose.yml --env-file .env up -d

# 4. create the tables and load data (the first load takes 15-25 minutes)
python scripts/run_pipeline.py init-db
python scripts/run_pipeline.py full

# 5. run the app
streamlit run app/dashboard.py
```

Other useful commands:

```bash
python scripts/run_pipeline.py daily      # refresh prices, indicators and scores
uvicorn src.api.main:app --reload         # REST API, docs at /docs
python scripts/show_insight.py TCS.NS     # report for one company in the terminal
python scripts/data_quality_report.py     # writes docs/data_quality_report.md
python scripts/run_evaluation.py          # writes docs/anomaly_evaluation.md
python -m pytest tests                    # tests (database tests skip if there is no database)
```

## Deployment

The app is designed to run on free services: Neon for PostgreSQL, GitHub Actions for the daily refresh and Streamlit Community Cloud for the dashboard. Step-by-step instructions are in [docs/deployment.md](docs/deployment.md).

## Data and limitations

- Data comes from Yahoo Finance, an unofficial source, so there can be gaps and delays.
- Only about four years of annual statements are available per company. Quarterly results, news and dividends are not included yet.
- Scores are relative to sector peers. A score of 80 means better than about 80% of similar companies, not "safe".
- Company size (large / mid / small) uses approximate market-cap cut-offs, and the covered companies are mostly large and mid caps.

## Disclaimer

This is a learning project. It is not investment advice.
