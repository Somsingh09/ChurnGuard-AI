"""
FastAPI backend for the Multi-Dataset Customer Churn Prediction & Analytics System.
"""
from __future__ import annotations

import io
from contextlib import asynccontextmanager
from typing import Any, Optional

import pandas as pd
from fastapi import BackgroundTasks, Body, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.analytics import compute_dashboard_analytics
from backend.database import get_history, init_db, save_prediction, save_predictions_batch
from backend.dataset_manager import (
    auto_detect_schema,
    build_feature_schema,
    ensure_sample_telco_registered,
    generate_dataset_id,
    get_dataset_dir,
    list_datasets,
    load_raw_dataframe,
    load_schema,
    parse_uploaded_file,
    save_dataset_files,
)
from backend.predictor import (
    get_high_risk_customers,
    load_dataset_metrics,
    predict_batch,
    predict_single,
)
from backend.trainer import get_job_status, set_job_status, train_dataset


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    ensure_sample_telco_registered()
    yield


app = FastAPI(
    title="ChurnGuard AI — Multi-Dataset Churn Prediction API",
    description="Generic ML-powered Customer Churn Prediction & Analytics System",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConfigureDatasetRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    target_column: str
    id_column: Optional[str] = None
    column_types: dict[str, str]


class AnalyticsFilterRequest(BaseModel):
    cat_filters: dict[str, str] = Field(default_factory=dict)
    num_filters: dict[str, dict[str, Optional[float]]] = Field(default_factory=dict)
    high_threshold: float = Field(default=60.0, ge=10.0, le=95.0)


@app.get("/")
def root():
    return {"status": "ok", "message": "ChurnGuard AI Multi-Dataset API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/datasets")
def get_datasets():
    return {"datasets": list_datasets()}


@app.post("/datasets/sample")
def use_sample_dataset(background_tasks: BackgroundTasks):
    dataset_id = ensure_sample_telco_registered()
    ds_dir = get_dataset_dir(dataset_id)
    if not (ds_dir / "model.joblib").exists():
        set_job_status(dataset_id, "queued", 5, "Queued", "Starting training on sample dataset...")
        background_tasks.add_task(train_dataset, dataset_id)
    return {
        "dataset_id": dataset_id,
        "schema": load_schema(dataset_id),
        "training_status": get_job_status(dataset_id),
    }


@app.post("/datasets/upload")
async def upload_dataset(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided.")
    try:
        raw_bytes = await file.read()
        df = parse_uploaded_file(raw_bytes, file.filename)
        detected = auto_detect_schema(df)
        dataset_id = generate_dataset_id(file.filename.rsplit(".", 1)[0])
        ds_dir = get_dataset_dir(dataset_id)
        ds_dir.mkdir(parents=True, exist_ok=True)
        df.to_csv(ds_dir / "raw.csv", index=False)

        preview_rows = df.head(5).fillna("").to_dict(orient="records")
        return {
            "dataset_id": dataset_id,
            "name": file.filename.rsplit(".", 1)[0],
            "detected": detected,
            "preview_rows": preview_rows,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to process file: {exc}") from exc


@app.post("/datasets/{dataset_id}/configure")
def configure_dataset(
    dataset_id: str,
    req: ConfigureDatasetRequest,
    background_tasks: BackgroundTasks,
):
    try:
        df = load_raw_dataframe(dataset_id)
        schema = build_feature_schema(
            df=df,
            dataset_id=dataset_id,
            name=req.name,
            target_column=req.target_column,
            id_column=req.id_column,
            column_types=req.column_types,
        )
        save_dataset_files(dataset_id, df, schema)
        set_job_status(dataset_id, "queued", 5, "Queued", "Queued for model training...")
        background_tasks.add_task(train_dataset, dataset_id)
        return {
            "dataset_id": dataset_id,
            "schema": schema,
            "training_status": get_job_status(dataset_id),
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Configuration failed: {exc}") from exc


@app.post("/datasets/{dataset_id}/train")
def retrain_dataset(dataset_id: str, background_tasks: BackgroundTasks):
    try:
        load_schema(dataset_id)
        set_job_status(dataset_id, "queued", 5, "Queued", "Retraining queued...")
        background_tasks.add_task(train_dataset, dataset_id)
        return get_job_status(dataset_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/datasets/{dataset_id}/status")
def dataset_training_status(dataset_id: str):
    return get_job_status(dataset_id)


@app.get("/datasets/{dataset_id}/schema")
def dataset_schema(dataset_id: str):
    try:
        return load_schema(dataset_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/datasets/{dataset_id}/analytics")
def dataset_analytics(dataset_id: str, req: AnalyticsFilterRequest):
    try:
        return compute_dashboard_analytics(
            dataset_id=dataset_id,
            cat_filters=req.cat_filters,
            num_filters={
                k: {bk: bv for bk, bv in v.items() if bv is not None}
                for k, v in req.num_filters.items()
                if any(bv is not None for bv in v.values())
            },
            high_threshold=req.high_threshold,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analytics failed: {exc}") from exc


@app.post("/predict")
def predict_endpoint(
    payload: dict[str, Any] = Body(...),
    dataset_id: str = Query(default="telco_sample"),
    low_threshold: float = Query(default=30.0, ge=5.0, le=50.0),
    high_threshold: float = Query(default=60.0, ge=30.0, le=95.0),
    save_to_history: bool = Query(default=True),
):
    ds_id = payload.pop("dataset_id", dataset_id)
    features = payload.get("features", payload)
    try:
        result = predict_single(
            dataset_id=ds_id,
            customer=features,
            low_threshold=low_threshold,
            high_threshold=high_threshold,
        )
        record_id = None
        if save_to_history:
            record_id = save_prediction({**result, "source": "single"})
        return {
            "id": record_id,
            "dataset_id": ds_id,
            "customer_id": result["customer_id"],
            "churn": result["churn"],
            "probability": result["probability"],
            "risk_level": result["risk_level"],
            "top_factors": result["top_factors"],
            "retention_suggestion": result["retention_suggestion"],
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {exc}") from exc


@app.post("/predict-batch")
async def predict_batch_endpoint(
    file: UploadFile = File(...),
    dataset_id: str = Query(default="telco_sample"),
    low_threshold: float = Query(default=30.0, ge=5.0, le=50.0),
    high_threshold: float = Query(default=60.0, ge=30.0, le=95.0),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Please upload a .csv or .xlsx file.")

    lower = file.filename.lower()
    try:
        raw_bytes = await file.read()
        if lower.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(raw_bytes))
        elif lower.endswith(".xlsx") or lower.endswith(".xls"):
            df = pd.read_excel(io.BytesIO(raw_bytes))
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format. Upload .csv or .xlsx.")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid file: {exc}") from exc

    try:
        summary, schema_report, results, csv_content = predict_batch(
            dataset_id=dataset_id,
            df_raw=df,
            low_threshold=low_threshold,
            high_threshold=high_threshold,
        )
        save_predictions_batch(results[:500])
        public_results = [
            {
                "customer_id": r["customer_id"],
                "summary_text": r["summary_text"],
                "revenue_value": r["revenue_value"],
                "churn": r["churn"],
                "probability": r["probability"],
                "risk_level": r["risk_level"],
                "top_factors": r["top_factors"],
                "retention_suggestion": r["retention_suggestion"],
            }
            for r in results
        ]
        return {
            "dataset_id": dataset_id,
            "summary": summary,
            "schema_report": schema_report,
            "results": public_results,
            "csv_content": csv_content,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Batch prediction failed: {exc}") from exc


@app.get("/metrics")
def metrics_endpoint(dataset_id: str = Query(default="telco_sample")):
    try:
        return load_dataset_metrics(dataset_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/feature-importance")
def feature_importance_endpoint(dataset_id: str = Query(default="telco_sample")):
    try:
        metrics = load_dataset_metrics(dataset_id)
        return {
            "dataset_id": dataset_id,
            "best_model": metrics["best_model"],
            "feature_importance": metrics["feature_importance"],
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/high-risk")
def high_risk_endpoint(
    dataset_id: str = Query(default="telco_sample"),
    include_dataset: bool = Query(default=True),
    high_threshold: float = Query(default=60.0, ge=30.0, le=95.0),
    limit: int = Query(default=100, ge=1, le=500),
):
    try:
        items = get_high_risk_customers(
            dataset_id=dataset_id,
            include_dataset=include_dataset,
            high_threshold=high_threshold,
            limit=limit,
        )
        return {"dataset_id": dataset_id, "count": len(items), "customers": items}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/history")
def history_endpoint(
    dataset_id: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    risk_level: Optional[str] = Query(default=None),
):
    items = get_history(dataset_id=dataset_id, limit=limit, risk_level=risk_level)
    return {"count": len(items), "history": items}
