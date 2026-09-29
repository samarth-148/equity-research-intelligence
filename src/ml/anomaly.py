"""Financial anomaly detection: three simple methods, compared and evaluated.

Every company-year is described by ratios expressed as ROBUST Z-SCORES versus its sector peers in the same fiscal
year (median / MAD, so one extreme company cannot distort the yardstick). Three detectors then score each row:

  1. zmax      - the largest absolute robust z-score across features (transparent statistical baseline)
  2. iforest   - Isolation Forest (how quickly a row is isolated by random splits)
  3. lof       - Local Outlier Factor (how sparse the row's neighbourhood is compared with its neighbours')

Higher score = more unusual. Evaluation: inject synthetic anomalies of known size into real rows and measure how well
each method finds them (ROC-AUC and precision@k), because real anomalies have no ground-truth labels.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score
from sklearn.neighbors import LocalOutlierFactor
from sqlalchemy import text

from config.database import engine

FEATURES = ["gross_margin", "operating_margin", "net_margin", "roe", "roa", "debt_to_equity", "interest_coverage",
            "revenue_growth_yoy", "net_income_growth_yoy", "fcf_margin"]
LABELS = {"gross_margin": "gross margin", "operating_margin": "operating margin", "net_margin": "net profit margin",
          "roe": "return on equity", "roa": "return on assets", "debt_to_equity": "debt relative to equity",
          "interest_coverage": "interest coverage", "revenue_growth_yoy": "sales growth",
          "net_income_growth_yoy": "profit growth", "fcf_margin": "free cash flow margin"}
MIN_GROUP = 5          # smaller sector-years fall back to the whole fiscal year
MIN_FEATURES = 5       # rows with fewer usable ratios are skipped
Z_CLIP = 10.0
CONTAMINATION = 0.05   # a method "flags" its top 5% of rows
METHODS = ("zmax", "iforest", "lof")

LOAD_QUERY = text("""
    SELECT c.ticker, c.company_name, c.sector, p.fiscal_year,
           m.gross_margin, m.operating_margin, m.net_margin, m.roe, m.roa, m.debt_to_equity, m.interest_coverage,
           m.revenue_growth_yoy, m.net_income_growth_yoy,
           CASE WHEN i.revenue > 0 THEN cf.free_cash_flow / i.revenue END AS fcf_margin
    FROM financial_metrics m
    JOIN financial_periods p USING (period_id)
    JOIN companies c USING (company_id)
    LEFT JOIN income_statement i USING (period_id)
    LEFT JOIN cash_flow cf USING (period_id)
    ORDER BY c.ticker, p.fiscal_year""")


# ------------------------------------------------------------------ features
def robust_z(df: pd.DataFrame, features: list[str] = FEATURES) -> pd.DataFrame:
    """Robust z-scores of each feature versus the row's (sector, fiscal_year) peers; NaN where not computable."""
    out = pd.DataFrame(index=df.index, columns=features, dtype=float)
    size = df.groupby(["sector", "fiscal_year"])["ticker"].transform("count")
    group_key = df["sector"].where(size >= MIN_GROUP, "__all__")
    for f in features:
        x = pd.to_numeric(df[f], errors="coerce").astype(float)
        grp = [group_key, df["fiscal_year"]]
        med = x.groupby(grp).transform("median")
        mad = (x - med).abs().groupby(grp).transform("median") * 1.4826
        # floor the spread so near-constant features do not explode into huge z-scores
        floor = np.maximum(x.abs().groupby(grp).transform("median") * 0.05, 1e-3)
        out[f] = ((x - med) / np.maximum(mad, floor)).clip(-Z_CLIP, Z_CLIP)
    return out


