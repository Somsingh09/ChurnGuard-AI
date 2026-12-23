import React, { useState } from "react";
import { AlertTriangle, Download, FileSpreadsheet, UploadCloud } from "lucide-react";
import { api } from "../api";
import RiskBadge from "../components/RiskBadge";

export default function BatchPage({ datasetId, schema, thresholds }) {
  const [file, setFile] = useState(null);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const downloadCsv = (content, filename) => {
    const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
  };

  const downloadSampleFromSchema = () => {
    if (!schema?.features) return;
    const headers = [
      ...(schema.id_column ? [schema.id_column] : ["customer_id"]),
      ...schema.features.map((f) => f.name),
    ];
    const row1 = [
      "SAMPLE-001",
      ...schema.features.map((f) => f.default),
    ];
    const row2 = [
      "SAMPLE-002",
      ...schema.features.map((f) =>
        f.kind === "categorical"
          ? f.unique_values?.[f.unique_values.length - 1] ?? f.default
          : f.min
      ),
    ];
    const csv = [headers.join(","), row1.join(","), row2.join(",")].join("\n");
    downloadCsv(csv, `${datasetId}_sample_batch.csv`);
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) {
      setError("Please select a .csv or .xlsx file first.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const res = await api.predictBatch(datasetId, file, {
        low: thresholds.low,
        high: thresholds.high,
      });
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Batch Churn Prediction</h2>
          <p className="text-sm text-slate-500">
            Score multiple customers against{" "}
            <span className="font-semibold">{schema?.name || datasetId}</span> (.csv or .xlsx).
          </p>
        </div>
        <button
          onClick={downloadSampleFromSchema}
          disabled={!schema?.features}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700"
        >
          <Download className="w-4 h-4" />
          Download Template CSV
        </button>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      <form
        onSubmit={handleUpload}
        className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4"
      >
        <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-300 rounded-xl p-8 cursor-pointer hover:border-indigo-400 hover:bg-indigo-50/30 transition">
          <UploadCloud className="w-10 h-10 text-indigo-600 mb-2" />
          <span className="text-sm font-semibold text-slate-700">
            {file ? file.name : "Click to select a .csv or .xlsx file"}
          </span>
          <span className="text-xs text-slate-500 mt-1">
            Expected features: {schema?.all_features?.slice(0, 6).join(", ")}
            {schema?.all_features?.length > 6 ? "..." : ""}
          </span>
          <input
            type="file"
            accept=".csv,.xlsx,.xls"
            className="hidden"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
        </label>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={loading || !file}
            className="inline-flex items-center gap-2 px-6 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white font-semibold text-sm transition"
          >
            <FileSpreadsheet className="w-4 h-4" />
            {loading ? "Scoring File..." : "Run Batch Prediction"}
          </button>
        </div>
      </form>

      {data && (
        <div className="space-y-6">
          {(data.schema_report?.missing_columns?.length > 0 ||
            data.schema_report?.extra_columns?.length > 0) && (
            <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs space-y-1">
              <div className="flex items-center gap-1.5 font-semibold">
                <AlertTriangle className="w-4 h-4" />
                Schema Alignment Report
              </div>
              {data.schema_report.missing_columns.length > 0 && (
                <p>
                  Missing columns (filled with dataset median/mode defaults):{" "}
                  <strong>{data.schema_report.missing_columns.join(", ")}</strong>
                </p>
              )}
              {data.schema_report.extra_columns.length > 0 && (
                <p>
                  Extra columns ignored during scoring:{" "}
                  <strong>{data.schema_report.extra_columns.join(", ")}</strong>
                </p>
              )}
            </div>
          )}

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <p className="text-xs text-slate-500">Total Scored</p>
              <p className="text-2xl font-bold text-slate-900 mt-1">{data.summary.total}</p>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <p className="text-xs text-slate-500">Predicted Churn</p>
              <p className="text-2xl font-bold text-red-600 mt-1">
                {data.summary.churn_count} ({data.summary.churn_rate}%)
              </p>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <p className="text-xs text-slate-500">High Risk (&gt;{thresholds.high}%)</p>
              <p className="text-2xl font-bold text-red-600 mt-1">
                {data.summary.high_risk_count}
              </p>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <p className="text-xs text-slate-500">Avg Churn Prob</p>
              <p className="text-2xl font-bold text-orange-600 mt-1">
                {data.summary.avg_probability}%
              </p>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="font-semibold text-slate-900 text-sm">
                Batch Results ({data.results.length} rows)
              </h3>
              <button
                onClick={() => downloadCsv(data.csv_content, `${datasetId}_batch_results.csv`)}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
              >
                <Download className="w-4 h-4" />
                Download Results CSV
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Customer ID</th>
                    <th className="px-4 py-3">Profile Summary</th>
                    <th className="px-4 py-3">Churn</th>
                    <th className="px-4 py-3">Risk Level</th>
                    <th className="px-4 py-3">Retention Suggestion</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.results.slice(0, 100).map((row, i) => (
                    <tr key={i} className="hover:bg-slate-50">
                      <td className="px-4 py-3 font-medium text-slate-900">{row.customer_id}</td>
                      <td className="px-4 py-3 text-xs text-slate-600">{row.summary_text}</td>
                      <td className="px-4 py-3 font-semibold">
                        <span className={row.churn === "Yes" ? "text-red-600" : "text-emerald-600"}>
                          {row.churn}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <RiskBadge level={row.risk_level} probability={row.probability} />
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600 max-w-xs">
                        {row.retention_suggestion}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
