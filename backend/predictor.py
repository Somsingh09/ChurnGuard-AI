"""
Dataset-agnostic prediction, explainability, batch scoring, and high-risk service.
"""
from __future__ import annotations

import io
import json
from typing import Any

import joblib
import numpy as np
import pandas as pd

from backend.database import get_high_risk_from_db
from backend.dataset_manager import (
    get_dataset_dir,
    load_raw_dataframe,
    load_schema,
)


def load_dataset_model(dataset_id: str):
    model_path = get_dataset_dir(dataset_id) / "model.joblib"
    if not model_path.exists():
        raise FileNotFoundError(
            f"Trained model not found for dataset '{dataset_id}'. Please train the model first."
        )
    return joblib.load(model_path)


def load_dataset_metrics(dataset_id: str) -> dict[str, Any]:
    metrics_path = get_dataset_dir(dataset_id) / "metrics.json"
    if not metrics_path.exists():
        raise FileNotFoundError(
            f"Metrics not found for dataset '{dataset_id}'. Please train the model first."
        )
    return json.loads(metrics_path.read_text(encoding="utf-8"))


def classify_risk(probability_pct: float, low_thr: float = 30.0, high_thr: float = 60.0) -> str:
    if probability_pct < low_thr:
        return "Low"
    if probability_pct <= high_thr:
        return "Medium"
    return "High"


def _build_default_map(schema: dict[str, Any]) -> dict[str, Any]:
    return {f["name"]: f["default"] for f in schema["features"]}


def _derive_generic_factors(
    row_dict: dict[str, Any],
    schema: dict[str, Any],
    feature_importance: list[dict[str, Any]],
) -> list[str]:
    """Explain prediction using top model-important features and customer's actual values."""
    meta_map = {f["name"]: f for f in schema["features"]}
    factors: list[str] = []

    top_feats = [fi["feature"] for fi in feature_importance[:5]] or schema["all_features"][:5]
    for feat in top_feats:
        val = row_dict.get(feat)
        meta = meta_map.get(feat)
        if not meta or val is None:
            continue
        if meta["kind"] == "numeric":
            try:
                num_val = float(val)
                med = float(meta["default"])
                comp = "above" if num_val > med else ("below" if num_val < med else "at")
                factors.append(f"{feat}: {num_val:,.2f} ({comp} dataset median {med:,.2f})")
            except Exception:
                factors.append(f"{feat}: {val}")
        else:
            factors.append(f"{feat}: {val}")
    return factors[:4] or ["Balanced profile across dataset features"]


def _derive_retention_suggestion(
    risk_level: str,
    top_factors: list[str],
    prob_pct: float,
) -> str:
    if risk_level == "Low":
        return (
            f"Low churn risk ({prob_pct:.1f}%). Maintain engagement with standard loyalty "
            "communications and periodic satisfaction check-ins."
        )
    key_driver = top_factors[0] if top_factors else "primary risk drivers"
    if risk_level == "High":
        return (
            f"Urgent retention outreach recommended ({prob_pct:.1f}% risk). "
            f"Prioritize personalized retention offer or plan review addressing: {key_driver}."
        )
    return (
        f"Proactive retention check-in advised ({prob_pct:.1f}% risk). "
        f"Monitor account activity and offer targeted incentives related to: {key_driver}."
    )


def _format_summary_text(row_dict: dict[str, Any], schema: dict[str, Any]) -> str:
    parts = []
    for f in schema["features"][:3]:
        name = f["name"]
        if name in row_dict:
            parts.append(f"{name}={row_dict[name]}")
    return ", ".join(parts)


