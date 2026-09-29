# Data Dictionary

## Tables
| Table | Grain | Source |
|---|---|---|
| companies | one row per ticker | yfinance `info` |
| financial_periods | company x fiscal year (`FY`) | yfinance annual statements; `shares_outstanding` from balance sheet "Ordinary Shares Number", falling back to current `sharesOutstanding` |
| income_statement / balance_sheet / cash_flow | one row per period | yfinance annual statements (INR) |
| financial_metrics | one row per period | computed (`src/features`) |
| daily_prices | ticker x trading day | yfinance, **unadjusted** OHLCV |
| company_technical_indicators | ticker x trading day | computed from `daily_prices` |

## financial_metrics
| Column | Definition |
|---|---|
| gross / operating / ebitda / net_margin | gross profit, EBIT, EBITDA, net income divided by revenue |
| roe, roa | net income / total equity, / total assets (year-end balances) |
| roce | EBIT / (total equity + total debt) |
| debt_to_equity, debt_to_assets | total debt / equity, / assets |
| interest_coverage | EBIT / abs(interest expense) |
| *_growth_yoy | (current - prior) / abs(prior), only when prior row is the immediately preceding fiscal year |
| market_cap | shares_outstanding x last close within 10 days on/before period end |
| pe_ratio, pb_ratio | market cap / net income, / equity (NULL when denominator <= 0) |
| ev_ebitda | (market cap + debt - cash) / EBITDA (NULL when EBITDA <= 0; not meaningful for banks/NBFCs) |

Ratios with |value| >= 9999 or a zero/NULL denominator are stored as NULL.

## Technical indicators
SMA/EMA 20/50/200, Wilder RSI(14), MACD(12,26,9) + signal, annualised 30-day volatility (std of daily returns x sqrt(252)).
Warm-up rows are NULL.

## company_scores (Trimester 2)
One row per company per `score_date`, built from each company's latest fiscal period (max 2 years old) and latest price signals.
Every metric becomes a 0-100 percentile rank versus sector peers (whole universe if the sector has < 8 companies);
100 = best, "lower is better" metrics are inverted. Pillar = mean of its available metric percentiles
(NULL when under half are available). Overall = weighted mean of available pillars (NULL if < 3 pillars).

| Pillar (weight) | Metrics |
|---|---|
| profitability (25%) | gross/operating/EBITDA/net margin, ROE, ROA, ROCE |
| growth (20%) | revenue, net income, EBITDA YoY growth |
| financial_health (20%) | debt/equity, debt/assets (lower better), interest coverage, FCF margin, OCF/net income (capped at 5x, profitable firms only) |
| valuation (20%) | P/E, P/B, EV/EBITDA (lower better; NULL/negative-earnings names get no credit) |
| momentum (15%) | 6-month return, price vs SMA200, SMA50 vs SMA200, MACD-minus-signal / price, 30d volatility (lower better) |

Financial Services (banks, NBFCs, insurers) are not scored on margins other than net margin, leverage, EBITDA or FCF metrics;
they are judged on net margin, ROE, ROA, revenue/net-income growth, P/E, P/B and momentum.
Scores are relative, not absolute: 80 means "better than ~80% of peers", not "a good business".

## company_snapshot (feeds finder, compare, company pages)
One row per company, rebuilt by the pipeline after scoring. Latest fiscal-year ratios combined with **today's** price:
market cap, P/E, P/B, EV/EBITDA, FCF yield, EPS (net income / shares), book value per share, 52-week high/low (intraday),
day change, RSI, sector median P/E, risk flags and a size bucket.
Size buckets use absolute approximations of AMFI cut-offs: Large >= Rs 90,000 crore, Mid >= Rs 30,000 crore, else Small.
(SEBI ranks all listed companies; this universe is only ~116 large names, so it is mostly Large/Mid.)

## Reporting currency
Yahoo's `financialCurrency` label is unreliable (HCLTech is labelled USD but reports INR). Ingestion verifies the
currency by reconciling statement net income with EPS x shares, converts genuine foreign-currency statements (Infosys, USD)
to INR at the period-end rate, and refuses to store a company whose numbers reconcile with neither.

## Known limitations
- yfinance returns ~4 years of annual statements.
- Historical share counts fall back to today's count where the balance sheet does not report one, which
  overstates/understates historical market cap for companies with splits, bonuses or buybacks.
