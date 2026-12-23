import re
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from backend.core.preprocessing import _tokenize_col_name, _validate_geo_pair, guess_column_mapping


_NUM_STRING_RE = re.compile(r"^[$₹€£]?\s*-?[\d,]+(?:\.\d+)?\s*[*%]?$")
_INDEX_OR_ID_TOKENS = {"id", "no", "number", "num", "index", "idx", "sno", "sr", "serial", "row"}
_ORDINAL_LOW_PRIORITY = {"position", "pos", "inning", "innings", "rank", "sl"}
_PRIORITY_METRIC_TOKENS = {"score", "runs", "sales", "revenue", "profit", "amount", "total", "price", "distance", "fuel", "points", "goals", "marks"}
_AVG_RATE_TOKENS = {"rate", "pct", "percent", "percentage", "ratio", "avg", "average", "mean", "temp", "year", "sr"}


def infer_domain_label(columns: List[str]) -> str:
    """Infer a friendly analytics domain title from dataset column headers."""
    tokens = set()
    for col in columns:
        tokens.update(_tokenize_col_name(str(col)))

    domain_rules = [
        (
            "Sports & Performance Analytics",
            {"score", "runs", "wickets", "centuries", "hundreds", "innings", "inns", "strike", "opponent", "against", "venue", "match", "batting", "bowling", "goals", "team", "player"},
        ),
        (
            "Commercial & Financial Analytics",
            {"revenue", "sales", "profit", "price", "order", "customer", "product", "margin", "discount", "stock", "close", "open", "volume", "amount", "spend"},
        ),
        (
            "Workforce & HR Analytics",
            {"employee", "salary", "department", "attrition", "tenure", "designation", "hire", "payroll"},
        ),
        (
            "Fleet & Supply Chain Tabular",
            {"vehicle", "truck", "fuel", "speed", "shipment", "warehouse", "cargo", "logistics", "trip", "fleet"},
        ),
        (
            "Sensor & Environmental Telemetry",
            {"temperature", "humidity", "pressure", "voltage", "sensor", "aqi", "pm25", "watt"},
        ),
    ]

    best_label = "Universal Tabular Intelligence"
    best_hits = 1  # Require at least 2 domain token hits to specialize
    for label, vocab in domain_rules:
        hits = len(tokens.intersection(vocab))
        if hits > best_hits:
            best_hits = hits
            best_label = label
    return best_label


def _try_coerce_numeric_series(series: pd.Series) -> Optional[pd.Series]:
    """Convert formatted numeric strings (e.g., '183*', '₹1,250', '84.5%') into float if >=85% match."""
    if pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
        return None
    non_null = series.dropna().astype(str).str.strip()
    non_null = non_null[non_null != ""]
    if len(non_null) == 0:
        return None

    matches = non_null.str.match(_NUM_STRING_RE)
    if matches.mean() < 0.85:
        return None

    cleaned = (
        series.astype(str)
        .str.strip()
        .str.replace(r"[$₹€£,*%\s]", "", regex=True)
    )
    parsed = pd.to_numeric(cleaned, errors="coerce")
    if parsed.notna().sum() / max(len(non_null), 1) >= 0.85:
        return parsed
    return None


