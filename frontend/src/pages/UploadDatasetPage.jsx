import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Database,
  FileSpreadsheet,
  Loader2,
  Play,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { api } from "../api";

export default function UploadDatasetPage({ onDatasetReady, onNavigate }) {
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  // Staging state after upload
  const [staged, setStaged] = useState(null);
  const [datasetName, setDatasetName] = useState("");
  const [targetCol, setTargetCol] = useState("");
  const [idCol, setIdCol] = useState("");
  const [columnTypes, setColumnTypes] = useState({});

  // Training progress state
  const [trainingStatus, setTrainingStatus] = useState(null);
  const [pollingId, setPollingId] = useState(null);

  useEffect(() => {
    if (!pollingId) return;
    const timer = setInterval(async () => {
      try {
        const st = await api.getTrainingStatus(pollingId);
        setTrainingStatus(st);
        if (st.status === "completed") {
          clearInterval(timer);
          setPollingId(null);
          await onDatasetReady(pollingId);
        } else if (st.status === "failed") {
          clearInterval(timer);
          setPollingId(null);
          setError(st.error || "Training failed.");
        }
      } catch (err) {
        clearInterval(timer);
        setPollingId(null);
        setError(err.message);
      }
    }, 700);
    return () => clearInterval(timer);
  }, [pollingId, onDatasetReady]);

  const handleFile = async (file) => {
    if (!file) return;
    setError("");
    setStaged(null);
    setTrainingStatus(null);
    setUploading(true);
    try {
      const res = await api.uploadDataset(file);
      setStaged(res);
      setDatasetName(res.name || "Uploaded Dataset");
      setTargetCol(res.detected.target_column || "");
      setIdCol(res.detected.id_column || "");
      setColumnTypes(res.detected.column_types || {});
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleUseSample = async () => {
    setError("");
    setUploading(true);
    try {
      const res = await api.useSampleDataset();
      setTrainingStatus(res.training_status);
      if (res.training_status.status === "completed") {
        await onDatasetReady(res.dataset_id);
        onNavigate("dashboard");
      } else {
        setPollingId(res.dataset_id);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleTargetChange = (newTarget) => {
    setColumnTypes((prev) => {
      const next = { ...prev };
      if (targetCol && next[targetCol] === "target") {
        next[targetCol] = "categorical";
      }
      if (newTarget) {
        next[newTarget] = "target";
      }
      return next;
    });
    setTargetCol(newTarget);
    if (idCol === newTarget) setIdCol("");
  };

  const handleIdChange = (newId) => {
    setColumnTypes((prev) => {
      const next = { ...prev };
      if (idCol && next[idCol] === "id") {
        next[idCol] = "categorical";
      }
      if (newId) {
        next[newId] = "id";
      }
      return next;
    });
    setIdCol(newId);
  };

  const handleTrain = async () => {
    if (!staged) return;
    setError("");
    try {
      const res = await api.configureDataset(staged.dataset_id, {
        name: datasetName.trim() || staged.name,
        target_column: targetCol,
        id_column: idCol || null,
        column_types: columnTypes,
      });
      setTrainingStatus(res.training_status);
      setPollingId(staged.dataset_id);
    } catch (err) {
      setError(err.message);
    }
  };

  const quality = staged?.detected?.quality;
  const classBal = quality?.class_balance;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Upload &amp; Configure Dataset</h2>
          <p className="text-sm text-slate-500">
            Upload any CSV or Excel (.xlsx) churn dataset. We auto-detect schema, validate quality,
            and train 4 ML models automatically.
          </p>
        </div>
        <button
          onClick={handleUseSample}
          disabled={uploading || Boolean(pollingId)}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-slate-900 hover:bg-slate-800 disabled:opacity-50 text-white text-xs font-semibold shrink-0"
        >
          <Sparkles className="w-4 h-4 text-indigo-400" />
          Use Sample Telco Dataset
        </button>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm flex items-start gap-2.5">
          <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {/* Drag & Drop Zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          handleFile(e.dataTransfer.files?.[0]);
        }}
        className={`bg-white rounded-2xl border-2 border-dashed p-8 text-center transition ${
          dragActive ? "border-indigo-500 bg-indigo-50/40" : "border-slate-300"
        }`}
      >
        <label className="cursor-pointer flex flex-col items-center">
          {uploading ? (
            <Loader2 className="w-10 h-10 text-indigo-600 animate-spin mb-3" />
          ) : (
            <UploadCloud className="w-10 h-10 text-indigo-600 mb-3" />
          )}
          <span className="text-sm font-semibold text-slate-800">
            {uploading
              ? "Parsing & validating dataset..."
              : "Drag and drop your .csv or .xlsx file here, or click to browse"}
          </span>
          <span className="text-xs text-slate-500 mt-1">
            Requires at least 200 rows and a binary churn/attrition target column (e.g. Yes/No, 1/0,
            True/False)
          </span>
          <input
            type="file"
            accept=".csv,.xlsx,.xls"
            className="hidden"
            onChange={(e) => handleFile(e.target.files?.[0])}
          />
        </label>
      </div>

      {/* Training Progress Banner */}
      {trainingStatus && trainingStatus.status !== "idle" && (
        <div className="bg-white rounded-xl border border-indigo-200 p-5 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              {trainingStatus.status === "completed" ? (
                <CheckCircle2 className="w-5 h-5 text-emerald-600" />
              ) : trainingStatus.status === "failed" ? (
                <AlertCircle className="w-5 h-5 text-red-600" />
              ) : (
                <Loader2 className="w-5 h-5 text-indigo-600 animate-spin" />
              )}
              <div>
                <p className="font-semibold text-slate-900 text-sm">{trainingStatus.step}</p>
                <p className="text-xs text-slate-500">{trainingStatus.message}</p>
              </div>
            </div>
            <span className="text-sm font-bold text-indigo-600">{trainingStatus.progress}%</span>
          </div>
          <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
            <div
              className={`h-full transition-all duration-300 ${
                trainingStatus.status === "completed"
                  ? "bg-emerald-500"
                  : trainingStatus.status === "failed"
                  ? "bg-red-500"
                  : "bg-indigo-600"
              }`}
              style={{ width: `${trainingStatus.progress}%` }}
            />
          </div>
          {trainingStatus.status === "completed" && (
            <div className="flex flex-wrap gap-3 pt-1">
              <button
                onClick={() => onNavigate("dashboard")}
                className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
              >
                Explore Dashboard
              </button>
              <button
                onClick={() => onNavigate("predict")}
                className="px-4 py-2 rounded-lg border border-slate-300 hover:bg-slate-50 text-slate-700 text-xs font-semibold"
              >
                Predict Customer
              </button>
              <button
                onClick={() => onNavigate("performance")}
                className="px-4 py-2 rounded-lg border border-slate-300 hover:bg-slate-50 text-slate-700 text-xs font-semibold"
              >
                View Model Metrics
              </button>
            </div>
          )}
        </div>
      )}

      {/* Data Quality Report + Column Mapping */}
      {staged && (
        <div className="space-y-6">
          {/* Data Quality Report */}
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
            <div className="flex items-center gap-2 font-semibold text-slate-900 text-sm">
              <Database className="w-4 h-4 text-indigo-600" />
              Data Quality Report
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                <p className="text-xs text-slate-500">Rows</p>
                <p className="text-lg font-bold text-slate-900">{quality.rows.toLocaleString()}</p>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                <p className="text-xs text-slate-500">Columns</p>
                <p className="text-lg font-bold text-slate-900">{quality.columns}</p>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                <p className="text-xs text-slate-500">Missing Values</p>
                <p className="text-lg font-bold text-orange-600">
                  {quality.missing_values_total.toLocaleString()} ({quality.missing_pct}%)
                </p>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                <p className="text-xs text-slate-500">Duplicate Rows</p>
                <p className="text-lg font-bold text-slate-900">
                  {quality.duplicate_rows.toLocaleString()}
                </p>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                <p className="text-xs text-slate-500">Class Balance</p>
                <p className="text-lg font-bold text-red-600">
                  {classBal ? `${classBal.churn_rate_pct}% Churn` : "Select Target"}
                </p>
              </div>
            </div>
          </div>

          {/* Column Mapping */}
          <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h3 className="font-semibold text-slate-900">Column Mapping &amp; Overrides</h3>
                <p className="text-xs text-slate-500">
                  Verify auto-detected target, ID, and feature types before training.
                </p>
              </div>
              <button
                onClick={handleTrain}
                disabled={!targetCol || Boolean(pollingId)}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white text-sm font-semibold"
              >
                <Play className="w-4 h-4" />
                Train Models &amp; Activate
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Dataset Display Name
                </label>
                <input
                  type="text"
                  value={datasetName}
                  onChange={(e) => setDatasetName(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Target (Churn) Column *
                </label>
                <select
                  value={targetCol}
                  onChange={(e) => handleTargetChange(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                >
                  <option value="">-- Select Binary Target --</option>
                  {staged.detected.columns.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  ID Column (Optional)
                </label>
                <select
                  value={idCol}
                  onChange={(e) => handleIdChange(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                >
                  <option value="">None</option>
                  {staged.detected.columns
                    .filter((c) => c !== targetCol)
                    .map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                </select>
              </div>
            </div>

            <div className="overflow-x-auto border border-slate-200 rounded-lg">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-2.5">Column Name</th>
                    <th className="px-4 py-2.5">Role / Type</th>
                    <th className="px-4 py-2.5">Missing</th>
                    <th className="px-4 py-2.5">Sample Value</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {staged.detected.columns.map((col) => {
                    const role = columnTypes[col] || "drop";
                    const missing = quality.missing_by_column?.[col] || 0;
                    const sample = staged.preview_rows?.[0]?.[col];
                    return (
                      <tr key={col} className="hover:bg-slate-50">
                        <td className="px-4 py-2 font-medium text-slate-900">{col}</td>
                        <td className="px-4 py-2">
                          {col === targetCol ? (
                            <span className="px-2 py-0.5 rounded bg-red-50 text-red-700 font-semibold">
                              Target
                            </span>
                          ) : col === idCol ? (
                            <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-600 font-semibold">
                              ID (Dropped)
                            </span>
                          ) : (
                            <select
                              value={role}
                              onChange={(e) =>
                                setColumnTypes((prev) => ({ ...prev, [col]: e.target.value }))
                              }
                              className="rounded border border-slate-300 px-2 py-1 bg-white"
                            >
                              <option value="numeric">Numeric</option>
                              <option value="categorical">Categorical</option>
                              <option value="drop">Drop</option>
                            </select>
                          )}
                        </td>
                        <td className="px-4 py-2 text-slate-500">{missing}</td>
                        <td className="px-4 py-2 text-slate-600 truncate max-w-xs">
                          {String(sample ?? "—")}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
