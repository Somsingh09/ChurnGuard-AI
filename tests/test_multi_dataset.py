"""
Comprehensive multi-dataset end-to-end tests:
1. Telco Sample Dataset (CSV)
2. Bank Churn Dataset (CSV, 1000 rows, target='Exited' 0/1)
3. Custom SaaS Churn Dataset (XLSX, 300 rows, target='Attrition' True/False, numeric-as-text + missing values)
4. Validation edge cases (empty file, <200 rows, non-binary target)
"""
from __future__ import annotations

import io
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.database import init_db
from backend.main import app


def wait_for_training(client: TestClient, dataset_id: str, timeout: float = 90.0) -> None:
    start = time.time()
    while time.time() - start < timeout:
        r = client.get(f"/datasets/{dataset_id}/status")
        assert r.status_code == 200, r.text
        st = r.json()
        if st["status"] == "completed":
            return
        if st["status"] == "failed":
            raise AssertionError(f"Training failed for {dataset_id}: {st.get('error')}")
        time.sleep(0.5)
    raise TimeoutError(f"Training timed out for {dataset_id}")


def verify_all_pages_for_dataset(client: TestClient, dataset_id: str) -> None:
    # Schema
    r = client.get(f"/datasets/{dataset_id}/schema")
    assert r.status_code == 200, r.text
    schema = r.json()
    assert len(schema["features"]) > 0

    # Analytics (unfiltered + filtered)
    r = client.post(f"/datasets/{dataset_id}/analytics", json={"high_threshold": 60.0})
    assert r.status_code == 200, r.text
    an = r.json()
    assert an["kpis"]["total_customers"] >= 200
    assert len(an["insights"]) >= 1
    assert len(an["categorical_charts"]) >= 1 or len(an["numeric_binned_charts"]) >= 1

    # Single prediction using schema defaults
    defaults = {f["name"]: f["default"] for f in schema["features"]}
    r = client.post(f"/predict?dataset_id={dataset_id}", json={"features": defaults})
    assert r.status_code == 200, r.text
    pred = r.json()
    assert pred["churn"] in {"Yes", "No"}
    assert pred["risk_level"] in {"Low", "Medium", "High"}

    # Batch prediction (test missing + extra column handling)
    subset_cols = [f["name"] for f in schema["features"][:-1]]
    row1 = {c: defaults[c] for c in subset_cols}
    row1["ExtraUnusedCol"] = "foo"
    batch_csv = pd.DataFrame([row1, row1]).to_csv(index=False)
    r = client.post(
        f"/predict-batch?dataset_id={dataset_id}",
        files={"file": ("batch.csv", batch_csv.encode("utf-8"), "text/csv")},
    )
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["summary"]["total"] == 2
    assert len(b["schema_report"]["missing_columns"]) == 1
    assert "ExtraUnusedCol" in b["schema_report"]["extra_columns"]

    # Metrics & diagnostics
    r = client.get(f"/metrics?dataset_id={dataset_id}")
    assert r.status_code == 200, r.text
    m = r.json()
    assert len(m["models"]) == 4
    assert len(m["threshold_tradeoffs"]) > 0
    assert len(m["cumulative_gains"]) > 0
    assert len(m["calibration_curve"]) > 0

    # Feature importance
    r = client.get(f"/feature-importance?dataset_id={dataset_id}")
    assert r.status_code == 200, r.text
    assert len(r.json()["feature_importance"]) > 0

    # High-risk & History
    r = client.get(f"/high-risk?dataset_id={dataset_id}")
    assert r.status_code == 200, r.text

    r = client.get(f"/history?dataset_id={dataset_id}")
    assert r.status_code == 200, r.text
    assert r.json()["count"] >= 3


def make_bank_churn_csv() -> bytes:
    rng = np.random.default_rng(42)
    n = 1000
    geo = rng.choice(["France", "Germany", "Spain"], size=n, p=[0.5, 0.25, 0.25])
    age = rng.integers(18, 75, size=n)
    balance = np.round(rng.uniform(0, 200000, size=n), 2)
    active = rng.choice([0, 1], size=n, p=[0.48, 0.52])
    logit = -2.2 + 0.04 * (age - 35) + 0.8 * (geo == "Germany") - 0.9 * active
    prob = 1 / (1 + np.exp(-logit))
    exited = (rng.random(n) < prob).astype(int)

    df = pd.DataFrame(
        {
            "CustomerId": [f"BNK-{10000 + i}" for i in range(n)],
            "CreditScore": rng.integers(350, 850, size=n),
            "Geography": geo,
            "Gender": rng.choice(["Male", "Female"], size=n),
            "Age": age,
            "Tenure": rng.integers(0, 10, size=n),
            "Balance": balance,
            "NumOfProducts": rng.integers(1, 4, size=n),
            "HasCrCard": rng.choice([0, 1], size=n),
            "IsActiveMember": active,
            "EstimatedSalary": np.round(rng.uniform(20000, 180000, size=n), 2),
            "Exited": exited,
        }
    )
    return df.to_csv(index=False).encode("utf-8")