def _try_coerce_datetime_series(series: pd.Series, col_name: str) -> Optional[pd.Series]:
    """Safely parse date/datetime text columns without misclassifying pure numeric columns."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    if pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
        return None

    non_null = series.dropna().astype(str).str.strip()
    non_null = non_null[non_null != ""]
    if len(non_null) == 0:
        return None

    tokens = set(_tokenize_col_name(col_name))
    has_date_sep = non_null.str.contains(r"[-/:]|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec", case=False, regex=True).mean() >= 0.70
    if not has_date_sep and not tokens.intersection({"date", "time", "timestamp", "datetime"}):
        return None

    parsed = pd.to_datetime(series, errors="coerce")
    if parsed.notna().sum() / max(len(non_null), 1) >= 0.75:
        return parsed
    return None


def _is_id_or_index_col(col_name: str, series: pd.Series) -> bool:
    tokens = set(_tokenize_col_name(col_name))
    if tokens.intersection(_INDEX_OR_ID_TOKENS) and not tokens.intersection({"score", "runs", "sales", "amount"}):
        return True
    if pd.api.types.is_integer_dtype(series) and len(series) >= 5 and series.is_monotonic_increasing and series.is_unique:
        return bool(tokens.intersection({"no", "id", "index", "sr"}))
    return False


def _is_year_col(col_name: str, series: pd.Series) -> bool:
    tokens = set(_tokenize_col_name(col_name))
    if "year" in tokens and pd.api.types.is_numeric_dtype(series):
        s = series.dropna()
        return len(s) > 0 and ((s >= 1800) & (s <= 2100)).mean() >= 0.9
    return False


def profile_dataframe(raw_df: pd.DataFrame) -> Dict[str, Any]:
    """Profile any DataFrame's column types, primary metrics, categories, dates, and optional geo pair."""
    df = raw_df.copy()

    for col in list(df.columns):
        dt = _try_coerce_datetime_series(df[col], str(col))
        if dt is not None:
            df[col] = dt
            continue
        num = _try_coerce_numeric_series(df[col])
        if num is not None:
            df[col] = num

    numeric_cols: List[str] = []
    datetime_cols: List[str] = []
    categorical_cols: List[str] = []
    year_cols: List[str] = []

    for col in df.columns:
        s = df[col]
        if pd.api.types.is_datetime64_any_dtype(s):
            datetime_cols.append(col)
        elif pd.api.types.is_bool_dtype(s):
            categorical_cols.append(col)
        elif pd.api.types.is_numeric_dtype(s):
            if _is_year_col(str(col), s):
                year_cols.append(col)
            numeric_cols.append(col)
        else:
            categorical_cols.append(col)

    # Geo pair validation (only if true coordinate columns exist)
    guessed = guess_column_mapping([str(c) for c in df.columns])
    has_geo = _validate_geo_pair(df, guessed.get("lat"), guessed.get("lon"))
    geo_pair: Optional[Tuple[str, str]] = (guessed["lat"], guessed["lon"]) if has_geo else None

    metric_candidates = [
        c for c in numeric_cols
        if not _is_id_or_index_col(str(c), df[c])
        and c not in (geo_pair or ())
        and c not in year_cols
    ]
    if not metric_candidates:
        metric_candidates = [c for c in numeric_cols if c not in (geo_pair or ())]
    if not metric_candidates:
        metric_candidates = list(numeric_cols)

    def _metric_priority(c: str) -> Tuple[int, int]:
        toks = set(_tokenize_col_name(str(c)))
        if toks.intersection(_PRIORITY_METRIC_TOKENS):
            return (0, list(df.columns).index(c))
        if toks.intersection(_ORDINAL_LOW_PRIORITY):
            return (2, list(df.columns).index(c))
        return (1, list(df.columns).index(c))

    metric_candidates = sorted(metric_candidates, key=_metric_priority)
    primary_numeric = metric_candidates[0] if metric_candidates else None
    secondary_numeric = metric_candidates[1] if len(metric_candidates) > 1 else None

    # Prefer rich 3..20 category columns (e.g. Against, Format) before binary Yes/No flags
    def _cat_rank(c: str) -> Tuple[int, int]:
        u = int(df[c].nunique(dropna=True))
        if 3 <= u <= 20:
            return (0, -u)
        if u == 2:
            return (1, 2)
        if 21 <= u <= 45:
            return (2, u)
        if u > 45:
            return (3, u)
        return (4, u)

    categorical_cols = sorted(categorical_cols, key=_cat_rank)
    primary_cat = categorical_cols[0] if categorical_cols else None
    secondary_cat = categorical_cols[1] if len(categorical_cols) > 1 else None

    time_trend_col = datetime_cols[0] if datetime_cols else (year_cols[0] if year_cols else None)

    summary_rows = []
    total_rows = max(len(df), 1)
    for col in df.columns:
        s = df[col]
        non_null = int(s.notna().sum())
        missing_pct = round((1.0 - non_null / total_rows) * 100.0, 1)
        if col in datetime_cols:
            dtype_tag = "Datetime"
        elif col in year_cols:
            dtype_tag = "Year / Ordinal"
        elif col in numeric_cols:
            dtype_tag = "Numeric"
        else:
            dtype_tag = "Categorical / Text"
        sample_val = str(s.dropna().iloc[0])[:40] if non_null > 0 else "—"
        summary_rows.append(
            {
                "Column": str(col),
                "Detected_Type": dtype_tag,
                "Non_Null": non_null,
                "Missing_%": missing_pct,
                "Unique_Values": int(s.nunique(dropna=True)),
                "Sample_Value": sample_val,
            }
        )

    return {
        "df": df,
        "domain_label": infer_domain_label([str(c) for c in df.columns]),
        "numeric_cols": numeric_cols,
        "metric_candidates": metric_candidates,
        "categorical_cols": categorical_cols,
        "datetime_cols": datetime_cols,
        "year_cols": year_cols,
        "primary_numeric": primary_numeric,
        "secondary_numeric": secondary_numeric,
        "primary_cat": primary_cat,
        "secondary_cat": secondary_cat,
        "time_trend_col": time_trend_col,
        "geo_pair": geo_pair,
        "column_summary": pd.DataFrame(summary_rows),
    }


def _format_num(val: float) -> str:
    if abs(val) >= 100 or float(val).is_integer():
        return f"{val:,.0f}" if abs(val - round(val)) < 1e-6 else f"{val:,.2f}"
    return f"{val:,.2f}"


