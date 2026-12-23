"""
End-to-end verification tests for all FastAPI v2 endpoints, ML inference consistency, and SQLite persistence.
"""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.database import init_db
from backend.dataset_manager import load_raw_dataframe
from backend.main import app


def run_tests() -> None:
    init_db()
    with TestClient(app) as client:
        # 1. Health & dataset listing
        r = client.get("/health")
        assert r.status_code == 200 and r.json()["status"] == "healthy", r.text

        r = client.get("/datasets")
        assert r.status_code == 200 and len(r.json()["datasets"]) >= 1, r.text

        # 2. Single Prediction (High risk profile)
        high_risk_payload = {
            "customer_id": "TEST-HIGH-001",
            "gender": "Female",
            "SeniorCitizen": 1,
            "Partner": "No",
            "Dependents": "No",
            "tenure": 2,
            "PhoneService": "Yes",
            "MultipleLines": "No",
            "InternetService": "Fiber optic",
            "OnlineSecurity": "No",
            "OnlineBackup": "No",
            "DeviceProtection": "No",
            "TechSupport": "No",
            "StreamingTV": "Yes",
            "StreamingMovies": "Yes",
            "Contract": "Month-to-month",
            "PaperlessBilling": "Yes",
            "PaymentMethod": "Electronic check",
            "MonthlyCharges": 95.0,
            "TotalCharges": 190.0,
        }
        r = client.post("/predict?dataset_id=telco_sample&save_to_history=false", json=high_risk_payload)
        assert r.status_code == 200, r.text
        pred = r.json()
        assert pred["churn"] in {"Yes", "No"}
        assert 0 <= pred["probability"] <= 100
        assert pred["risk_level"] in {"Low", "Medium", "High"}
        assert len(pred["top_factors"]) >= 1
        assert len(pred["retention_suggestion"]) > 10
        print("POST /predict ->", pred["churn"], pred["probability"], pred["risk_level"])

        # 3. Batch prediction
        sample_csv = (
            "customerID,gender,SeniorCitizen,Partner,Dependents,tenure,PhoneService,"
            "MultipleLines,InternetService,OnlineSecurity,OnlineBackup,DeviceProtection,"
            "TechSupport,StreamingTV,StreamingMovies,Contract,PaperlessBilling,"
            "PaymentMethod,MonthlyCharges,TotalCharges\n"
            "BATCH-1,Male,0,Yes,Yes,60,Yes,Yes,DSL,Yes,Yes,Yes,Yes,No,No,Two year,No,"
            "Bank transfer (automatic),65.0,3900.0\n"
            "BATCH-2,Female,0,No,No,1,Yes,No,Fiber optic,No,No,No,No,No,No,Month-to-month,"
            "Yes,Electronic check,75.0,75.0\n"
        )
        r = client.post(
            "/predict-batch?dataset_id=telco_sample",
            files={"file": ("test.csv", sample_csv.encode("utf-8"), "text/csv")},
        )
        assert r.status_code == 200, r.text
        batch = r.json()
        assert batch["summary"]["total"] == 2
        assert "Predicted_Churn" in batch["csv_content"]
        print("POST /predict-batch ->", batch["summary"])

        # 4. Analytics with & without filters
        r = client.post("/datasets/telco_sample/analytics", json={"high_threshold": 60.0})
        assert r.status_code == 200, r.text
        stats = r.json()
        assert stats["kpis"]["total_customers"] > 0

        r = client.post(
            "/datasets/telco_sample/analytics",
            json={"cat_filters": {"Contract": "Month-to-month"}, "high_threshold": 60.0},
        )
        assert r.status_code == 200, r.text
        filtered = r.json()
        assert filtered["kpis"]["total_customers"] < stats["kpis"]["total_customers"]
        print(
            "POST /datasets/telco_sample/analytics -> total:",
            stats["kpis"]["total_customers"],
            "filtered:",
            filtered["kpis"]["total_customers"],
        )

        # 5. Metrics & Feature Importance
        r = client.get("/metrics?dataset_id=telco_sample")
        assert r.status_code == 200, r.text
        m = r.json()
        for algo in ("Logistic Regression", "Decision Tree", "Random Forest", "Gradient Boosting"):
            assert algo in m["models"], f"Missing model {algo}"

        r = client.get("/feature-importance?dataset_id=telco_sample")
        assert r.status_code == 200, r.text
        assert len(r.json()["feature_importance"]) > 0

        # 6. High-Risk limit enforcement & probability consistency with /predict
        r = client.get("/high-risk?dataset_id=telco_sample&limit=5")
        assert r.status_code == 200, r.text
        assert len(r.json()["customers"]) <= 5, f"Expected <=5, got {len(r.json()['customers'])}"

        r = client.get("/high-risk?dataset_id=telco_sample&limit=50")
        assert r.status_code == 200, r.text
        ds_rows = [c for c in r.json()["customers"] if c["source"] == "dataset"][:3]
        df_telco = load_raw_dataframe("telco_sample")
        for c in ds_rows:
            raw_row = df_telco[df_telco["customerID"] == c["customer_id"]].iloc[0].to_dict()
            raw_row = {k: (None if k != k else v) for k, v in raw_row.items()}
            sp = client.post(
                "/predict?dataset_id=telco_sample&save_to_history=false",
                json={"features": raw_row},
            )
            assert sp.status_code == 200, sp.text
            assert sp.json()["probability"] == c["churn_probability"], (
                f"Mismatch for {c['customer_id']}: high-risk={c['churn_probability']} vs single={sp.json()['probability']}"
            )
        print("GET /high-risk -> limit & probability consistency verified!")

        # 7. History (SQLite)
        r = client.get("/history?dataset_id=telco_sample")
        assert r.status_code == 200, r.text
        assert r.json()["count"] >= 2
        print("GET /history -> count:", r.json()["count"])

    print("\nALL BACKEND V2 TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    run_tests()
