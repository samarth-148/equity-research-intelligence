# Data quality report

| Check | Table | Failed | Total | % failed |
|---|---|---|---|---|
| missing revenue | income_statement | 0 | 462 | 0.0 |
| missing gross_profit | income_statement | 96 | 462 | 20.78 **!** |
| missing ebitda | income_statement | 92 | 462 | 19.91 **!** |
| missing ebit | income_statement | 68 | 462 | 14.72 **!** |
| missing net_income | income_statement | 0 | 462 | 0.0 |
| missing total_assets | balance_sheet | 0 | 461 | 0.0 |
| missing total_debt | balance_sheet | 13 | 461 | 2.82 |
| missing total_equity | balance_sheet | 0 | 461 | 0.0 |
| missing current_assets | balance_sheet | 96 | 461 | 20.82 **!** |
| missing current_liabilities | balance_sheet | 96 | 461 | 20.82 **!** |
| missing operating_cash_flow | cash_flow | 20 | 462 | 4.33 |
| missing capital_expenditures | cash_flow | 1 | 462 | 0.22 |
| missing free_cash_flow | cash_flow | 0 | 462 | 0.0 |
| missing roe | financial_metrics | 6 | 462 | 1.3 |
| missing roce | financial_metrics | 69 | 462 | 14.94 **!** |
| missing net_margin | financial_metrics | 0 | 462 | 0.0 |
| missing debt_to_equity | financial_metrics | 19 | 462 | 4.11 |
| missing pe_ratio | financial_metrics | 16 | 462 | 3.46 |
| negative revenue | income_statement | 0 | 462 | 0.0 |
| negative total assets | balance_sheet | 0 | 461 | 0.0 |
| current assets > total assets | balance_sheet | 0 | 461 | 0.0 |
| gross margin outside [-1, 1] | financial_metrics | 0 | 462 | 0.0 |
| RSI outside [0, 100] | company_technical_indicators | 0 | 141150 | 0.0 |
| non-positive close price | daily_prices | 0 | 141150 | 0.0 |
| high < low price | daily_prices | 0 | 141150 | 0.0 |
| duplicate periods | financial_periods | 0 | 462 | 0.00 |
| duplicate prices | daily_prices | 0 | 141150 | 0.00 |
| duplicate tickers | companies | 0 | 116 | 0.00 |
| gross profit = revenue - cost of goods | cross-statement | 1 | 366 | 0.27 |
| assets = liabilities + equity | cross-statement | 104 | 461 | 22.56 **!** |
| free cash flow = operating cash flow + capex | cross-statement | 0 | 441 | 0.0 |

`missing` rows show how much data a column lacks (yfinance does not report every line for every company). `!` marks 10%+ failures. Accounting identities use a 2% tolerance.

Known explanation: `assets = liabilities + equity` fails where a company has minority interests, because `total_equity` stores equity attributable to the company's own shareholders only.
