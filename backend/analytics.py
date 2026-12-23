"""
Dynamic, zero-hardcode analytics engine for any uploaded churn dataset.
"""
from __future__ import annotations

import json
from typing import Any

import joblib
import numpy as np
import pandas as pd

from backend.dataset_manager import (
    get_dataset_dir,
    load_raw_dataframe,
    load_schema,
    map_binary_target,
)

MAX_CHART_ROWS = 100_000


def _load_model_if_exists(dataset_id: str):
    model_path = get_dataset_dir(dataset_id) / "model.joblib"
    if model_path.exists():
        return joblib.load(model_path)
    return None


def _prepare_clean_analytics_df(dataset_id: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    schema = load_schema(dataset_id)
    df = load_raw_dataframe(dataset_id).copy()

    target_col = schema["target_column"]
    y_mapped, _ = map_binary_target(df[target_col])
    df["_churn_flag"] = y_mapped
    df = df.dropna(subset=["_churn_flag"]).reset_index(drop=True)
    df["_churn_flag"] = df["_churn_flag"].astype(int)

    for col in schema["numeric_features"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    for col in schema["categorical_features"]:
        df[col] = df[col].apply(
            lambda v: str(v).strip() if pd.notna(v) and str(v).strip() != "" else "Missing"
        )

    return df, schema


def _apply_filters(
    df: pd.DataFrame,
    schema: dict[str, Any],
    cat_filters: dict[str, str] | None,
    num_filters: dict[str, dict[str, float]] | None,
) -> pd.DataFrame:
    filtered = df
    if cat_filters:
        for col, val in cat_filters.items():
            if col in schema["categorical_features"] and val and val != "All":
                filtered = filtered[filtered[col] == str(val)]

    if num_filters:
        for col, bounds in num_filters.items():
            if col in schema["numeric_features"] and isinstance(bounds, dict):
                if bounds.get("min") is not None:
                    filtered = filtered[filtered[col] >= float(bounds["min"])]
                if bounds.get("max") is not None:
                    filtered = filtered[filtered[col] <= float(bounds["max"])]
    return filtered


def _compute_categorical_chart(df: pd.DataFrame, col: str, min_count: int = 5) -> dict[str, Any] | None:
    counts = df[col].value_counts()
    valid_vals = counts[counts >= min_count].index.tolist()
    if len(valid_vals) < 2:
        return None

    sub = df[df[col].isin(valid_vals[:12])]
    grouped = (
        sub.groupby(col, observed=False)["_churn_flag"]
        .agg(total="count", churned="sum")
        .reset_index()
    )
    items = []
    for _, r in grouped.iterrows():
        tot = int(r["total"])
        ch = int(r["churned"])
        ret = tot - ch
        items.append(
            {
                "name": str(r[col]),
                "total": tot,
                "churned": ch,
                "retained": ret,
                "churn_rate": round((ch / tot) * 100.0, 1) if tot else 0.0,
            }
        )
    items.sort(key=lambda x: x["churn_rate"], reverse=True)
    return {"column": col, "items": items}


def _compute_numeric_binned_chart(df: pd.DataFrame, col: str) -> dict[str, Any] | None:
    s = df[col].dropna()
    if s.nunique() < 4:
        return None
    try:
        bins = pd.qcut(df[col], q=5, duplicates="drop")
    except Exception:
        return None

    temp = df[[col, "_churn_flag"]].copy()
    temp["_bin"] = bins.astype(str)
    temp = temp.dropna(subset=[col])
    grouped = (
        temp.groupby("_bin", observed=False)["_churn_flag"]
        .agg(total="count", churned="sum")
        .reset_index()
    )
    # Sort by bin lower bound
    def _bin_sort_key(label: str) -> float:
        try:
            return float(label.split(",")[0].lstrip("([ "))
        except Exception:
            return 0.0

    items = []
    for _, r in grouped.iterrows():
        tot = int(r["total"])
        if tot < 5:
            continue
        ch = int(r["churned"])
        ret = tot - ch
        items.append(
            {
                "name": str(r["_bin"]),
                "total": tot,
                "churned": ch,
                "retained": ret,
                "churn_rate": round((ch / tot) * 100.0, 1) if tot else 0.0,
                "_sort": _bin_sort_key(str(r["_bin"])),
            }
        )
    items.sort(key=lambda x: x["_sort"])
    for it in items:
        it.pop("_sort", None)
    if len(items) < 2:
        return None
    return {"column": col, "items": items}


def _compute_distribution(df: pd.DataFrame, col: str) -> dict[str, Any] | None:
    s = df[col].dropna()
    if len(s) < 20 or s.nunique() < 4:
        return None
    edges = np.linspace(float(s.min()), float(s.max()), 9)
    rows = []
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        if i == len(edges) - 2:
            mask = (df[col] >= lo) & (df[col] <= hi)
        else:
            mask = (df[col] >= lo) & (df[col] < hi)
        ch = int(np.sum(mask & (df["_churn_flag"] == 1)))
        ret = int(np.sum(mask & (df["_churn_flag"] == 0)))
        rows.append(
            {
                "range": f"{lo:.1f}–{hi:.1f}",
                "retained": ret,
                "churned": ch,
            }
        )
    return {"column": col, "bins": rows}


def _compute_correlation_heatmap(df: pd.DataFrame, numeric_cols: list[str]) -> dict[str, Any]:
    cols = [c for c in numeric_cols if df[c].nunique(dropna=True) > 1][:8]
    if not cols:
        return {"columns": [], "matrix": []}
    corr_df = df[cols + ["_churn_flag"]].rename(columns={"_churn_flag": "Target (Churn)"}).corr()
    corr_cols = list(corr_df.columns)
    matrix = []
    for r_name in corr_cols:
        row_vals = []
        for c_name in corr_cols:
            val = corr_df.loc[r_name, c_name]
            row_vals.append(round(float(val), 2) if pd.notna(val) else 0.0)
        matrix.append({"row": r_name, "values": row_vals})
    return {"columns": corr_cols, "matrix": matrix}


def _generate_insights(
    df: pd.DataFrame,
    schema: dict[str, Any],
    baseline_rate: float,
    cat_charts: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Return top churn-driving categories and plain-English insights."""
    top_drivers = []
    insights: list[str] = []

    for chart in cat_charts:
        col = chart["column"]
        items = [it for it in chart["items"] if it["total"] >= 15]
        if len(items) < 2:
            continue
        highest = items[0]
        lowest = items[-1]
        for it in items:
            lift = round(it["churn_rate"] / baseline_rate, 2) if baseline_rate > 0 else 1.0
            top_drivers.append(
                {
                    "column": col,
                    "category": it["name"],
                    "churn_rate": it["churn_rate"],
                    "total": it["total"],
                    "churned": it["churned"],
                    "lift": lift,
                }
            )
        if lowest["churn_rate"] > 0 and highest["churn_rate"] > lowest["churn_rate"]:
            ratio = highest["churn_rate"] / lowest["churn_rate"]
            if ratio >= 1.3:
                insights.append(
                    f"Customers with {col} = '{highest['name']}' churn {ratio:.1f}x more than "
                    f"'{lowest['name']}' ({highest['churn_rate']}% vs {lowest['churn_rate']}%, n={highest['total']:,})."
                )

    # Numeric median comparison insight
    for col in schema["numeric_features"][:3]:
        ch_med = df[df["_churn_flag"] == 1][col].median()
        ret_med = df[df["_churn_flag"] == 0][col].median()
        if pd.notna(ch_med) and pd.notna(ret_med) and ret_med != 0:
            diff_pct = abs(ch_med - ret_med) / abs(ret_med) * 100.0
            if diff_pct >= 15.0:
                direction = "higher" if ch_med > ret_med else "lower"
                insights.append(
                    f"Churned customers have {direction} median {col} ({ch_med:,.1f}) compared to retained customers ({ret_med:,.1f})."
                )

    top_drivers.sort(key=lambda x: (x["lift"], x["churned"]), reverse=True)
    if not insights:
        insights.append(
            f"Overall dataset churn rate is {baseline_rate:.1f}% across {len(df):,} customers."
        )
    return top_drivers[:8], insights[:6]


def compute_dashboard_analytics(
    dataset_id: str,
    cat_filters: dict[str, str] | None = None,
    num_filters: dict[str, dict[str, float]] | None = None,
    high_threshold: float = 60.0,
) -> dict[str, Any]:
    has_filters = bool(
        (cat_filters and any(v and v != "All" for v in cat_filters.values()))
        or (num_filters and len(num_filters) > 0)
    )
    cache_path = get_dataset_dir(dataset_id) / "analytics_cache.json"
    if not has_filters and high_threshold == 60.0 and cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))

    df_full, schema = _prepare_clean_analytics_df(dataset_id)
    df = _apply_filters(df_full, schema, cat_filters, num_filters)

    total = int(len(df))
    churned = int(df["_churn_flag"].sum()) if total else 0
    retained = total - churned
    churn_rate = round((churned / total) * 100.0, 1) if total else 0.0

    rev_col = schema.get("revenue_column")
    avg_revenue = (
        round(float(df[rev_col].mean()), 2)
        if rev_col and rev_col in df.columns and total > 0 and df[rev_col].notna().any()
        else 0.0
    )

    # Sample if > 100k rows for chart & model scoring speed
    sampled = False
    if total > MAX_CHART_ROWS:
        df_chart = df.sample(n=MAX_CHART_ROWS, random_state=42)
        sampled = True
        scale_factor = total / MAX_CHART_ROWS
    else:
        df_chart = df
        scale_factor = 1.0

    revenue_at_risk = 0.0
    high_risk_predicted_count = 0
    model = _load_model_if_exists(dataset_id)
    if model is not None and len(df_chart) > 0:
        features = schema["all_features"]
        X_score = df_chart[features].copy()
        for col in schema["categorical_features"]:
            X_score[col] = X_score[col].replace("Missing", np.nan)
        probs = model.predict_proba(X_score)[:, 1] * 100.0
        high_mask = probs > high_threshold
        high_risk_predicted_count = int(round(np.sum(high_mask) * scale_factor))
        if rev_col and rev_col in df_chart.columns:
            rev_vals = df_chart.loc[high_mask, rev_col].fillna(0.0)
            revenue_at_risk = round(float(rev_vals.sum()) * scale_factor, 2)

    # Categorical charts (up to 6 columns with 2..15 unique values)
    cat_charts = []
    for col in schema["categorical_features"]:
        if 2 <= df_full[col].nunique() <= 15:
            chart = _compute_categorical_chart(df_chart, col)
            if chart:
                cat_charts.append(chart)
        if len(cat_charts) >= 6:
            break

    # Numeric binned charts (up to 4 columns)
    num_charts = []
    for col in schema["numeric_features"]:
        chart = _compute_numeric_binned_chart(df_chart, col)
        if chart:
            num_charts.append(chart)
        if len(num_charts) >= 4:
            break

    # Numeric distributions (up to 3 columns)
    distributions = []
    for col in schema["numeric_features"][:3]:
        dist = _compute_distribution(df_chart, col)
        if dist:
            distributions.append(dist)

    correlation = _compute_correlation_heatmap(df_chart, schema["numeric_features"])
    top_drivers, insights = _generate_insights(df_chart, schema, churn_rate, cat_charts)

    # Filter options from full dataset
    filter_options = {
        "categorical": {
            col: sorted(df_full[col].unique().tolist())[:25]
            for col in schema["categorical_features"]
            if 2 <= df_full[col].nunique() <= 25
        },
        "numeric": [
            {
                "name": f["name"],
                "min": f["min"],
                "max": f["max"],
                "step": f["step"],
            }
            for f in schema["features"]
            if f["kind"] == "numeric"
        ][:4],
    }

    payload = {
        "dataset_id": dataset_id,
        "dataset_name": schema["name"],
        "revenue_column": rev_col,
        "sampled_for_charts": sampled,
        "kpis": {
            "total_customers": total,
            "churned_customers": churned,
            "retained_customers": retained,
            "churn_rate": churn_rate,
            "avg_revenue": avg_revenue,
            "revenue_at_risk": revenue_at_risk,
            "high_risk_predicted": high_risk_predicted_count,
        },
        "categorical_charts": cat_charts,
        "numeric_binned_charts": num_charts,
        "distributions": distributions,
        "correlation": correlation,
        "top_drivers": top_drivers,
        "insights": insights,
        "filter_options": filter_options,
    }

    if not has_filters and high_threshold == 60.0:
        cache_path.write_text(json.dumps(payload), encoding="utf-8")

    return payload