def prepare(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (meta rows kept, z-feature matrix with NaN -> 0 i.e. 'typical'). Rows with too few features are dropped."""
    z = robust_z(raw)
    keep = z.notna().sum(axis=1) >= MIN_FEATURES
    return raw.loc[keep].reset_index(drop=True), z.loc[keep].fillna(0.0).reset_index(drop=True)


# ------------------------------------------------------------------ detectors
def score_zmax(z: np.ndarray) -> np.ndarray:
    return np.abs(z).max(axis=1)


def score_iforest(z: np.ndarray, seed: int = 0) -> np.ndarray:
    model = IsolationForest(n_estimators=200, random_state=seed, contamination="auto").fit(z)
    return -model.score_samples(z)


def score_lof(z: np.ndarray, seed: int = 0) -> np.ndarray:
    k = int(min(20, max(2, len(z) // 5)))
    return -LocalOutlierFactor(n_neighbors=k).fit(z).negative_outlier_factor_


DETECTORS = {"zmax": score_zmax, "iforest": score_iforest, "lof": score_lof}


def all_scores(z: np.ndarray, seed: int = 0) -> dict[str, np.ndarray]:
    return {"zmax": score_zmax(z), "iforest": score_iforest(z, seed), "lof": score_lof(z, seed)}


# ------------------------------------------------------------------ evaluation
def inject(z: np.ndarray, rate: float, magnitude: tuple[float, float], rng: np.random.Generator):
    """Copy of z with synthetic anomalies: 1-3 random features of ~`rate` of rows shifted by +/- `magnitude` sigmas."""
    z = z.copy()
    n, p = z.shape
    k = max(1, int(round(rate * n)))
    idx = rng.choice(n, size=k, replace=False)
    for i in idx:
        cols = rng.choice(p, size=rng.integers(1, 4), replace=False)
        z[i, cols] += rng.choice([-1, 1], size=len(cols)) * rng.uniform(*magnitude, size=len(cols))
    labels = np.zeros(n, dtype=int)
    labels[idx] = 1
    return z, labels


def precision_at_k(score: np.ndarray, labels: np.ndarray) -> float:
    k = int(labels.sum())
    return float(labels[np.argsort(-score)[:k]].mean())


@dataclass
class EvalResult:
    method: str
    difficulty: str
    auc: float
    auc_std: float
    precision_at_k: float
    p_std: float


def evaluate(z: np.ndarray, trials: int = 30, rate: float = 0.05, seed: int = 0) -> pd.DataFrame:
    """Average AUC and precision@k over `trials` random injections, for strong and subtle anomalies."""
    difficulties = {"strong (5-8 sigma)": (5.0, 8.0), "subtle (3-4.5 sigma)": (3.0, 4.5)}
    rng = np.random.default_rng(seed)
    rows = []
    for diff, magnitude in difficulties.items():
        auc = {m: [] for m in METHODS}
        prec = {m: [] for m in METHODS}
        for t in range(trials):
            zi, y = inject(z, rate, magnitude, rng)
            for m, s in all_scores(zi, seed=t).items():
                auc[m].append(roc_auc_score(y, s))
                prec[m].append(precision_at_k(s, y))
        for m in METHODS:
            rows.append(EvalResult(m, diff, np.mean(auc[m]), np.std(auc[m]), np.mean(prec[m]), np.std(prec[m])))
    return pd.DataFrame([r.__dict__ for r in rows])


# ------------------------------------------------------------------ real-data detection
def explain(z_row: pd.Series, top: int = 2) -> str:
    """Plain-English reason from the most extreme features of a row."""
    parts = []
    for f in z_row.abs().sort_values(ascending=False).index[:top]:
        if abs(z_row[f]) < 3:
            continue
        parts.append(f"{LABELS[f]} is {'far higher' if z_row[f] > 0 else 'far lower'} than typical for its sector")
    return "; ".join(parts)


def detect(raw: pd.DataFrame, contamination: float = CONTAMINATION) -> pd.DataFrame:
    """Score every company-year. `votes` = how many methods rank it in their top `contamination`."""
    meta, z = prepare(raw)
    scores = all_scores(z.to_numpy())
    out = meta[["ticker", "company_name", "sector", "fiscal_year"]].copy()
    votes = np.zeros(len(out), dtype=int)
    for m, s in scores.items():
        out[f"score_{m}"] = s
        votes += (s >= np.quantile(s, 1 - contamination)).astype(int)
    ranks = np.mean([pd.Series(s).rank(pct=True) for s in scores.values()], axis=0)
    out["votes"] = votes
    out["ensemble"] = ranks
    out["reason"] = [explain(z.iloc[i]) for i in range(len(out))]
    return out


def load_raw() -> pd.DataFrame:
    with engine.connect() as conn:
        raw = pd.read_sql(LOAD_QUERY, conn)
    for col in FEATURES:  # Postgres NUMERIC arrives as Decimal
        raw[col] = pd.to_numeric(raw[col], errors="coerce").astype(float)
    return raw


def flagged(detected: pd.DataFrame, min_votes: int = 2) -> pd.DataFrame:
    return detected[detected["votes"] >= min_votes].sort_values(["ensemble"], ascending=False)


def rule_based_labels(raw: pd.DataFrame) -> pd.Series:
    """Weak labels from the project's rule-based earnings-spike flag (profit more than doubled, sales roughly flat)."""
    spike = (raw["net_income_growth_yoy"] > 1.0) & (raw["revenue_growth_yoy"] < 0.25)
    return spike.astype(int)
