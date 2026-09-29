# Architecture

```
yfinance ──► src/ingestion ──► PostgreSQL ──► src/features ──► PostgreSQL ──► (T2) src/intelligence ──► src/api ──► app/
              companies                         financial_metrics
              fundamentals                      valuation_metrics
              prices                            technicals
              shares
```

- `config/` is the only place that reads environment variables or builds the DB engine.
- Ingestion modules only write raw data; feature modules only read tables and write derived tables.
- Calculation logic is separated from I/O (`build_metrics`, `compute_indicators`, `parse_*`) so it is unit-testable without a DB or network.
- All writes are idempotent upserts, so any step can be re-run safely.
- `scripts/run_pipeline.py` sequences the steps: `daily` (prices, technicals, valuation) and `full` (adds companies, fundamentals, shares, financial metrics).
  Steps fail independently and the exit code reports failures.

Order matters: companies -> fundamentals -> shares -> financial_metrics -> prices -> technicals -> valuation.