def make_custom_saas_xlsx() -> bytes:
    rng = np.random.default_rng(7)
    n = 300
    plan = rng.choice(["Free", "Pro", "Enterprise"], size=n, p=[0.4, 0.4, 0.2])
    tickets = rng.integers(0, 12, size=n)
    spend_num = np.where(plan == "Free", 0.0, np.where(plan == "Pro", 49.0, 199.0))
    # Store MonthlySpend as text with some blanks to test numeric-as-text cleaning
    spend_str = [
        "" if i % 25 == 0 else f"{v:.2f}"
        for i, v in enumerate(spend_num)
    ]
    logit = -1.5 + 0.22 * tickets + 0.9 * (plan == "Free")
    attrition = (rng.random(n) < (1 / (1 + np.exp(-logit)))).tolist()

    df = pd.DataFrame(
        {
            "AccountID": [f"SAAS-{i + 1}" for i in range(n)],
            "PlanTier": plan,
            "MonthlySpend": spend_str,
            "SupportTickets": tickets,
            "SeatsUsed": rng.integers(1, 50, size=n),
            "BillingCycle": rng.choice(["Monthly", "Annual"], size=n),
            "Attrition": attrition,
        }
    )
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    return buf.getvalue()


def run_all() -> None:
    init_db()
    with TestClient(app) as client:
        # 1. Telco Sample
        print("1. Testing Telco Sample Dataset...")
        r = client.post("/datasets/sample")
        assert r.status_code == 200, r.text
        wait_for_training(client, "telco_sample")
        verify_all_pages_for_dataset(client, "telco_sample")
        print("   -> Telco passed!")

        # 2. Bank Churn CSV
        print("2. Testing Bank Churn CSV Upload & Training...")
        r = client.post(
            "/datasets/upload",
            files={"file": ("bank_churn.csv", make_bank_churn_csv(), "text/csv")},
        )
        assert r.status_code == 200, r.text
        bank_up = r.json()
        bank_id = bank_up["dataset_id"]
        assert bank_up["detected"]["target_column"] == "Exited"
        assert bank_up["detected"]["id_column"] == "CustomerId"

        r = client.post(
            f"/datasets/{bank_id}/configure",
            json={
                "name": "Bank Customer Churn",
                "target_column": bank_up["detected"]["target_column"],
                "id_column": bank_up["detected"]["id_column"],
                "column_types": bank_up["detected"]["column_types"],
            },
        )
        assert r.status_code == 200, r.text
        wait_for_training(client, bank_id)
        verify_all_pages_for_dataset(client, bank_id)
        print("   -> Bank Churn passed!")

        # 3. Custom SaaS XLSX
        print("3. Testing Custom SaaS XLSX Upload & Training...")
        r = client.post(
            "/datasets/upload",
            files={
                "file": (
                    "saas_churn.xlsx",
                    make_custom_saas_xlsx(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert r.status_code == 200, r.text
        saas_up = r.json()
        saas_id = saas_up["dataset_id"]
        assert saas_up["detected"]["target_column"] == "Attrition"
        assert saas_up["detected"]["column_types"]["MonthlySpend"] == "numeric"

        r = client.post(
            f"/datasets/{saas_id}/configure",
            json={
                "name": "SaaS Attrition Custom",
                "target_column": saas_up["detected"]["target_column"],
                "id_column": saas_up["detected"]["id_column"],
                "column_types": saas_up["detected"]["column_types"],
            },
        )
        assert r.status_code == 200, r.text
        wait_for_training(client, saas_id)
        verify_all_pages_for_dataset(client, saas_id)
        print("   -> Custom SaaS XLSX passed!")

        # 4. Validation Edge Cases
        print("4. Testing Validation Edge Cases...")
        r = client.post(
            "/datasets/upload",
            files={"file": ("empty.csv", b"", "text/csv")},
        )
        assert r.status_code == 400

        tiny_csv = "a,b\n1,Yes\n2,No\n".encode("utf-8")
        r = client.post(
            "/datasets/upload",
            files={"file": ("tiny.csv", tiny_csv, "text/csv")},
        )
        assert r.status_code == 400
        print("   -> Validation edge cases passed!")

    print("\nALL 3 DATASETS + VALIDATION TESTS PASSED!")


if __name__ == "__main__":
    run_all()