def build_dynamic_kpis(df: pd.DataFrame, profile: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Build 4 domain-agnostic KPI cards tailored cleanly to the uploaded CSV's columns."""
    total_cells = max(len(df) * max(len(df.columns), 1), 1)
    completeness = (1.0 - int(df.isna().sum().sum()) / total_cells) * 100.0

    cards: List[Dict[str, Any]] = [
        {
            "label": "Total Records",
            "value": f"{len(df):,}",
            "delta": f"{len(df.columns)} Columns • {completeness:.1f}% Complete",
            "accent": "#0284C7",
            "status_dot": "#0284C7",
        }
    ]

    p_num = profile.get("primary_numeric")
    if p_num and p_num in df.columns and df[p_num].notna().any():
        s = df[p_num].dropna().astype(float)
        tokens = set(_tokenize_col_name(str(p_num)))
        is_rate_like = bool(tokens.intersection(_AVG_RATE_TOKENS))
        if is_rate_like:
            cards.append(
                {
                    "label": f"Avg {p_num}",
                    "value": f"{s.mean():,.2f}",
                    "delta": f"Min: {_format_num(s.min())} • Max: {_format_num(s.max())}",
                    "accent": "#0066FF",
                    "status_dot": "#0066FF",
                    "spark": [float(v) for v in s.head(12)],
                }
            )
        else:
            cards.append(
                {
                    "label": f"Total {p_num}",
                    "value": _format_num(float(s.sum())),
                    "delta": f"Avg: {s.mean():,.1f} • Peak: {_format_num(float(s.max()))}",
                    "accent": "#0066FF",
                    "status_dot": "#0066FF",
                    "spark": [float(v) for v in s.head(12)],
                }
            )
    else:
        cards.append(
            {
                "label": "Numeric Fields",
                "value": str(len(profile.get("numeric_cols", []))),
                "delta": f"{len(profile.get('categorical_cols', []))} Text/Category Columns",
                "accent": "#0066FF",
                "status_dot": "#0066FF",
            }
        )

    p_cat = profile.get("primary_cat")
    if p_cat and p_cat in df.columns and df[p_cat].dropna().any():
        vc = df[p_cat].dropna().astype(str).value_counts()
        top_name = str(vc.index[0])
        display_top = top_name if len(top_name) <= 18 else f"{top_name[:16]}.."
        cards.append(
            {
                "label": f"Top {p_cat}",
                "value": display_top,
                "delta": f"{int(vc.iloc[0]):,} records • {len(vc)} unique",
                "accent": "#7B2CBF",
                "status_dot": "#7B2CBF",
                "spark": [int(v) for v in vc.head(8)],
            }
        )
    else:
        cards.append(
            {
                "label": "Unique Rows",
                "value": f"{len(df.drop_duplicates()):,}",
                "delta": "Distinct dataset entries",
                "accent": "#7B2CBF",
                "status_dot": "#7B2CBF",
            }
        )

    dt_cols = profile.get("datetime_cols", [])
    s_num = profile.get("secondary_numeric")
    if dt_cols and df[dt_cols[0]].notna().any():
        dt_s = df[dt_cols[0]].dropna()
        span_str = f"{dt_s.min().strftime('%Y-%m-%d')}"
        cards.append(
            {
                "label": f"{dt_cols[0]} Span",
                "value": f"{dt_s.min().year}–{dt_s.max().year}" if dt_s.min().year != dt_s.max().year else span_str,
                "delta": f"{dt_s.min().strftime('%d %b %Y')} → {dt_s.max().strftime('%d %b %Y')}",
                "accent": "#D97706",
                "status_dot": "#D97706",
            }
        )
    elif s_num and s_num in df.columns and df[s_num].notna().any():
        s2 = df[s_num].dropna().astype(float)
        cards.append(
            {
                "label": f"Avg {s_num}",
                "value": _format_num(float(s2.mean())),
                "delta": f"Total: {_format_num(float(s2.sum()))} • Max: {_format_num(float(s2.max()))}",
                "accent": "#D97706",
                "status_dot": "#D97706",
                "spark": [float(v) for v in s2.head(12)],
            }
        )
    else:
        missing_cells = int(df.isna().sum().sum())
        cards.append(
            {
                "label": "Missing Values",
                "value": f"{missing_cells:,}",
                "delta": "Across all dataset cells",
                "accent": "#059669" if missing_cells == 0 else "#D97706",
                "status_dot": "#059669" if missing_cells == 0 else "#D97706",
            }
        )

    return cards


def detect_generic_anomalies(
    df: pd.DataFrame,
    numeric_cols: List[str],
    contamination: float = 0.04,
) -> pd.DataFrame:
    """Detect statistical & IsolationForest outliers across user-selected numeric columns."""
    valid_cols = [c for c in numeric_cols if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
    if len(df) < 8 or not valid_cols:
        return pd.DataFrame()

    feat = df[valid_cols].apply(pd.to_numeric, errors="coerce")
    med = feat.median().fillna(0.0)
    feat = feat.fillna(med)

    if (feat.std() == 0).all():
        return pd.DataFrame()

    z_scores = ((feat - feat.mean()) / feat.std().replace(0.0, 1.0)).abs()
    max_z = z_scores.max(axis=1).round(2)

    iso = IsolationForest(contamination=min(max(contamination, 0.01), 0.25), random_state=42)
    preds = iso.fit_predict(feat)

    flagged = (preds == -1) | (max_z >= 2.2)
    out = df[flagged].copy()
    if out.empty:
        return pd.DataFrame()

    out["Max_ZScore"] = max_z[flagged].values
    return out.sort_values("Max_ZScore", ascending=False).reset_index(drop=True)
