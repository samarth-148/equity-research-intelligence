# Data science components

What each part of the project does and which technique it uses.

## 1. Data engineering (foundation)
| Component | Where | Notes |
|---|---|---|
| Ingestion pipelines (prices, statements, company data) | `src/ingestion/` | Idempotent upserts, incremental price loads, per-ticker fault isolation |
| Cleaning & normalisation | `src/common.py`, parsers in `fundamentals.py` | NaN -> NULL, unit handling, phantom-period removal |
| **Currency reconciliation** | `fundamentals.resolve_statement_currency` | Detected mislabelled USD/INR statements by checking net income against EPS x shares; converted with FX rates |
| Relational schema, indexes | `sql/schema.sql` | Normalised tables + denormalised `company_snapshot` |
| Data-quality framework | `src/ingestion/quality.py`, `docs/data_quality_report.md` | Completeness, duplicates, range and accounting-identity checks |
| Automated tests, scheduled refresh | `tests/`, `.github/workflows/` | 75 tests |

## 2. Data analytics & statistics
| Component | Where | Method |
|---|---|---|
| Financial ratios (margins, ROE, ROCE, leverage, growth, CAGR) | `src/features/financial_metrics.py`, `score_inputs.py` | Deterministic formulas, guarded for negative equity and gaps |
| Technical indicators | `src/features/technicals.py` | SMA/EMA, Wilder RSI, MACD, annualised volatility, drawdown |
| Valuation at current price | `score_inputs.add_current_valuation` | Market cap, P/E, P/B, EV/EBITDA, FCF yield |
| **Peer-relative scoring** | `src/features/scoring.py` | Percentile ranks within sector, weighted pillar aggregation, robust to outliers (a statistical model, **not** machine learning) |
| Piotroski F-score | `score_inputs.piotroski_f_score` | Published 9-point accounting checklist |
| Descriptive/EDA views | dashboard *Explore industries* | Sector medians, P/E vs ROE scatter |

## 3. Machine learning
| Component | Where | Method |
|---|---|---|
| **Anomaly detection** | `src/ml/anomaly.py` | Robust z-scores vs sector peers -> three detectors: max-z baseline, **Isolation Forest**, **Local Outlier Factor** |
| **Model evaluation** | `scripts/run_evaluation.py`, `docs/anomaly_evaluation.md` | Synthetic anomaly injection, 30 trials, ROC-AUC and precision@k; result: LOF 0.91 / IF 0.88 / z-score 0.77 (strong), 0.82 / 0.78 / 0.67 (subtle) |
| Weak-label validation | same | Agreement with rule-based earnings-spike flag |

## 4. Rule-based intelligence
`src/intelligence/` - risk flags, trade-off sentences, traffic-light ratings, comparison verdicts and the guided
finder. All of them are deterministic rules, which keeps every result explainable and testable.

## Known limitations
About four fiscal years of statements per company, Yahoo Finance as an unofficial data source, and an anomaly
evaluation based on synthetic injection because real anomalies have no labels.