def predict_single(
    dataset_id: str,
    customer: dict[str, Any],
    low_threshold: float = 30.0,
    high_threshold: float = 60.0,
) -> dict[str, Any]:
    schema = load_schema(dataset_id)
    pipeline = load_dataset_model(dataset_id)
    metrics = load_dataset_metrics(dataset_id)
    defaults = _build_default_map(schema)

    row: dict[str, Any] = {}
    for col in schema["numeric_features"]:
        raw_val = customer.get(col, defaults.get(col, 0))
        try:
            parsed = float(raw_val) if raw_val not in (None, "") else float(defaults.get(col, 0))
            row[col] = parsed if np.isfinite(parsed) else float(defaults.get(col, 0))
        except (TypeError, ValueError):
            row[col] = float(defaults.get(col, 0))

    for col in schema["categorical_features"]:
        raw_val = customer.get(col, defaults.get(col, ""))
        row[col] = str(raw_val).strip() if raw_val not in (None, "") else str(defaults.get(col, ""))

    df_row = pd.DataFrame([row])[schema["all_features"]]
    prob = float(pipeline.predict_proba(df_row)[0][1])
    prob_pct = round(prob * 100.0, 1)
    churn_label = "Yes" if prob_pct >= 50.0 else "No"
    risk_level = classify_risk(prob_pct, low_threshold, high_threshold)
    top_factors = _derive_generic_factors(row, schema, metrics.get("feature_importance", []))
    retention = _derive_retention_suggestion(risk_level, top_factors, prob_pct)

    id_col = schema.get("id_column")
    cust_id = str(
        customer.get("customer_id")
        or (customer.get(id_col) if id_col else None)
        or customer.get("customerID")
        or "CUST-NEW"
    )
    rev_col = schema.get("revenue_column")
    rev_val = float(row.get(rev_col, 0.0)) if rev_col else 0.0

    return {
        "dataset_id": dataset_id,
        "customer_id": cust_id,
        "churn": churn_label,
        "probability": prob_pct,
        "risk_level": risk_level,
        "top_factors": top_factors,
        "retention_suggestion": retention,
        "summary_text": _format_summary_text(row, schema),
        "revenue_value": rev_val,
        "input_payload": row,
    }


