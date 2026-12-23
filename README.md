# Customer Churn Prediction System (ChurnGuard AI)

A universal, full-stack Machine Learning web application that works on **any uploaded churn dataset** (`.csv` or `.xlsx`)—automatically detecting schema, validating data quality, training 4 balanced classifiers, generating real data-driven analytics, and predicting customer churn risk.

**B.Tech CSE Mini Project**  
**Department of Computer Science & Engineering**  
Maa Pateshwari Devi, Rajkiya Engineering College • Dr. A.P.J. Abdul Kalam Technical University (AKTU)

- **Project Guide:** Mr. Ankit Kumar Bharti (Assistant Professor)
- **Team Members:**
  - Som Singh (`2412140100060`) — ML & Database Developer
  - Savita Kumari (`2412140100052`) — Backend Developer
  - Sonali Singh (`2412140100062`) — Frontend Developer

---

## Required Dataset Format

Any **CSV (`.csv`)** or **Excel (`.xlsx`)** file meeting these requirements:
- **Minimum rows:** At least **200 rows** (for stratified train/test splitting and cross-validation).
- **Target column:** One binary churn/attrition column (e.g., `Churn`, `Exited`, `Attrition`, `Left`) with 2 unique values (`Yes`/`No`, `1`/`0`, `True`/`False`, etc.) and `<= 20%` missing values.
- **Features:** At least 1 numeric or categorical feature column (numeric values stored as text are automatically cleaned and converted).
- **ID column (optional):** Auto-detected (e.g., `customerID`, `CustomerId`, `AccountID`) and excluded from model training.

---

## Usage Workflow

1. **Upload Dataset** (or click **Use Sample Telco Dataset**):
   - Drag and drop a `.csv` or `.xlsx` file.
   - Review the **Data Quality Report** (rows, columns, missing values, duplicates, class balance).
   - Confirm or override the auto-detected **Target**, **ID**, and **Numeric/Categorical** column mappings.
   - Click **Train Models & Activate** and watch live training progress across Logistic Regression, Decision Tree, Random Forest, and Gradient Boosting.
2. **Switch Datasets / Retrain Anytime**:
   - Use the top-bar **Dataset Selector** to switch between uploaded datasets, click **Retrain** to re-run training, or adjust **Risk Thresholds** (`Low <30%`, `Medium 30–60%`, `High >60%`) in Settings.
3. **Explore Real Analytics & Predictions**:
   - **Dashboard:** Real KPIs, Revenue at Risk, automated plain-English insights, categorical & quantile-binned numeric churn charts, distributions, correlation heatmap, and dynamic filters.
   - **Predict & Batch:** Auto-generated form from the active dataset's schema, What-If simulator, and batch CSV/XLSX scoring with schema alignment reporting.
   - **Model Performance & Feature Importance:** Real test-set comparison, ROC & Precision-Recall curves, interactive threshold slider, probability histogram, cumulative gains, calibration curve, and permutation feature importance.

---

## Setup & Single-Command Launch

### 1. Install Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd frontend
npm install
cd ..
```

### 2. Run Both Servers
```powershell
.\.venv\Scripts\python.exe run.py
```
Or in PowerShell:
```powershell
.\start.ps1
```
`run.py` automatically finds free ports (default `8000` for FastAPI and `5173` for React Vite) and links them via `VITE_API_URL`.
