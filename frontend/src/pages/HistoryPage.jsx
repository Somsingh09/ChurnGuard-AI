import React, { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api } from "../api";
import RiskBadge from "../components/RiskBadge";

export default function HistoryPage({ datasetId }) {
  const [history, setHistory] = useState([]);
  const [riskFilter, setRiskFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchHistory = () => {
    if (!datasetId) return;
    setLoading(true);
    setError("");
    api
      .getHistory(datasetId, riskFilter)
      .then((res) => setHistory(res.history || []))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchHistory();
  }, [datasetId, riskFilter]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Prediction History</h2>
          <p className="text-sm text-slate-500">
            Single and batch predictions persisted in SQLite for the active dataset.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={riskFilter}
            onChange={(e) => setRiskFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="">All Risk Levels</option>
            <option value="High">High Risk</option>
            <option value="Medium">Medium Risk</option>
            <option value="Low">Low Risk</option>
          </select>
          <button
            onClick={fetchHistory}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-sm font-medium text-slate-700"
          >
            <RefreshCw className="w-4 h-4" />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">ID</th>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Profile Summary</th>
                <th className="px-4 py-3">Churn</th>
                <th className="px-4 py-3">Risk</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    Loading prediction history...
                  </td>
                </tr>
              ) : history.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    No predictions recorded yet for this dataset.
                  </td>
                </tr>
              ) : (
                history.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 text-slate-400">#{item.id}</td>
                    <td className="px-4 py-3 font-semibold text-slate-900">{item.customer_id}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{item.summary_text}</td>
                    <td className="px-4 py-3 font-semibold">
                      <span
                        className={
                          item.churn_prediction === "Yes" ? "text-red-600" : "text-emerald-600"
                        }
                      >
                        {item.churn_prediction}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <RiskBadge level={item.risk_level} probability={item.churn_probability} />
                    </td>
                    <td className="px-4 py-3">
                      <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-600 text-xs capitalize">
                        {item.source}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500">
                      {new Date(item.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
