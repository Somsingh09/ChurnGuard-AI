"""
Generic ML training pipeline for any uploaded churn dataset.
Supports background progress tracking, 4 classifiers, calibration, gains/lift,
PR curves, threshold trade-offs, and permutation feature importance.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.class_weight import compute_sample_weight

from backend.dataset_manager import (
    get_dataset_dir,
    load_raw_dataframe,
    load_schema,
    map_binary_target,
)

# In-memory training progress registry keyed by dataset_id
TRAINING_JOBS: dict[str, dict[str, Any]] = {}


def set_job_status(
    dataset_id: str,
    status: str,
    progress: int,
    step: str,
    message: str,
    error: str | None = None,
) -> None:
    TRAINING_JOBS[dataset_id] = {
        "dataset_id": dataset_id,
        "status": status,
        "progress": progress,
        "step": step,
        "message": message,
        "error": error,
    }


def get_job_status(dataset_id: str) -> dict[str, Any]:
    if dataset_id in TRAINING_JOBS:
        return TRAINING_JOBS[dataset_id]
    ds_dir = get_dataset_dir(dataset_id)
    if (ds_dir / "model.joblib").exists() and (ds_dir / "metrics.json").exists():
        return {
            "dataset_id": dataset_id,
            "status": "completed",
            "progress": 100,
            "step": "Completed",
            "message": "Model is trained and ready.",
            "error": None,
        }
    return {
        "dataset_id": dataset_id,
        "status": "idle",
        "progress": 0,
        "step": "Idle",
        "message": "Training has not started yet.",
        "error": None,
    }


def _downsample_xy(x_arr: np.ndarray, y_arr: np.ndarray, x_key: str, y_key: str, max_pts: int = 60) -> list[dict]:
    if len(x_arr) <= max_pts:
        indices = np.arange(len(x_arr))
    else:
        indices = np.linspace(0, len(x_arr) - 1, max_pts, dtype=int)
    return [
        {x_key: round(float(x_arr[i]), 4), y_key: round(float(y_arr[i]), 4)}
        for i in indices
    ]


def _compute_threshold_tradeoffs(y_true: np.ndarray, y_prob: np.ndarray) -> list[dict]:
    rows = []
    for thr in np.round(np.arange(0.10, 0.91, 0.05), 2):
        y_pred = (y_prob >= thr).astype(int)
        cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
        tn, fp, fn, tp = [int(v) for v in cm.ravel()]
        rows.append(
            {
                "threshold": int(round(thr * 100)),
                "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
                "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
                "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
                "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
                "tn": tn,
                "fp": fp,
                "fn": fn,
                "tp": tp,
            }
        )
    return rows


def _compute_prob_histogram(y_true: np.ndarray, y_prob: np.ndarray) -> list[dict]:
    bins = np.linspace(0, 1, 11)
    hist_rows = []
    for i in range(10):
        low, high = bins[i], bins[i + 1]
        if i == 9:
            mask = (y_prob >= low) & (y_prob <= high)
        else:
            mask = (y_prob >= low) & (y_prob < high)
        retained = int(np.sum(mask & (y_true == 0)))
        churned = int(np.sum(mask & (y_true == 1)))
        hist_rows.append(
            {
                "bin": f"{int(low * 100)}–{int(high * 100)}%",
                "retained": retained,
                "churned": churned,
                "total": retained + churned,
            }
        )
    return hist_rows


def _compute_cumulative_gains(y_true: np.ndarray, y_prob: np.ndarray) -> list[dict]:
    order = np.argsort(-y_prob)
    y_sorted = y_true[order]
    total_pos = max(int(np.sum(y_sorted)), 1)
    n = len(y_sorted)

    points = [{"pct_customers": 0, "model_gain": 0.0, "random_gain": 0.0, "lift": 1.0}]
    for decile in range(10, 101, 10):
        cutoff = max(1, int(round((decile / 100.0) * n)))
        captured = int(np.sum(y_sorted[:cutoff]))
        gain_pct = round((captured / total_pos) * 100.0, 2)
        lift = round((gain_pct / decile), 2) if decile > 0 else 1.0
        points.append(
            {
                "pct_customers": decile,
                "model_gain": gain_pct,
                "random_gain": float(decile),
                "lift": lift,
            }
        )
    return points


def _compute_calibration(y_true: np.ndarray, y_prob: np.ndarray) -> list[dict]:
    prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=8, strategy="uniform")
    return [
        {
            "mean_predicted": round(float(mp) * 100.0, 1),
            "fraction_positive": round(float(fp) * 100.0, 1),
            "perfect": round(float(mp) * 100.0, 1),
        }
        for mp, fp in zip(prob_pred, prob_true)
    ]


def _build_preprocessor(numeric_cols: list[str], categorical_cols: list[str]) -> ColumnTransformer:
    transformers = []
    if numeric_cols:
        transformers.append(
            (
                "num",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="median")),
                        ("scaler", StandardScaler()),
                    ]
                ),
                numeric_cols,
            )
        )
    if categorical_cols:
        transformers.append(
            (
                "cat",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        (
                            "onehot",
                            OneHotEncoder(
                                handle_unknown="ignore",
                                sparse_output=False,
                                max_categories=30,
                            ),
                        ),
                    ]
                ),
                categorical_cols,
            )
        )
    return ColumnTransformer(transformers=transformers)


def clean_dataset_for_training(df: pd.DataFrame, schema: dict[str, Any]) -> tuple[pd.DataFrame, pd.Series, dict]:
    target_col = schema["target_column"]
    numeric_cols = schema["numeric_features"]
    categorical_cols = schema["categorical_features"]
    all_features = numeric_cols + categorical_cols

    work = df.copy()
    raw_rows = len(work)

    # Map binary target
    y_mapped, _ = map_binary_target(work[target_col])
    work["_target"] = y_mapped
    work = work.dropna(subset=["_target"]).reset_index(drop=True)
    work["_target"] = work["_target"].astype(int)

    # Convert numeric-as-text columns
    for col in numeric_cols:
        work[col] = pd.to_numeric(work[col], errors="coerce")

    # Normalize categorical strings
    for col in categorical_cols:
        work[col] = work[col].apply(
            lambda v: str(v).strip() if pd.notna(v) and str(v).strip() != "" else np.nan
        )

    # Drop exact duplicates across feature + target
    before_dedup = len(work)
    work = work.drop_duplicates(subset=all_features + ["_target"]).reset_index(drop=True)
    duplicates_removed = before_dedup - len(work)

    X = work[all_features]
    y = work["_target"]

    stats = {
        "raw_rows": int(raw_rows),
        "cleaned_rows": int(len(work)),
        "duplicates_removed": int(duplicates_removed),
        "churn_rate_pct": round(float(y.mean() * 100.0), 2),
    }
    return X, y, stats


def train_dataset(dataset_id: str) -> dict[str, Any]:
    """Train 4 classifiers on the given dataset_id, evaluate, and save artifacts."""
    try:
        set_job_status(dataset_id, "running", 10, "Cleaning Data", "Loading and cleaning dataset...")
        ds_dir = get_dataset_dir(dataset_id)
        schema = load_schema(dataset_id)
        df_raw = load_raw_dataframe(dataset_id)

        X, y, cleaning_stats = clean_dataset_for_training(df_raw, schema)
        numeric_cols = schema["numeric_features"]
        categorical_cols = schema["categorical_features"]

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, stratify=y, random_state=42
        )

        cv_folds = 3 if len(X_train) < 1500 else 5
        cv = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=42)

        n_jobs = 1 if os.environ.get("VERCEL") else -1

        model_specs = [
            (
                "Logistic Regression",
                25,
                LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42),
                {"classifier__C": [0.1, 1.0, 10.0]},
                False,
            ),
            (
                "Decision Tree",
                45,
                DecisionTreeClassifier(class_weight="balanced", random_state=42),
                {"classifier__max_depth": [4, 6, 8, 10], "classifier__min_samples_leaf": [5, 10, 20]},
                False,
            ),
            (
                "Random Forest",
                65,
                RandomForestClassifier(class_weight="balanced", random_state=42, n_jobs=n_jobs),
                {
                    "classifier__n_estimators": [100, 150],
                    "classifier__max_depth": [6, 10, 14],
                    "classifier__min_samples_leaf": [2, 5],
                },
                False,
            ),
            (
                "Gradient Boosting",
                80,
                GradientBoostingClassifier(random_state=42),
                {
                    "classifier__n_estimators": [80, 120],
                    "classifier__max_depth": [3, 4],
                    "classifier__learning_rate": [0.05, 0.1],
                },
                True,
            ),
        ]

        results: dict[str, Any] = {}
        best_model_name = None
        best_pipeline = None
        best_score = (-1.0, -1.0)
        best_y_prob = None

        sample_weights = compute_sample_weight("balanced", y_train)

        for name, pct, estimator, param_grid, needs_sample_weight in model_specs:
            set_job_status(dataset_id, "running", pct, f"Training {name}", f"Running {cv_folds}-fold GridSearchCV for {name}...")
            pipe = Pipeline(
                steps=[
                    ("preprocessor", _build_preprocessor(numeric_cols, categorical_cols)),
                    ("classifier", estimator),
                ]
            )
            grid = GridSearchCV(pipe, param_grid=param_grid, cv=cv, scoring="roc_auc", n_jobs=n_jobs)
            if needs_sample_weight:
                grid.fit(X_train, y_train, classifier__sample_weight=sample_weights)
            else:
                grid.fit(X_train, y_train)

            best_est: Pipeline = grid.best_estimator_
            y_pred = best_est.predict(X_test)
            y_prob = best_est.predict_proba(X_test)[:, 1]

            fpr, tpr, _ = roc_curve(y_test, y_prob)
            prec_arr, rec_arr, _ = precision_recall_curve(y_test, y_prob)
            roc_auc = float(roc_auc_score(y_test, y_prob))
            pr_auc = float(average_precision_score(y_test, y_prob))
            f1 = float(f1_score(y_test, y_pred, zero_division=0))

            results[name] = {
                "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
                "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
                "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
                "f1_score": round(f1, 4),
                "roc_auc": round(roc_auc, 4),
                "pr_auc": round(pr_auc, 4),
                "cv_roc_auc": round(float(grid.best_score_), 4),
                "best_params": {k.replace("classifier__", ""): v for k, v in grid.best_params_.items()},
                "confusion_matrix": confusion_matrix(y_test, y_pred, labels=[0, 1]).tolist(),
                "roc_curve": _downsample_xy(fpr, tpr, "fpr", "tpr"),
                "pr_curve": _downsample_xy(rec_arr[::-1], prec_arr[::-1], "recall", "precision"),
            }

            if (roc_auc, f1) > best_score:
                best_score = (roc_auc, f1)
                best_model_name = name
                best_pipeline = best_est
                best_y_prob = y_prob

        set_job_status(
            dataset_id,
            "running",
            92,
            "Computing Feature Importance & Curves",
            "Running permutation importance and calibration diagnostics...",
        )

        # Permutation importance on up to 2000 test rows
        if len(X_test) > 2000:
            X_imp = X_test.iloc[:2000]
            y_imp = y_test.iloc[:2000]
        else:
            X_imp = X_test
            y_imp = y_test

        perm = permutation_importance(
            best_pipeline,
            X_imp,
            y_imp,
            n_repeats=5,
            scoring="roc_auc",
            random_state=42,
            n_jobs=n_jobs,
        )
        raw_imp = np.maximum(perm.importances_mean, 0.0)
        total_imp = float(np.sum(raw_imp)) or 1.0
        feature_importance = sorted(
            [
                {
                    "feature": col,
                    "importance": round(float(val), 5),
                    "importance_pct": round(float(val / total_imp) * 100.0, 2),
                }
                for col, val in zip(X.columns, raw_imp)
            ],
            key=lambda d: d["importance"],
            reverse=True,
        )

        y_test_arr = y_test.to_numpy()
        payload = {
            "dataset_id": dataset_id,
            "dataset_name": schema["name"],
            "best_model": best_model_name,
            "dataset_stats": cleaning_stats,
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "cv_folds": cv_folds,
            "models": results,
            "feature_importance": feature_importance,
            "threshold_tradeoffs": _compute_threshold_tradeoffs(y_test_arr, best_y_prob),
            "probability_histogram": _compute_prob_histogram(y_test_arr, best_y_prob),
            "cumulative_gains": _compute_cumulative_gains(y_test_arr, best_y_prob),
            "calibration_curve": _compute_calibration(y_test_arr, best_y_prob),
        }

        joblib.dump(best_pipeline, ds_dir / "model.joblib")
        (ds_dir / "metrics.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

        # Invalidate analytics cache if present
        cache_path = ds_dir / "analytics_cache.json"
        if cache_path.exists():
            cache_path.unlink()

        set_job_status(
            dataset_id,
            "completed",
            100,
            "Completed",
            f"Training complete. Best model: {best_model_name} (ROC-AUC {best_score[0]:.4f}).",
        )
        return payload
    except Exception as exc:
        set_job_status(
            dataset_id,
            "failed",
            0,
            "Failed",
            "Training failed.",
            error=str(exc),
        )
        raise
