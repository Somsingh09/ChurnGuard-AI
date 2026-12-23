import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Lightbulb } from "lucide-react";
import { api } from "../api";

export default function FeatureImportancePage({ datasetId }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!datasetId) return;
    setError("");
    setData(null);
    api
      .getFeatureImportance(datasetId)
      .then(setData)
      .catch((err) => setError(err.message));
  }, [datasetId]);

  if (error) {
    return (
      <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
        {error}
      </div>
    );
  }

  if (!data) {
    return <div className="text-sm text-slate-500">Loading permutation feature importances...</div>;
  }

  const topFeatures = (data.feature_importance || []).slice(0, 15);
  const top3 = topFeatures.slice(0, 3).map((f) => `${f.feature} (${f.importance_pct}%)`);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Permutation Feature Importance</h2>
        <p className="text-sm text-slate-500">
          Measured directly on the held-out test set for <strong>{data.best_model}</strong> (ROC-AUC
          drop when each feature is shuffled).
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">
            Top Churn Drivers (% Relative Importance)
          </h3>
          <div className="h-96">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={topFeatures}
                layout="vertical"
                margin={{ top: 5, right: 25, left: 40, bottom: 5 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" tick={{ fontSize: 11 }} unit="%" />
                <YAxis
                  dataKey="feature"
                  type="category"
                  width={130}
                  tick={{ fontSize: 12, fill: "#334155" }}
                />
                <Tooltip formatter={(val) => [`${val}%`, "Importance"]} />
                <Bar dataKey="importance_pct" fill="#4f46e5" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="lg:col-span-4 space-y-4">
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <div className="flex items-center gap-2 font-semibold text-slate-900 text-sm">
              <Lightbulb className="w-4 h-4 text-amber-500" />
              Model-Grounded Takeaways
            </div>
            <p className="text-sm text-slate-600 bg-slate-50 border border-slate-200 rounded-lg p-3">
              The top 3 predictors in this dataset are:{" "}
              <strong className="text-slate-900">{top3.join(", ")}</strong>.
            </p>
            <p className="text-sm text-slate-600 bg-slate-50 border border-slate-200 rounded-lg p-3">
              Permutation importance evaluates real predictive impact on unseen test records rather
              than training split counts, preventing bias toward high-cardinality columns.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