def predict_batch(
    dataset_id: str,
    df_raw: pd.DataFrame,
    low_threshold: float = 30.0,
    high_threshold: float = 60.0,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]], str]:
    if df_raw.empty:
        raise ValueError("Uploaded file is empty.")

    schema = load_schema(dataset_id)
    pipeline = load_dataset_model(dataset_id)
    metrics = load_dataset_metrics(dataset_id)
    defaults = _build_default_map(schema)

    df = df_raw.copy()
    df.columns = [str(c).strip() for c in df.columns]

    expected_features = schema["all_features"]
    id_col = schema.get("id_column")
    target_col = schema.get("target_column")

    missing_cols = [c for c in expected_features if c not in df.columns]
    allowed_non_features = set(expected_features)
    if id_col:
        allowed_non_features.add(id_col)
    if target_col:
        allowed_non_features.add(target_col)
    extra_cols = [c for c in df.columns if c not in allowed_non_features]

    if len(missing_cols) == len(expected_features):
        raise ValueError(
            f"None of the expected feature columns were found. Expected columns like: {expected_features[:6]}"
        )

    if id_col and id_col in df.columns:
        customer_ids = df[id_col].astype(str).tolist()
    elif "customerID" in df.columns:
        customer_ids = df["customerID"].astype(str).tolist()
    else:
        customer_ids = [f"ROW-{i + 1:04d}" for i in range(len(df))]

    for col in missing_cols:
        df[col] = defaults.get(col)

    for col in schema["numeric_features"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(float(defaults.get(col, 0)))

    for col in schema["categorical_features"]:
        df[col] = df[col].apply(
            lambda v: str(v).strip() if pd.notna(v) and str(v).strip() != "" else str(defaults.get(col, ""))
        )

    X = df[expected_features]
    probs = pipeline.predict_proba(X)[:, 1]
    feat_imp = metrics.get("feature_importance", [])
    rev_col = schema.get("revenue_column")

    results: list[dict[str, Any]] = []
    export_rows: list[dict[str, Any]] = []

    for idx, prob in enumerate(probs):
        prob_pct = round(float(prob) * 100.0, 1)
        churn_label = "Yes" if prob_pct >= 50.0 else "No"
        risk_level = classify_risk(prob_pct, low_threshold, high_threshold)
        row_dict = X.iloc[idx].to_dict()
        top_factors = _derive_generic_factors(row_dict, schema, feat_imp)
        retention = _derive_retention_suggestion(risk_level, top_factors, prob_pct)
        cid = customer_ids[idx]
        rev_val = float(row_dict.get(rev_col, 0.0)) if rev_col else 0.0

        rec = {
            "dataset_id": dataset_id,
            "customer_id": cid,
            "churn": churn_label,
            "probability": prob_pct,
            "risk_level": risk_level,
            "top_factors": top_factors,
            "retention_suggestion": retention,
            "summary_text": _format_summary_text(row_dict, schema),
            "revenue_value": rev_val,
            "input_payload": row_dict,
        }
        results.append(rec)

        export_row = {"Customer_ID": cid, **row_dict}
        export_row["Predicted_Churn"] = churn_label
        export_row["Churn_Probability_Pct"] = prob_pct
        export_row["Risk_Level"] = risk_level
        export_row["Top_Factor"] = top_factors[0] if top_factors else ""
        export_row["Retention_Suggestion"] = retention
        export_rows.append(export_row)

    csv_buf = io.StringIO()
    pd.DataFrame(export_rows).to_csv(csv_buf, index=False)

    total = len(results)
    churn_count = sum(1 for r in results if r["churn"] == "Yes")
    high_cnt = sum(1 for r in results if r["risk_level"] == "High")
    med_cnt = sum(1 for r in results if r["risk_level"] == "Medium")
    low_cnt = sum(1 for r in results if r["risk_level"] == "Low")
    avg_prob = round(sum(r["probability"] for r in results) / total, 1) if total else 0.0

    summary = {
        "total": total,
        "churn_count": churn_count,
        "retained_count": total - churn_count,
        "churn_rate": round((churn_count / total) * 100.0, 1) if total else 0.0,
        "high_risk_count": high_cnt,
        "medium_risk_count": med_cnt,
        "low_risk_count": low_cnt,
        "avg_probability": avg_prob,
    }
    schema_report = {
        "missing_columns": missing_cols,
        "extra_columns": extra_cols,
    }
    return summary, schema_report, results, csv_buf.getvalue()


def get_high_risk_customers(
    dataset_id: str,
    include_dataset: bool = True,
    high_threshold: float = 60.0,
    limit: int = 100,
) -> list[dict[str, Any]]:
    schema = load_schema(dataset_id)
    db_rows = get_high_risk_from_db(dataset_id=dataset_id, limit=limit)
    formatted_db = [
        {
            "customer_id": r["customer_id"],
            "summary_text": r.get("summary_text") or "",
            "revenue_value": round(float(r.get("revenue_value") or 0.0), 2),
            "churn_probability": r["churn_probability"],
            "risk_level": r["risk_level"],
            "top_factors": r["top_factors"],
            "retention_suggestion": r["retention_suggestion"],
            "source": r["source"],
            "created_at": r["created_at"],
        }
        for r in db_rows
    ]

    if not include_dataset:
        return formatted_db[:limit]

    pipeline = load_dataset_model(dataset_id)
    metrics = load_dataset_metrics(dataset_id)
    df = load_raw_dataframe(dataset_id)
    if len(df) > 25_000:
        df = df.sample(n=25_000, random_state=42).reset_index(drop=True)

    for col in schema["numeric_features"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    for col in schema["categorical_features"]:
        df[col] = df[col].apply(
            lambda v: str(v).strip() if pd.notna(v) and str(v).strip() != "" else np.nan
        )

    probs = pipeline.predict_proba(df[schema["all_features"]])[:, 1] * 100.0
    df["_prob"] = np.round(probs, 1)
    high_df = df[df["_prob"] > high_threshold].sort_values("_prob", ascending=False).head(limit)

    id_col = schema.get("id_column")
    rev_col = schema.get("revenue_column")
    feat_imp = metrics.get("feature_importance", [])
    seen_ids = {r["customer_id"] for r in formatted_db}

    combined = list(formatted_db[:limit])
    for idx, row in high_df.iterrows():
        if len(combined) >= limit:
            break
        cid = str(row[id_col]) if id_col and id_col in high_df.columns else f"DS-{idx + 1}"
        if cid in seen_ids:
            continue
        row_dict = {c: (None if pd.isna(row[c]) else row[c]) for c in schema["all_features"]}
        prob_pct = float(row["_prob"])
        top_factors = _derive_generic_factors(row_dict, schema, feat_imp)
        rev_val = round(float(row[rev_col]), 2) if rev_col and pd.notna(row[rev_col]) else 0.0
        combined.append(
            {
                "customer_id": cid,
                "summary_text": _format_summary_text(row_dict, schema),
                "revenue_value": rev_val,
                "churn_probability": prob_pct,
                "risk_level": "High",
                "top_factors": top_factors,
                "retention_suggestion": _derive_retention_suggestion("High", top_factors, prob_pct),
                "source": "dataset",
            }
        )

    return combined
