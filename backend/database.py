"""
SQLite persistence layer supporting multiple datasets for Customer Churn Prediction System.
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BUNDLED_DB_PATH = Path(__file__).resolve().parent / "churn_predictions.db"
IS_VERCEL = bool(os.environ.get("VERCEL"))
DB_PATH = Path("/tmp/churn_predictions.db") if IS_VERCEL else BUNDLED_DB_PATH


def _ensure_writable_db() -> None:
    if IS_VERCEL and not DB_PATH.exists() and BUNDLED_DB_PATH.exists():
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(BUNDLED_DB_PATH, DB_PATH)


def get_connection() -> sqlite3.Connection:
    _ensure_writable_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dataset_id TEXT NOT NULL DEFAULT 'telco_sample',
                customer_id TEXT,
                summary_text TEXT,
                revenue_value REAL DEFAULT 0.0,
                churn_prediction TEXT NOT NULL,
                churn_probability REAL NOT NULL,
                risk_level TEXT NOT NULL,
                top_factors TEXT NOT NULL,
                retention_suggestion TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'single',
                input_payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        # Migrate legacy v1 table (which had NOT NULL Telco-specific columns) to generic schema
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(predictions)").fetchall()
        }
        if "tenure" in cols:
            conn.execute("ALTER TABLE predictions RENAME TO predictions_legacy")
            conn.execute(
                """
                CREATE TABLE predictions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    dataset_id TEXT NOT NULL DEFAULT 'telco_sample',
                    customer_id TEXT,
                    summary_text TEXT,
                    revenue_value REAL DEFAULT 0.0,
                    churn_prediction TEXT NOT NULL,
                    churn_probability REAL NOT NULL,
                    risk_level TEXT NOT NULL,
                    top_factors TEXT NOT NULL,
                    retention_suggestion TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'single',
                    input_payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                INSERT INTO predictions (
                    id, dataset_id, customer_id, summary_text, revenue_value,
                    churn_prediction, churn_probability, risk_level,
                    top_factors, retention_suggestion, source, input_payload, created_at
                )
                SELECT
                    id, 'telco_sample', customer_id,
                    'Contract=' || contract || ', tenure=' || tenure,
                    monthly_charges,
                    churn_prediction, churn_probability, risk_level,
                    top_factors, retention_suggestion, source, input_payload, created_at
                FROM predictions_legacy
                """
            )
            conn.execute("DROP TABLE predictions_legacy")
        conn.commit()


def save_prediction(record: dict[str, Any]) -> int:
    created_at = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO predictions (
                dataset_id, customer_id, summary_text, revenue_value,
                churn_prediction, churn_probability, risk_level,
                top_factors, retention_suggestion, source,
                input_payload, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.get("dataset_id", "telco_sample"),
                record.get("customer_id") or "N/A",
                record.get("summary_text", ""),
                float(record.get("revenue_value", 0.0)),
                record["churn"],
                float(record["probability"]),
                record["risk_level"],
                json.dumps(record["top_factors"]),
                record["retention_suggestion"],
                record.get("source", "single"),
                json.dumps(record.get("input_payload", {})),
                created_at,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def save_predictions_batch(records: list[dict[str, Any]]) -> None:
    if not records:
        return
    created_at = datetime.now(timezone.utc).isoformat()
    rows = [
        (
            rec.get("dataset_id", "telco_sample"),
            rec.get("customer_id") or "N/A",
            rec.get("summary_text", ""),
            float(rec.get("revenue_value", 0.0)),
            rec["churn"],
            float(rec["probability"]),
            rec["risk_level"],
            json.dumps(rec["top_factors"]),
            rec["retention_suggestion"],
            "batch",
            json.dumps(rec.get("input_payload", {})),
            created_at,
        )
        for rec in records
    ]
    with get_connection() as conn:
        conn.executemany(
            """
            INSERT INTO predictions (
                dataset_id, customer_id, summary_text, revenue_value,
                churn_prediction, churn_probability, risk_level,
                top_factors, retention_suggestion, source,
                input_payload, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["top_factors"] = json.loads(d["top_factors"])
    d["input_payload"] = json.loads(d["input_payload"])
    return d


def get_history(
    dataset_id: str | None = None,
    limit: int = 200,
    risk_level: str | None = None,
) -> list[dict[str, Any]]:
    clauses = []
    params: list[Any] = []
    if dataset_id:
        clauses.append("dataset_id = ?")
        params.append(dataset_id)
    if risk_level and risk_level in {"Low", "Medium", "High"}:
        clauses.append("risk_level = ?")
        params.append(risk_level)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(
            f"SELECT * FROM predictions {where_sql} ORDER BY id DESC LIMIT ?",
            tuple(params),
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_high_risk_from_db(dataset_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    clauses = ["risk_level = 'High'"]
    params: list[Any] = []
    if dataset_id:
        clauses.append("dataset_id = ?")
        params.append(dataset_id)
    params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM predictions
            WHERE {' AND '.join(clauses)}
            ORDER BY churn_probability DESC, id DESC
            LIMIT ?
            """,
            tuple(params),
        ).fetchall()
    return [_row_to_dict(r) for r in rows]
