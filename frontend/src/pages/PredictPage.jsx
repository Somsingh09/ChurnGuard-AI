import React, { useEffect, useState } from "react";
import { Cell, Pie, PieChart, ResponsiveContainer } from "recharts";
import { Lightbulb, Play, Sliders, Sparkles } from "lucide-react";
import { api } from "../api";
import RiskBadge, { getRiskStyle } from "../components/RiskBadge";

export default function PredictPage({ datasetId, schema, thresholds }) {
  const [form, setForm] = useState({});
  const [customerId, setCustomerId] = useState("CUST-NEW");
  const [result, setResult] = useState(null);
  const [simForm, setSimForm] = useState({});
  const [simResult, setSimResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [simLoading, setSimLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!schema?.features) return;
    const defaults = {};
    schema.features.forEach((f) => {
      defaults[f.name] = f.default;
    });
    setForm(defaults);
    setSimForm(defaults);
    setResult(null);
    setSimResult(null);
  }, [datasetId, schema]);

  if (!schema?.features) {
    return <div className="text-sm text-slate-500">Loading dataset schema...</div>;
  }

  const handlePredict = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const payload = { ...form, customer_id: customerId };
      const res = await api.predict(datasetId, payload, {
        low: thresholds.low,
        high: thresholds.high,
        saveToHistory: true,
      });
      setResult(res);
      setSimForm(payload);
      setSimResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const runSimulation = async (updatedSim) => {
    setSimForm(updatedSim);
    setSimLoading(true);
    try {
      const res = await api.predict(
        datasetId,
        { ...updatedSim, customer_id: `${customerId}-WHATIF` },
        { low: thresholds.low, high: thresholds.high, saveToHistory: false }
      );
      setSimResult(res);
    } catch {
      // ignore transient simulator errors
    } finally {
      setSimLoading(false);
    }
  };

  const simFeatures = schema.features.slice(0, 4);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Predict Customer Churn</h2>
        <p className="text-sm text-slate-500">
          Dynamic form generated from <span className="font-semibold">{schema.name}</span>{" "}
          (Low &lt;{thresholds.low}%, Medium {thresholds.low}–{thresholds.high}%, High &gt;
          {thresholds.high}%).
        </p>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <form
          onSubmit={handlePredict}
          className="xl:col-span-7 bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-5"
        >
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-slate-900">Customer Attributes</h3>
            <div className="w-44">
              <input
                type="text"
                value={customerId}
                onChange={(e) => setCustomerId(e.target.value)}
                placeholder="Customer ID"
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {schema.features.map((f) => (
              <div key={f.name}>
                <label className="block text-xs font-medium text-slate-600 mb-1 truncate">
                  {f.name}
                </label>
                {f.kind === "categorical" ? (
                  <select
                    value={form[f.name] ?? f.default}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, [f.name]: e.target.value }))
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                  >
                    {f.unique_values.map((val) => (
                      <option key={val} value={val}>
                        {val}
                      </option>
                    ))}
                  </select>
                ) : (
                  <div className="space-y-1">
                    <input
                      type="number"
                      min={f.min}
                      max={f.max}
                      step={f.step}
                      value={form[f.name] ?? f.default}
                      onChange={(e) =>
                        setForm((prev) => ({ ...prev, [f.name]: Number(e.target.value) }))
                      }
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                    <input
                      type="range"
                      min={f.min}
                      max={f.max}
                      step={f.step}
                      value={form[f.name] ?? f.default}
                      onChange={(e) =>
                        setForm((prev) => ({ ...prev, [f.name]: Number(e.target.value) }))
                      }
                      className="w-full accent-indigo-600"
                    />
                  </div>
                )}
              </div>
            ))}
          </div>

          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 px-6 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white font-semibold text-sm transition"
          >
            <Play className="w-4 h-4" />
            {loading ? "Predicting..." : "Predict Churn"}
          </button>
        </form>

        <div className="xl:col-span-5 space-y-6">
          {result ? (
            <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-5">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs font-medium text-slate-500">
                    Customer: {result.customer_id}
                  </p>
                  <h3 className="text-xl font-bold text-slate-900 mt-0.5">
                    Churn Prediction:{" "}
                    <span className={result.churn === "Yes" ? "text-red-600" : "text-emerald-600"}>
                      {result.churn}
                    </span>
                  </h3>
                </div>
                <RiskBadge level={result.risk_level} />
              </div>

              <div className="h-44 relative flex flex-col items-center justify-center">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={[
                        { name: "Probability", value: result.probability },
                        { name: "Remaining", value: Math.max(0, 100 - result.probability) },
                      ]}
                      startAngle={180}
                      endAngle={0}
                      cx="50%"
                      cy="80%"
                      innerRadius={65}
                      outerRadius={90}
                      dataKey="value"
                      stroke="none"
                    >
                      <Cell fill={getRiskStyle(result.risk_level).hex} />
                      <Cell fill="#e2e8f0" />
                    </Pie>
                  </PieChart>
                </ResponsiveContainer>
                <div className="absolute bottom-4 text-center">
                  <p className="text-3xl font-extrabold text-slate-900">{result.probability}%</p>
                  <p className="text-xs text-slate-500">Churn Probability</p>
                </div>
              </div>

              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                  Top Contributing Factors
                </h4>
                <ul className="space-y-1.5">
                  {result.top_factors.map((factor, i) => (
                    <li
                      key={i}
                      className="text-sm text-slate-700 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2"
                    >
                      {factor}
                    </li>
                  ))}
                </ul>
              </div>

              <div className="p-4 rounded-xl bg-indigo-50 border border-indigo-200">
                <div className="flex items-center gap-2 text-indigo-800 font-semibold text-xs uppercase tracking-wider mb-1">
                  <Lightbulb className="w-4 h-4" />
                  Retention Action
                </div>
                <p className="text-sm text-indigo-950">{result.retention_suggestion}</p>
              </div>
            </div>
          ) : (
            <div className="bg-white rounded-xl border border-dashed border-slate-300 p-8 text-center text-slate-500">
              <Sparkles className="w-8 h-8 mx-auto mb-2 text-indigo-500" />
              <p className="font-medium text-slate-700">Ready to Predict</p>
              <p className="text-sm mt-1">
                Adjust any fields and click Predict Churn to inspect probability, drivers, and
                run What-If simulations.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Dynamic What-If Simulator */}
      {result && simResult && (
        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Sliders className="w-5 h-5 text-indigo-600" />
              <div>
                <h3 className="font-semibold text-slate-900">What-If Retention Simulator</h3>
                <p className="text-xs text-slate-500">
                  Simulate attribute changes in real time without saving to history.
                </p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <span className="text-xs text-slate-500">
                Baseline: <strong>{result.probability}%</strong>
              </span>
              <span className="text-slate-300">→</span>
              <RiskBadge level={simResult.risk_level} probability={simResult.probability} />
              {simLoading && <span className="text-xs text-indigo-600">Updating...</span>}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 pt-2">
            {simFeatures.map((f) => (
              <div key={f.name}>
                <label className="block text-xs font-medium text-slate-600 mb-1 truncate">
                  {f.name}
                  {f.kind === "numeric" ? `: ${simForm[f.name]}` : ""}
                </label>
                {f.kind === "categorical" ? (
                  <select
                    value={simForm[f.name] ?? f.default}
                    onChange={(e) =>
                      runSimulation({ ...simForm, [f.name]: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                  >
                    {f.unique_values.map((val) => (
                      <option key={val} value={val}>
                        {val}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    type="range"
                    min={f.min}
                    max={f.max}
                    step={f.step}
                    value={simForm[f.name] ?? f.default}
                    onChange={(e) =>
                      runSimulation({ ...simForm, [f.name]: Number(e.target.value) })
                    }
                    className="w-full accent-indigo-600"
                  />
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
