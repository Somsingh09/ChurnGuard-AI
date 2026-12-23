"""
Dataset registry, file parsing (CSV/XLSX), schema auto-detection, validation, and data quality reporting.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
BUNDLED_DATASETS_DIR = ROOT_DIR / "data" / "datasets"
IS_VERCEL = bool(os.environ.get("VERCEL"))
DATASETS_DIR = Path("/tmp/churnguard/datasets") if IS_VERCEL else BUNDLED_DATASETS_DIR
SAMPLE_TELCO_PATH = ROOT_DIR / "data" / "Telco-Customer-Churn.csv"

TARGET_NAME_HINTS = {
    "churn",
    "exited",
    "attrition",
    "left",
    "is_churn",
    "churned",
    "churn_flag",
    "target",
    "cancelled",
    "canceled",
}

ID_NAME_HINTS = {
    "customerid",
    "customer_id",
    "id",
    "clientid",
    "client_id",
    "userid",
    "user_id",
    "accountid",
    "account_id",
    "rownumber",
    "row_number",
    "empid",
    "employee_id",
}

REVENUE_NAME_HINTS = [
    "monthlycharges",
    "monthly_charges",
    "monthly_spend",
    "monthlyspend",
    "monthly_revenue",
    "charges",
    "revenue",
    "balance",
    "estimatedsalary",
    "salary",
    "spend",
    "mrr",
    "amount",
    "totalcharges",
]

POSITIVE_LABELS = {"yes", "y", "true", "t", "1", "1.0", "churn", "churned", "exited", "left"}
NEGATIVE_LABELS = {"no", "n", "false", "f", "0", "0.0", "stayed", "retained", "active"}


def ensure_datasets_dir() -> None:
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    if IS_VERCEL and BUNDLED_DATASETS_DIR.exists():
        for sub in BUNDLED_DATASETS_DIR.iterdir():
            if not sub.is_dir():
                continue
            target = DATASETS_DIR / sub.name
            if not target.exists():
                shutil.copytree(sub, target, dirs_exist_ok=True)


def get_dataset_dir(dataset_id: str) -> Path:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", dataset_id)
    if not safe_id:
        raise ValueError("Invalid dataset_id")
    return DATASETS_DIR / safe_id


def parse_uploaded_file(raw_bytes: bytes, filename: str) -> pd.DataFrame:
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")

    lower = filename.lower()
    try:
        if lower.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(raw_bytes))
        elif lower.endswith(".xlsx") or lower.endswith(".xls"):
            df = pd.read_excel(io.BytesIO(raw_bytes))
        else:
            raise ValueError("Unsupported file format. Please upload a .csv or .xlsx file.")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Could not parse file '{filename}': {exc}") from exc

    if df.empty or len(df) == 0:
        raise ValueError("Uploaded dataset contains 0 rows.")
    if len(df) < 200:
        raise ValueError(
            f"Dataset has only {len(df)} rows. At least 200 rows are required for reliable train/test splitting and evaluation."
        )
    if len(df.columns) < 2:
        raise ValueError("Dataset must contain at least 2 columns (features + target).")

    # Clean column names slightly (strip whitespace)
    df.columns = [str(c).strip() for c in df.columns]
    return df


def _is_numeric_like_series(series: pd.Series) -> bool:
    if pd.api.types.is_bool_dtype(series):
        return False
    if pd.api.types.is_numeric_dtype(series):
        return True
    non_null = series.dropna().astype(str).str.strip()
    non_null = non_null[non_null != ""]
    if len(non_null) == 0:
        return False
    parsed = pd.to_numeric(non_null, errors="coerce")
    return float(parsed.notna().mean()) >= 0.85


def _is_binary_series(series: pd.Series) -> bool:
    non_null = series.dropna()
    if len(non_null) == 0:
        return False
    return int(non_null.nunique()) == 2


def map_binary_target(series: pd.Series) -> tuple[pd.Series, dict[str, Any]]:
    """Map a binary target column to 0/1 and return label mapping metadata."""
    non_null = series.dropna()
    unique_vals = list(non_null.unique())
    if len(unique_vals) != 2:
        raise ValueError(
            f"Target column must have exactly 2 unique non-null values, found {len(unique_vals)}: {unique_vals[:5]}"
        )

    str_vals = [str(v).strip().lower() for v in unique_vals]
    pos_raw = None
    neg_raw = None

    for raw, s in zip(unique_vals, str_vals):
        if s in POSITIVE_LABELS:
            pos_raw = raw
        elif s in NEGATIVE_LABELS:
            neg_raw = raw

    if pos_raw is not None and neg_raw is not None and pos_raw != neg_raw:
        mapping = {neg_raw: 0, pos_raw: 1}
        pos_label = str(pos_raw)
        neg_label = str(neg_raw)
    else:
        # Fallback: treat minority class as positive (1)
        counts = non_null.value_counts()
        neg_raw = counts.index[0]
        pos_raw = counts.index[1]
        mapping = {neg_raw: 0, pos_raw: 1}
        pos_label = str(pos_raw)
        neg_label = str(neg_raw)

    # Map via string-normalized lookup for robustness across int/float/str
    norm_map = {str(k).strip().lower(): v for k, v in mapping.items()}
    mapped = series.apply(
        lambda x: norm_map.get(str(x).strip().lower(), np.nan) if pd.notna(x) else np.nan
    )
    return mapped, {"positive_label": pos_label, "negative_label": neg_label}


def compute_data_quality(df: pd.DataFrame, target_col: str | None = None) -> dict[str, Any]:
    rows, cols = df.shape
    missing_by_col = {}
    for c in df.columns:
        # Count both NaN and blank strings as missing
        na_cnt = int(df[c].isna().sum())
        if df[c].dtype == object:
            blank_cnt = int((df[c].dropna().astype(str).str.strip() == "").sum())
            na_cnt += blank_cnt
        if na_cnt > 0:
            missing_by_col[c] = na_cnt

    total_missing = sum(missing_by_col.values())
    total_cells = max(rows * cols, 1)
    overall_missing_pct = round((total_missing / total_cells) * 100.0, 2)
    duplicates = int(df.duplicated().sum())

    class_balance = None
    if target_col and target_col in df.columns:
        try:
            mapped, label_info = map_binary_target(df[target_col])
            valid = mapped.dropna().astype(int)
            churned = int((valid == 1).sum())
            retained = int((valid == 0).sum())
            total_valid = len(valid)
            class_balance = {
                "positive_label": label_info["positive_label"],
                "negative_label": label_info["negative_label"],
                "churned": churned,
                "retained": retained,
                "churn_rate_pct": round((churned / total_valid) * 100.0, 2) if total_valid else 0.0,
            }
        except ValueError:
            class_balance = None

    return {
        "rows": int(rows),
        "columns": int(cols),
        "missing_values_total": int(total_missing),
        "missing_pct": overall_missing_pct,
        "missing_by_column": missing_by_col,
        "duplicate_rows": duplicates,
        "class_balance": class_balance,
    }


def auto_detect_schema(df: pd.DataFrame) -> dict[str, Any]:
    """Auto-detect target column, ID column, and column types."""
    cols = list(df.columns)

    # 1. Detect target column
    target_col = None
    for c in cols:
        if c.lower() in TARGET_NAME_HINTS and _is_binary_series(df[c]):
            target_col = c
            break
    if target_col is None:
        # Fallback: last binary column
        for c in reversed(cols):
            if _is_binary_series(df[c]):
                target_col = c
                break

    # 2. Detect ID column
    id_col = None
    for c in cols:
        if c == target_col:
            continue
        if c.lower() in ID_NAME_HINTS:
            id_col = c
            break
    if id_col is None:
        for c in cols:
            if c == target_col:
                continue
            if df[c].nunique(dropna=True) == len(df) and df[c].dtype == object:
                id_col = c
                break

    # 3. Detect column types
    column_types: dict[str, str] = {}
    for c in cols:
        if c == target_col:
            column_types[c] = "target"
        elif c == id_col:
            column_types[c] = "id"
        elif _is_numeric_like_series(df[c]):
            # Treat binary 0/1 flags as categorical if <= 2 unique values?
            # Actually, keeping binary 0/1 as categorical makes charts & dropdowns cleaner!
            if df[c].dropna().nunique() <= 2:
                column_types[c] = "categorical"
            else:
                column_types[c] = "numeric"
        else:
            column_types[c] = "categorical"

    quality = compute_data_quality(df, target_col)
    return {
        "target_column": target_col,
        "id_column": id_col,
        "column_types": column_types,
        "quality": quality,
        "columns": cols,
    }


def validate_mapping(df: pd.DataFrame, target_column: str, column_types: dict[str, str]) -> dict[str, Any]:
    if not target_column or target_column not in df.columns:
        raise ValueError("Please select a valid binary target column.")

    target_missing_pct = float(df[target_column].isna().mean() * 100.0)
    if target_missing_pct > 20.0:
        raise ValueError(
            f"Target column '{target_column}' has {target_missing_pct:.1f}% missing values (max 20% allowed)."
        )

    quality = compute_data_quality(df, target_column)
    if quality["missing_pct"] > 60.0:
        raise ValueError(
            f"Dataset has {quality['missing_pct']:.1f}% missing values overall (max 60% allowed)."
        )

    # Validate binary target
    mapped_target, label_info = map_binary_target(df[target_column])
    valid_count = int(mapped_target.notna().sum())
    if valid_count < 200:
        raise ValueError(f"Only {valid_count} valid rows remain after removing missing targets (need >= 200).")

    active_features = [
        c for c, t in column_types.items() if c in df.columns and t in {"numeric", "categorical"} and c != target_column
    ]
    if len(active_features) == 0:
        raise ValueError("At least one numeric or categorical feature column is required.")

    return {
        "quality": quality,
        "label_info": label_info,
        "active_features": active_features,
    }


def build_feature_schema(
    df: pd.DataFrame,
    dataset_id: str,
    name: str,
    target_column: str,
    id_column: str | None,
    column_types: dict[str, str],
) -> dict[str, Any]:
    validation = validate_mapping(df, target_column, column_types)
    features_meta: list[dict[str, Any]] = []
    numeric_cols: list[str] = []
    categorical_cols: list[str] = []

    for col in df.columns:
        ctype = column_types.get(col, "drop")
        if col == target_column or col == id_column or ctype not in {"numeric", "categorical"}:
            continue

        if ctype == "numeric":
            s = pd.to_numeric(df[col], errors="coerce").dropna()
            if s.empty:
                continue
            min_v = float(s.min())
            max_v = float(s.max())
            med_v = float(s.median())
            is_int = bool(np.all(np.isclose(s, np.round(s))))
            step = 1.0 if is_int else round(max((max_v - min_v) / 100.0, 0.01), 2)
            numeric_cols.append(col)
            features_meta.append(
                {
                    "name": col,
                    "kind": "numeric",
                    "min": round(min_v, 2),
                    "max": round(max_v, 2),
                    "default": int(round(med_v)) if is_int else round(med_v, 2),
                    "step": step,
                    "is_int": is_int,
                }
            )
        else:
            s = df[col].dropna().astype(str).str.strip()
            s = s[s != ""]
            if s.empty:
                continue
            counts = s.value_counts()
            unique_vals = counts.index.tolist()[:50]
            mode_val = str(counts.index[0])
            categorical_cols.append(col)
            features_meta.append(
                {
                    "name": col,
                    "kind": "categorical",
                    "unique_values": unique_vals,
                    "default": mode_val,
                }
            )

    # Detect best revenue/charge column for KPIs
    revenue_col = None
    lower_num = {c.lower(): c for c in numeric_cols}
    for hint in REVENUE_NAME_HINTS:
        if hint in lower_num:
            revenue_col = lower_num[hint]
            break
    if revenue_col is None and numeric_cols:
        # Pick numeric column with largest median > 10
        candidates = [
            (f["name"], f["default"])
            for f in features_meta
            if f["kind"] == "numeric" and f["default"] > 10
        ]
        if candidates:
            revenue_col = candidates[0][0]
        else:
            revenue_col = numeric_cols[0]

    schema = {
        "dataset_id": dataset_id,
        "name": name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "target_column": target_column,
        "id_column": id_column,
        "positive_label": validation["label_info"]["positive_label"],
        "negative_label": validation["label_info"]["negative_label"],
        "column_types": column_types,
        "numeric_features": numeric_cols,
        "categorical_features": categorical_cols,
        "all_features": numeric_cols + categorical_cols,
        "features": features_meta,
        "revenue_column": revenue_col,
        "quality": validation["quality"],
    }
    return schema


def save_dataset_files(dataset_id: str, df: pd.DataFrame, schema: dict[str, Any]) -> Path:
    ensure_datasets_dir()
    ds_dir = get_dataset_dir(dataset_id)
    ds_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(ds_dir / "raw.csv", index=False)
    (ds_dir / "schema.json").write_text(json.dumps(schema, indent=2), encoding="utf-8")
    return ds_dir


def load_schema(dataset_id: str) -> dict[str, Any]:
    path = get_dataset_dir(dataset_id) / "schema.json"
    if not path.exists():
        raise FileNotFoundError(f"Dataset '{dataset_id}' not found.")
    return json.loads(path.read_text(encoding="utf-8"))


def load_raw_dataframe(dataset_id: str) -> pd.DataFrame:
    path = get_dataset_dir(dataset_id) / "raw.csv"
    if not path.exists():
        raise FileNotFoundError(f"Dataset CSV for '{dataset_id}' not found.")
    return pd.read_csv(path)


def list_datasets() -> list[dict[str, Any]]:
    ensure_datasets_dir()
    items = []
    for sub in DATASETS_DIR.iterdir():
        if not sub.is_dir():
            continue
        schema_path = sub / "schema.json"
        if not schema_path.exists():
            continue
        try:
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            metrics_path = sub / "metrics.json"
            best_model = None
            best_auc = None
            trained = metrics_path.exists() and (sub / "model.joblib").exists()
            if trained:
                m = json.loads(metrics_path.read_text(encoding="utf-8"))
                best_model = m.get("best_model")
                best_auc = m.get("models", {}).get(best_model, {}).get("roc_auc")
            items.append(
                {
                    "dataset_id": schema["dataset_id"],
                    "name": schema["name"],
                    "rows": schema["quality"]["rows"],
                    "columns": schema["quality"]["columns"],
                    "churn_rate_pct": (schema["quality"].get("class_balance") or {}).get("churn_rate_pct"),
                    "trained": trained,
                    "best_model": best_model,
                    "best_roc_auc": best_auc,
                    "created_at": schema.get("created_at"),
                }
            )
        except Exception:
            continue
    items.sort(key=lambda x: x.get("created_at") or "", reverse=True)
    return items


def generate_dataset_id(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", name.lower()).strip("_")[:24] or "dataset"
    return f"{slug}_{uuid.uuid4().hex[:6]}"


def ensure_sample_telco_registered() -> str:
    """Register the built-in IBM Telco sample dataset if not already present."""
    dataset_id = "telco_sample"
    ds_dir = get_dataset_dir(dataset_id)
    if (ds_dir / "schema.json").exists() and (ds_dir / "raw.csv").exists():
        return dataset_id

    if not SAMPLE_TELCO_PATH.exists():
        from data.download_data import download_dataset

        download_dataset()

    df = pd.read_csv(SAMPLE_TELCO_PATH)
    detected = auto_detect_schema(df)
    schema = build_feature_schema(
        df=df,
        dataset_id=dataset_id,
        name="IBM Telco Customer Churn (Sample)",
        target_column=detected["target_column"],
        id_column=detected["id_column"],
        column_types=detected["column_types"],
    )
    save_dataset_files(dataset_id, df, schema)
    return dataset_id
