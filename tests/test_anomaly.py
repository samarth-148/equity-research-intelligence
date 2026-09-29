import numpy as np
import pandas as pd

from src.ml import anomaly


def _raw(n=60, seed=0):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame(rng.normal(0.15, 0.03, (n, len(anomaly.FEATURES))), columns=anomaly.FEATURES)
    df["ticker"] = [f"T{i}" for i in range(n)]
    df["company_name"] = df["ticker"]
    df["sector"] = ["A"] * (n // 2) + ["B"] * (n - n // 2)
    df["fiscal_year"] = 2025
    return df


def test_robust_z_is_centred_per_sector_and_ignores_one_extreme():
    df = _raw()
    df.loc[0, "net_margin"] = 5.0   # extreme outlier must not distort its peers' scale
    z = anomaly.robust_z(df)
    assert abs(z.loc[df["sector"] == "A", "roe"].median()) < 0.3
    assert z.loc[0, "net_margin"] >= 9        # clipped at Z_CLIP but huge
    assert abs(z.loc[1, "net_margin"]) < 3


def test_prepare_drops_rows_with_too_few_features():
    df = _raw()
    df.loc[3, anomaly.FEATURES[:8]] = np.nan
    meta, z = anomaly.prepare(df)
    assert len(meta) == len(df) - 1 and not z.isna().any().any()


def test_detectors_rank_an_obvious_outlier_first():
    df = _raw()
    df.loc[7, anomaly.FEATURES[:4]] += 0.6   # ~20 sigma in four features
    _, z = anomaly.prepare(df)
    for name, scores in anomaly.all_scores(z.to_numpy()).items():
        assert int(np.argmax(scores)) == 7, name


def test_inject_labels_and_evaluate_beat_random():
    z = np.random.default_rng(1).normal(size=(200, 10))
    zi, y = anomaly.inject(z, 0.05, (5, 8), np.random.default_rng(2))
    assert y.sum() == 10 and not np.allclose(z, zi)
    res = anomaly.evaluate(z, trials=3)
    assert len(res) == 6 and (res["auc"] > 0.6).all()


def test_detect_votes_and_plain_english_reason():
    df = _raw()
    df.loc[7, "net_margin"] = 1.5
    df.loc[7, "roe"] = 2.0
    out = anomaly.detect(df)
    row = out[out["ticker"] == "T7"].iloc[0]
    assert row["votes"] >= 2 and "far higher than typical" in row["reason"]
    assert "T7" in anomaly.flagged(out)["ticker"].tolist()
