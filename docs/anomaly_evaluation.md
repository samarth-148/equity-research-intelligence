# Anomaly detection evaluation

Data: 462 company-years (116 companies), 10 ratios expressed as robust z-scores versus sector peers in the same fiscal year.

## 1. Synthetic-injection benchmark
5% of rows get 1-3 features shifted by a known number of standard deviations; each method must rank the injected rows highest. Mean over 30 random trials. AUC 0.5 = random, 1.0 = perfect. Precision@k = share of the top-k scored rows (k = number injected) that really were injected.

| Method | Difficulty | AUC (mean +/- sd) | Precision@k (mean +/- sd) |
|---|---|---|---|
| zmax | strong (5-8 sigma) | 0.772 +/- 0.022 | 0.103 +/- 0.050 |
| iforest | strong (5-8 sigma) | 0.877 +/- 0.026 | 0.267 +/- 0.058 |
| lof | strong (5-8 sigma) | 0.907 +/- 0.030 | 0.397 +/- 0.088 |
| zmax | subtle (3-4.5 sigma) | 0.669 +/- 0.024 | 0.067 +/- 0.046 |
| iforest | subtle (3-4.5 sigma) | 0.775 +/- 0.030 | 0.117 +/- 0.052 |
| lof | subtle (3-4.5 sigma) | 0.816 +/- 0.037 | 0.190 +/- 0.048 |

Best method per difficulty: **lof** (strong (5-8 sigma), AUC 0.907); **lof** (subtle (3-4.5 sigma), AUC 0.816).

## 2. Agreement with the rule-based earnings-spike flag
21 rows are labelled by the rule 'profit more than doubled while sales grew < 25%'. AUC of each detector at ranking those rows first (caution: `zmax` and the rule both use the profit-growth feature, so this is not independent evidence):

| Method | AUC |
|---|---|
| zmax | 0.720 |
| iforest | 0.653 |
| lof | 0.704 |

## 3. Most unusual real company-years (flagged by at least 2 of 3 methods)

| Company | Year | Votes | Why |
|---|---|---|---|
| Jio Financial Services Limited | FY2023 | 3/3 | free cash flow margin is far higher than typical for its sector; operating margin is far higher than typical for its sector |
| InterGlobe Aviation Limited | FY2026 | 3/3 | profit growth is far lower than typical for its sector; debt relative to equity is far higher than typical for its sector |
| Jio Financial Services Limited | FY2024 | 3/3 | sales growth is far higher than typical for its sector; profit growth is far higher than typical for its sector |
| Apollo Hospitals Enterprise Limited | FY2024 | 3/3 | debt relative to equity is far higher than typical for its sector; net profit margin is far lower than typical for its sector |
| Bajaj Housing Finance Limited | FY2024 | 3/3 | gross margin is far lower than typical for its sector; debt relative to equity is far higher than typical for its sector |
| Coal India Limited | FY2026 | 2/3 | interest coverage is far higher than typical for its sector; free cash flow margin is far higher than typical for its sector |
| Bajaj Housing Finance Limited | FY2026 | 3/3 | gross margin is far lower than typical for its sector; interest coverage is far higher than typical for its sector |
| InterGlobe Aviation Limited | FY2024 | 2/3 | debt relative to equity is far higher than typical for its sector; return on equity is far higher than typical for its sector |
| Tata Motors Limited | FY2025 | 2/3 | sales growth is far lower than typical for its sector; profit growth is far lower than typical for its sector |
| Jio Financial Services Limited | FY2026 | 2/3 | free cash flow margin is far lower than typical for its sector; sales growth is far higher than typical for its sector |
| Vodafone Idea Limited | FY2024 | 2/3 | return on assets is far lower than typical for its sector; net profit margin is far lower than typical for its sector |
| ITC Limited | FY2025 | 2/3 | interest coverage is far higher than typical for its sector; net profit margin is far higher than typical for its sector |
| Tech Mahindra Limited | FY2024 | 2/3 | profit growth is far lower than typical for its sector |
| Coal India Limited | FY2024 | 2/3 | interest coverage is far higher than typical for its sector; net profit margin is far higher than typical for its sector |
| Eternal Limited | FY2026 | 2/3 | sales growth is far higher than typical for its sector |

## Limitations
- Only about four fiscal years per company are available, so time-series methods (change-point, seasonality) are not used; detection is cross-sectional (versus peers).
- Synthetic anomalies are a proxy: real financial anomalies are often subtler and can be legitimate (an acquisition, a one-off gain), so a flag means 'worth a look', not 'wrong'.
- `zmax` (largest single z-score) performs worst: real financial ratios are heavy-tailed, and 35% of real company-years already have a z-score of 5 or more, so an injected 5-sigma shift is hidden among natural extremes. Density-based LOF and Isolation Forest use all features together and cope better.
- Precision@k is modest even for the best method: with a heavy-tailed real dataset, ranking exactly the injected rows first is hard. Treat flags as a shortlist for human review.
