import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Award, Sliders } from "lucide-react";
import { api } from "../api";

const MODEL_COLORS = {
  "Logistic Regression": "#4f46e5",
  "Decision Tree": "#f97316",
  "Random Forest": "#10b981",
  "Gradient Boosting": "#ec4899",
};

export default function ModelPerformancePage({ datasetId }) {
  const [metrics, setMetrics] = useState(null);
  const [selectedModel, setSelectedModel] = useState("");
  const [thresholdPct, setThresholdPct] = useState(50);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!datasetId) return;
    setError("");
    setMetrics(null);
    api
      .getMetrics(datasetId)
      .then((res) => {
        setMetrics(res);
        setSelectedModel(res.best_model);
      })
      .catch((err) => setError(err.message));
  }, [datasetId]);

  if (error) {
    return (
      <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
        {error}
      </div>
    );
  }

  if (!metrics) {
    return <div className="text-sm text-slate-500">Loading real test-set metrics...</div>;
  }

  const modelNames = Object.keys(metrics.models || {});
  const activeMetrics = metrics.models?.[selectedModel] || metrics.models?.[metrics.best_model];

  // Find nearest threshold trade-off row
  const tradeoffs = metrics.threshold_tradeoffs || [];
  const thrRow =
    tradeoffs.reduce(
      (best, row) =>
        !best || Math.abs(row.threshold - thresholdPct) < Math.abs(best.threshold - thresholdPct)
          ? row
          : best,
      null
    ) || null;

  const cm = thrRow
    ? [
        [thrRow.tn, thrRow.fp],
        [thrRow.fn, thrRow.tp],
      ]
    : activeMetrics?.confusion_matrix || [
        [0, 0],
        [0, 0],
      ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Model Performance &amp; Diagnostics</h2>
          <p className="text-sm text-slate-500">
            Real held-out test set ({metrics.test_samples?.toLocaleString()} samples,{" "}
            {metrics.cv_folds}-fold CV) for{" "}
            <span className="font-semibold text-slate-700">{metrics.dataset_name}</span>.
          </p>
        </div>
        <div className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-700 text-xs font-semibold">
          <Award className="w-4 h-4" />
          Best Model: {metrics.best_model}
        </div>
      </div>

      {/* Comparison Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-5 py-3.5">Algorithm</th>
                <th className="px-5 py-3.5">Accuracy</th>
                <th className="px-5 py-3.5">Precision</th>
                <th className="px-5 py-3.5">Recall</th>
                <th className="px-5 py-3.5">F1-Score</th>
                <th className="px-5 py-3.5">ROC-AUC</th>
                <th className="px-5 py-3.5">PR-AUC</th>
                <th className="px-5 py-3.5">CV ROC-AUC</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {modelNames.map((name) => {
                const m = metrics.models[name];
                const isBest = name === metrics.best_model;
                return (
                  <tr
                    key={name}
                    onClick={() => setSelectedModel(name)}
                    className={`cursor-pointer transition ${
                      selectedModel === name ? "bg-indigo-50/60" : "hover:bg-slate-50"
                    }`}
                  >
                    <td className="px-5 py-3.5 font-semibold text-slate-900 flex items-center gap-2">
                      {name}
                      {isBest && (
                        <span className="px-2 py-0.5 text-[10px] rounded-full bg-indigo-600 text-white font-semibold">
                          BEST
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3.5">{(m.accuracy * 100).toFixed(2)}%</td>
                    <td className="px-5 py-3.5">{(m.precision * 100).toFixed(2)}%</td>
                    <td className="px-5 py-3.5">{(m.recall * 100).toFixed(2)}%</td>
                    <td className="px-5 py-3.5">{(m.f1_score * 100).toFixed(2)}%</td>
                    <td className="px-5 py-3.5 font-bold text-indigo-600">
                      {(m.roc_auc * 100).toFixed(2)}%
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">
                      {((m.pr_auc || 0) * 100).toFixed(2)}%
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">
                      {(m.cv_roc_auc * 100).toFixed(2)}%
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* ROC Curve + Precision-Recall Curve */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">ROC Curves Comparison</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart margin={{ top: 5, right: 15, left: -10, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis
                  dataKey="fpr"
                  type="number"
                  domain={[0, 1]}
                  tick={{ fontSize: 11 }}
                  label={{ value: "False Positive Rate", position: "insideBottom", offset: -2, fontSize: 11 }}
                />
                <YAxis
                  dataKey="tpr"
                  type="number"
                  domain={[0, 1]}
                  tick={{ fontSize: 11 }}
                  label={{ value: "True Positive Rate", angle: -90, position: "insideLeft", fontSize: 11 }}
                />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                {modelNames.map((name) => (
                  <Line
                    key={name}
                    data={metrics.models[name].roc_curve || []}
                    dataKey="tpr"
                    name={`${name} (${(metrics.models[name].roc_auc * 100).toFixed(1)}%)`}
                    stroke={MODEL_COLORS[name] || "#64748b"}
                    strokeWidth={2}
                    dot={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">Precision–Recall Curves</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart margin={{ top: 5, right: 15, left: -10, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis
                  dataKey="recall"
                  type="number"
                  domain={[0, 1]}
                  tick={{ fontSize: 11 }}
                  label={{ value: "Recall", position: "insideBottom", offset: -2, fontSize: 11 }}
                />
                <YAxis
                  dataKey="precision"
                  type="number"
                  domain={[0, 1]}
                  tick={{ fontSize: 11 }}
                  label={{ value: "Precision", angle: -90, position: "insideLeft", fontSize: 11 }}
                />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                {modelNames.map((name) => (
                  <Line
                    key={name}
                    data={metrics.models[name].pr_curve || []}
                    dataKey="precision"
                    name={`${name} (AP ${((metrics.models[name].pr_auc || 0) * 100).toFixed(1)}%)`}
                    stroke={MODEL_COLORS[name] || "#64748b"}
                    strokeWidth={2}
                    dot={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Threshold Trade-Off Slider + Confusion Matrix + Probability Histogram */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold text-slate-900 text-sm">
              <Sliders className="w-4 h-4 text-indigo-600" />
              Threshold Trade-off ({metrics.best_model})
            </div>
            <span className="text-xs font-bold text-indigo-600">{thresholdPct}%</span>
          </div>

          <input
            type="range"
            min={10}
            max={90}
            step={5}
            value={thresholdPct}
            onChange={(e) => setThresholdPct(Number(e.target.value))}
            className="w-full accent-indigo-600"
          />

          {thrRow && (
            <div className="grid grid-cols-4 gap-2 text-center text-xs">
              <div className="p-2 rounded bg-slate-50 border border-slate-200">
                <p className="text-slate-500">Accuracy</p>
                <p className="font-bold text-slate-900">{(thrRow.accuracy * 100).toFixed(1)}%</p>
              </div>
              <div className="p-2 rounded bg-slate-50 border border-slate-200">
                <p className="text-slate-500">Precision</p>
                <p className="font-bold text-indigo-600">{(thrRow.precision * 100).toFixed(1)}%</p>
              </div>
              <div className="p-2 rounded bg-slate-50 border border-slate-200">
                <p className="text-slate-500">Recall</p>
                <p className="font-bold text-orange-600">{(thrRow.recall * 100).toFixed(1)}%</p>
              </div>
              <div className="p-2 rounded bg-slate-50 border border-slate-200">
                <p className="text-slate-500">F1</p>
                <p className="font-bold text-emerald-600">{(thrRow.f1_score * 100).toFixed(1)}%</p>
              </div>
            </div>
          )}

          <div className="grid grid-cols-2 gap-3 pt-1">
            <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-center">
              <p className="text-xs font-medium text-emerald-700">True Negative</p>
              <p className="text-xl font-bold text-emerald-900 mt-0.5">{cm[0][0]}</p>
            </div>
            <div className="rounded-xl bg-orange-50 border border-orange-200 p-3 text-center">
              <p className="text-xs font-medium text-orange-700">False Positive</p>
              <p className="text-xl font-bold text-orange-900 mt-0.5">{cm[0][1]}</p>
            </div>
            <div className="rounded-xl bg-red-50 border border-red-200 p-3 text-center">
              <p className="text-xs font-medium text-red-700">False Negative</p>
              <p className="text-xl font-bold text-red-900 mt-0.5">{cm[1][0]}</p>
            </div>
            <div className="rounded-xl bg-indigo-50 border border-indigo-200 p-3 text-center">
              <p className="text-xs font-medium text-indigo-700">True Positive</p>
              <p className="text-xl font-bold text-indigo-900 mt-0.5">{cm[1][1]}</p>
            </div>
          </div>
        </div>

        <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">
            Predicted Probability Distribution (Test Set)
          </h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={metrics.probability_histogram || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="bin" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Bar dataKey="retained" name="Actual Retained" fill="#10B981" radius={[3, 3, 0, 0]} />
                <Bar dataKey="churned" name="Actual Churned" fill="#EF4444" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Cumulative Gains / Lift + Calibration Curve */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">
            Cumulative Gains Chart (Targeting Efficiency)
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={metrics.cumulative_gains || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="pct_customers" unit="%" tick={{ fontSize: 11 }} />
                <YAxis unit="%" tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Line
                  dataKey="model_gain"
                  name={`${metrics.best_model} Gain (%)`}
                  stroke="#4f46e5"
                  strokeWidth={2.5}
                />
                <Line
                  dataKey="random_gain"
                  name="Random Baseline (%)"
                  stroke="#94a3b8"
                  strokeDasharray="4 4"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">
            Probability Calibration Curve
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={metrics.calibration_curve || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis
                  dataKey="mean_predicted"
                  type="number"
                  domain={[0, 100]}
                  unit="%"
                  tick={{ fontSize: 11 }}
                />
                <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Line
                  dataKey="fraction_positive"
                  name="Observed Churn (%)"
                  stroke="#10b981"
                  strokeWidth={2.5}
                />
                <Line
                  dataKey="perfect"
                  name="Perfect Calibration"
                  stroke="#94a3b8"
                  strokeDasharray="4 4"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
