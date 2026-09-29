"""Evaluate the anomaly detectors and write docs/anomaly_evaluation.md:  python scripts/run_evaluation.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from src.ml import anomaly  # noqa: E402


def main() -> None:
    raw = anomaly.load_raw()
    meta, z = anomaly.prepare(raw)
    zm = z.to_numpy()
    print(f"{len(meta)} company-years, {zm.shape[1]} features")

    results = anomaly.evaluate(zm, trials=30)
    detected = anomaly.detect(raw)
    flags = anomaly.flagged(detected)

    # Weak-label check: do the detectors rank the rule-based earnings-spike rows high?
    keep = anomaly.robust_z(raw).notna().sum(axis=1) >= anomaly.MIN_FEATURES
    weak = anomaly.rule_based_labels(raw.loc[keep]).reset_index(drop=True)
    weak_rows = []
    if weak.sum() >= 3:
        for m in anomaly.METHODS:
            weak_rows.append((m, roc_auc_score(weak, detected[f"score_{m}"])))

    md = ["# Anomaly detection evaluation", "",
          f"Data: {len(meta)} company-years ({meta['ticker'].nunique()} companies), {zm.shape[1]} ratios expressed as "
          "robust z-scores versus sector peers in the same fiscal year.", "",
          "## 1. Synthetic-injection benchmark",
          "5% of rows get 1-3 features shifted by a known number of standard deviations; each method must rank the "
          "injected rows highest. Mean over 30 random trials. AUC 0.5 = random, 1.0 = perfect. "
          "Precision@k = share of the top-k scored rows (k = number injected) that really were injected.", "",
          "| Method | Difficulty | AUC (mean +/- sd) | Precision@k (mean +/- sd) |", "|---|---|---|---|"]
    for r in results.itertuples():
        md.append(f"| {r.method} | {r.difficulty} | {r.auc:.3f} +/- {r.auc_std:.3f} | {r.precision_at_k:.3f} +/- {r.p_std:.3f} |")
    best = results.sort_values("auc", ascending=False).groupby("difficulty").head(1)
    md += ["", "Best method per difficulty: " + "; ".join(f"**{r.method}** ({r.difficulty}, AUC {r.auc:.3f})"
                                                        for r in best.itertuples()) + ".", ""]
    if weak_rows:
        md += ["## 2. Agreement with the rule-based earnings-spike flag",
               f"{int(weak.sum())} rows are labelled by the rule 'profit more than doubled while sales grew < 25%'. "
               "AUC of each detector at ranking those rows first (caution: `zmax` and the rule both use the profit-growth "
               "feature, so this is not independent evidence):", "", "| Method | AUC |", "|---|---|"]
        md += [f"| {m} | {a:.3f} |" for m, a in weak_rows]
        md.append("")
    md += ["## 3. Most unusual real company-years (flagged by at least 2 of 3 methods)", "",
           "| Company | Year | Votes | Why |", "|---|---|---|---|"]
    for r in flags.head(15).itertuples():
        md.append(f"| {r.company_name} | FY{r.fiscal_year} | {r.votes}/3 | {r.reason or '-'} |")
    md += ["", "## Limitations",
           "- Only about four fiscal years per company are available, so time-series methods (change-point, seasonality) "
           "are not used; detection is cross-sectional (versus peers).",
           "- Synthetic anomalies are a proxy: real financial anomalies are often subtler and can be legitimate "
           "(an acquisition, a one-off gain), so a flag means 'worth a look', not 'wrong'.",
           f"- `zmax` (largest single z-score) performs worst: real financial ratios are heavy-tailed, and "
           f"{100 * (np.abs(zm).max(axis=1) >= 5).mean():.0f}% of real company-years already have a z-score of 5 or more, "
           "so an injected 5-sigma shift is hidden among natural extremes. Density-based LOF and Isolation Forest use all "
           "features together and cope better.",
           "- Precision@k is modest even for the best method: with a heavy-tailed real dataset, ranking exactly the injected "
           "rows first is hard. Treat flags as a shortlist for human review."]
    out = Path(__file__).resolve().parent.parent / "docs" / "anomaly_evaluation.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(results.round(3).to_string(index=False))
    print(f"\n{len(flags)} flagged rows. Written to {out}")


if __name__ == "__main__":
    main()
