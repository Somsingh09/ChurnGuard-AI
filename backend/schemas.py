"""
Pydantic schemas for request validation and API responses.
"""
from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class CustomerInput(BaseModel):
    customerID: Optional[str] = Field(default="CUST-NEW", description="Optional customer identifier")
    gender: Literal["Male", "Female"] = "Male"
    SeniorCitizen: int = Field(default=0, ge=0, le=1)
    Partner: Literal["Yes", "No"] = "No"
    Dependents: Literal["Yes", "No"] = "No"
    tenure: int = Field(default=12, ge=0, le=120)
    PhoneService: Literal["Yes", "No"] = "Yes"
    MultipleLines: Literal["Yes", "No", "No phone service"] = "No"
    InternetService: Literal["DSL", "Fiber optic", "No"] = "Fiber optic"
    OnlineSecurity: Literal["Yes", "No", "No internet service"] = "No"
    OnlineBackup: Literal["Yes", "No", "No internet service"] = "No"
    DeviceProtection: Literal["Yes", "No", "No internet service"] = "No"
    TechSupport: Literal["Yes", "No", "No internet service"] = "No"
    StreamingTV: Literal["Yes", "No", "No internet service"] = "No"
    StreamingMovies: Literal["Yes", "No", "No internet service"] = "No"
    Contract: Literal["Month-to-month", "One year", "Two year"] = "Month-to-month"
    PaperlessBilling: Literal["Yes", "No"] = "Yes"
    PaymentMethod: Literal[
        "Electronic check",
        "Mailed check",
        "Bank transfer (automatic)",
        "Credit card (automatic)",
    ] = "Electronic check"
    MonthlyCharges: float = Field(default=70.0, ge=0.0, le=500.0)
    TotalCharges: float = Field(default=840.0, ge=0.0, le=50000.0)


class PredictionResponse(BaseModel):
    id: Optional[int] = None
    customer_id: str
    churn: Literal["Yes", "No"]
    probability: float
    risk_level: Literal["Low", "Medium", "High"]
    top_factors: list[str]
    retention_suggestion: str
