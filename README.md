# Equity Research Intelligence

A college project where I try to make stock analysis easier to understand. It pulls data for about 116 large Indian companies (NSE), calculates the usual ratios, scores each company against others in the same sector, and explains the result in simple sentences.

## Why

When I first looked at stock screeners, the numbers meant nothing to me. Is a P/E of 25 good? Is debt-to-equity of 1.5 a problem? It depends on the industry, and screeners don't tell you that. They also don't warn you when a number is misleading, like a profit that jumped only because of a one-time gain.

So the goal was a tool that does the boring part (collecting data, calculating ratios, comparing with peers) and then says in plain words what it found.

## What it does

- Company page with price, key ratios, income statement, balance sheet and cash flow (in Rs crore), a price chart and peers
- Each ratio gets a green / yellow / red rating with a one-line explanation
- Five scores from 0 to 100: profitability, growth, financial health, valuation and momentum, compared within the sector
- Warnings for things like negative equity, one-off profit jumps and heavy debt
- A stock finder where you pick company size, P/E range, ROE, debt and so on, or start from a preset
- Browse by sector and industry
- Compare two companies side by side
- Anomaly detection to spot unusual company-years (z-score, Isolation Forest and Local Outlier Factor, compared in `docs/anomaly_evaluation.md`)
- A data quality report (`docs/data_quality_report.md`)
- Light and dark theme, plus a small REST API

## Built with

Python, pandas, NumPy, yfinance, PostgreSQL, SQLAlchemy, scikit-learn, FastAPI, Streamlit, Plotly, pytest, Docker and GitHub Actions.

## How it's put together

Data comes from Yahoo Finance and is loaded into PostgreSQL by the scripts in `src/ingestion`. `src/features` calculates ratios, technical indicators and scores. `src/intelligence` turns those numbers into text, warnings and comparisons, and `src/ml` holds the anomaly detection. The API (`src/api`) and the Streamlit app (`app/`) both read from the database.

## Things to keep in mind

- The data is from Yahoo Finance, which is unofficial, so there are gaps and delays sometimes.
- There are only around four years of annual statements per company, and no quarterly results, news or dividends yet.
- Scores are relative. 80 means better than roughly 80% of similar companies, not that the stock is safe.
- Almost all the companies are large or mid caps, so the "small cap" filter finds very little.

This is a learning project and not investment advice.
