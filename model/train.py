"""
Train and evaluate Customer Churn Prediction models on the IBM Telco dataset.
Saves the best scikit-learn Pipeline to model/churn_model.joblib and metrics to model/metrics.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GridSearchCV, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT_DIR / "data" / "Telco-Customer-Churn.csv"
MODEL_DIR = Path(__file__).resolve().parent
MODEL_PATH = MODEL_DIR / "churn_model.joblib"
METRICS_PATH = MODEL_DIR / "metrics.json"

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

NUMERIC_FEATURES = ["SeniorCitizen", "tenure", "MonthlyCharges", "TotalCharges"]
CATEGORICAL_FEATURES = [
    "gender",
    "Partner",
    "Dependents",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
]
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def load_and_clean_data(csv_path: Path = DATA_FILE) -> tuple[pd.DataFrame, dict]:
    """Load dataset, drop customerID, fix blank TotalCharges, and remove duplicates."""
    if not csv_path.exists():
        from data.download_data import download_dataset

        download_dataset()

    df = pd.read_csv(csv_path)
    raw_rows = int(len(df))

    if "customerID" in df.columns:
        df = df.drop(columns=["customerID"])

    # Convert TotalCharges from string/blank to numeric
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
    blank_total_charges = int(df["TotalCharges"].isna().sum())

    # Remove exact duplicate rows
    before_dedup = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    duplicates_removed = int(before_dedup - len(df))

    # Encode target
    df["Churn"] = df["Churn"].map({"Yes": 1, "No": 0})
    df = df.dropna(subset=["Churn"]).reset_index(drop=True)
    df["Churn"] = df["Churn"].astype(int)

    cleaning_stats = {
        "raw_rows": raw_rows,
        "cleaned_rows": int(len(df)),
        "duplicates_removed": duplicates_removed,
        "blank_total_charges_fixed": blank_total_charges,
        "churn_rate_pct": round(float(df["Churn"].mean() * 100), 2),
    }
    return df, cleaning_stats


def build_preprocessor() -> ColumnTransformer:
    """Create ColumnTransformer with imputation, scaling, and one-hot encoding."""
    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ]
    )


def downsample_roc(fpr: np.ndarray, tpr: np.ndarray, max_points: int = 60) -> list[dict]:
    """Downsample ROC curve points for lightweight JSON serialization and plotting."""
    if len(fpr) <= max_points:
        indices = np.arange(len(fpr))
    else:
        indices = np.linspace(0, len(fpr) - 1, max_points, dtype=int)
    return [
        {"fpr": round(float(fpr[i]), 4), "tpr": round(float(tpr[i]), 4)}
        for i in indices
    ]


def extract_feature_importance(pipeline: Pipeline) -> tuple[list[dict], list[dict]]:
    """Extract encoded and original-feature-level importances from the fitted pipeline."""
    preprocessor: ColumnTransformer = pipeline.named_steps["preprocessor"]
    classifier = pipeline.named_steps["classifier"]

    feature_names = preprocessor.get_feature_names_out()
    if hasattr(classifier, "feature_importances_"):
        raw_scores = classifier.feature_importances_
    elif hasattr(classifier, "coef_"):
        raw_scores = np.abs(classifier.coef_[0])
    else:
        raw_scores = np.zeros(len(feature_names))

    total = float(np.sum(raw_scores)) or 1.0
    norm_scores = raw_scores / total

    encoded_list = []
    grouped: dict[str, float] = {col: 0.0 for col in ALL_FEATURES}

    for fname, score in zip(feature_names, norm_scores):
        clean_name = fname.replace("num__", "").replace("cat__", "")
        encoded_list.append(
            {"feature": clean_name, "importance": round(float(score), 5)}
        )
        # Map back to original column
        matched = False
        for col in ALL_FEATURES:
            if clean_name == col or clean_name.startswith(f"{col}_"):
                grouped[col] += float(score)
                matched = True
                break
        if not matched:
            grouped[clean_name] = grouped.get(clean_name, 0.0) + float(score)

    encoded_list.sort(key=lambda x: x["importance"], reverse=True)
    grouped_list = sorted(
        [
            {"feature": k, "importance": round(v, 5), "importance_pct": round(v * 100, 2)}
            for k, v in grouped.items()
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )
    return encoded_list[:20], grouped_list


def train_and_evaluate() -> dict:
    """Train Logistic Regression, Decision Tree, and Random Forest with GridSearchCV."""
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    df, cleaning_stats = load_and_clean_data()

    X = df[ALL_FEATURES]
    y = df["Churn"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )

    model_configs = {
        "Logistic Regression": {
            "estimator": LogisticRegression(
                class_weight="balanced", max_iter=1000, random_state=42
            ),
            "param_grid": {"classifier__C": [0.1, 1.0, 10.0]},
        },
        "Decision Tree": {
            "estimator": DecisionTreeClassifier(
                class_weight="balanced", random_state=42
            ),
            "param_grid": {
                "classifier__max_depth": [4, 6, 8, 10],
                "classifier__min_samples_leaf": [5, 10, 20],
            },
        },
        "Random Forest": {
            "estimator": RandomForestClassifier(
                class_weight="balanced", random_state=42, n_jobs=-1
            ),
            "param_grid": {
                "classifier__n_estimators": [100, 200],
                "classifier__max_depth": [6, 10, 14],
                "classifier__min_samples_leaf": [2, 5],
            },
        },
    }

    results = {}
    best_model_name = None
    best_pipeline = None
    best_roc_auc = -1.0

    for name, cfg in model_configs.items():
        print(f"Training {name} with GridSearchCV...")
        pipe = Pipeline(
            steps=[
                ("preprocessor", build_preprocessor()),
                ("classifier", cfg["estimator"]),
            ]
        )
        grid = GridSearchCV(
            pipe,
            param_grid=cfg["param_grid"],
            cv=5,
            scoring="roc_auc",
            n_jobs=-1,
        )
        grid.fit(X_train, y_train)
        best_est: Pipeline = grid.best_estimator_

        y_pred = best_est.predict(X_test)
        y_prob = best_est.predict_proba(X_test)[:, 1]

        fpr, tpr, _ = roc_curve(y_test, y_prob)
        roc_auc = float(roc_auc_score(y_test, y_prob))

        cm = confusion_matrix(y_test, y_pred).tolist()
        metrics = {
            "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
            "precision": round(float(precision_score(y_test, y_pred)), 4),
            "recall": round(float(recall_score(y_test, y_pred)), 4),
            "f1_score": round(float(f1_score(y_test, y_pred)), 4),
            "roc_auc": round(roc_auc, 4),
            "cv_roc_auc": round(float(grid.best_score_), 4),
            "best_params": {
                k.replace("classifier__", ""): v for k, v in grid.best_params_.items()
            },
            "confusion_matrix": cm,
            "roc_curve": downsample_roc(fpr, tpr),
        }
        results[name] = metrics
        print(
            f"  -> {name}: Accuracy={metrics['accuracy']:.4f}, "
            f"Precision={metrics['precision']:.4f}, Recall={metrics['recall']:.4f}, "
            f"F1={metrics['f1_score']:.4f}, ROC-AUC={metrics['roc_auc']:.4f}"
        )

        if roc_auc > best_roc_auc:
            best_roc_auc = roc_auc
            best_model_name = name
            best_pipeline = best_est

    encoded_imp, grouped_imp = extract_feature_importance(best_pipeline)

    joblib.dump(best_pipeline, MODEL_PATH)
    print(f"\nBest model: {best_model_name} (ROC-AUC={best_roc_auc:.4f}) saved to {MODEL_PATH}")

    payload = {
        "best_model": best_model_name,
        "dataset_stats": cleaning_stats,
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "models": results,
        "feature_importance_encoded": encoded_imp,
        "feature_importance": grouped_imp,
    }
    METRICS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Metrics saved to {METRICS_PATH}")
    return payload


if __name__ == "__main__":
    train_and_evaluate()
