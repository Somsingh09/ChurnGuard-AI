import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  DollarSign,
  Filter,
  Lightbulb,
  Percent,
  RotateCcw,
  ShieldAlert,
  UserCheck,
  UserMinus,
  Users,
} from "lucide-react";
import { api } from "../api";

function ChurnTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  const row = payload[0]?.payload;
  return (
    <div className="bg-white border border-slate-200 rounded-lg p-3 shadow-md text-xs space-y-1">
      <p className="font-semibold text-slate-900">{label}</p>
      <p className="text-slate-600">Sample Size: n={row?.total?.toLocaleString()}</p>
      <p className="text-red-600">
        Churned: {row?.churned?.toLocaleString()} ({row?.churn_rate}%)
      </p>
      <p className="text-emerald-600">Retained: {row?.retained?.toLocaleString()}</p>
    </div>
  );
}

export default function DashboardPage({ datasetId, thresholds }) {
  const [catFilters, setCatFilters] = useState({});
  const [numFilters, setNumFilters] = useState({});
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    setCatFilters({});
    setNumFilters({});
  }, [datasetId]);

  useEffect(() => {
    if (!datasetId) return;
    let active = true;
    setLoading(true);
    setError("");
    api
      .getAnalytics(datasetId, {
        cat_filters: catFilters,
        num_filters: numFilters,
        high_threshold: thresholds.high,
      })
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [datasetId, catFilters, numFilters, thresholds.high]);

  const resetFilters = () => {
    setCatFilters({});
    setNumFilters({});
  };

  const kpis = data?.kpis || {};
  const catOpts = data?.filter_options?.categorical || {};
  const numOpts = data?.filter_options?.numeric || [];
  const corr = data?.correlation || { columns: [], matrix: [] };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Analytics Dashboard</h2>
          <p className="text-sm text-slate-500">
            Real-time, data-driven KPIs and segment breakdowns for{" "}
            <span className="font-semibold text-slate-700">
              {data?.dataset_name || datasetId}
            </span>
            {data?.sampled_for_charts ? " (charts sampled to 100k rows)" : ""}
          </p>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-4 gap-6">
        {/* Dynamic Filter Sidebar */}
        <div className="xl:col-span-1 bg-white rounded-xl border border-slate-200 p-5 shadow-sm h-fit space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold text-slate-900 text-sm">
              <Filter className="w-4 h-4 text-indigo-600" />
              Dynamic Filters
            </div>
            <button
              onClick={resetFilters}
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700"
            >
              <RotateCcw className="w-3 h-3" />
              Reset
            </button>
          </div>

          <div className="space-y-3">
            {Object.entries(catOpts)
              .slice(0, 6)
              .map(([col, vals]) => (
                <div key={col}>
                  <label className="block text-xs font-medium text-slate-600 mb-1">{col}</label>
                  <select
                    value={catFilters[col] || "All"}
                    onChange={(e) =>
                      setCatFilters((prev) => ({ ...prev, [col]: e.target.value }))
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
                  >
                    <option value="All">All</option>
                    {vals.map((v) => (
                      <option key={v} value={v}>
                        {v}
                      </option>
                    ))}
                  </select>
                </div>
              ))}

            {numOpts.slice(0, 2).map((nf) => (
              <div key={nf.name} className="pt-1 border-t border-slate-100">
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  {nf.name} Range ({nf.min} – {nf.max})
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="number"
                    placeholder={`Min (${nf.min})`}
                    value={numFilters[nf.name]?.min ?? ""}
                    onChange={(e) =>
                      setNumFilters((prev) => ({
                        ...prev,
                        [nf.name]: {
                          ...prev[nf.name],
                          min: e.target.value === "" ? null : Number(e.target.value),
                        },
                      }))
                    }
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                  />
                  <input
                    type="number"
                    placeholder={`Max (${nf.max})`}
                    value={numFilters[nf.name]?.max ?? ""}
                    onChange={(e) =>
                      setNumFilters((prev) => ({
                        ...prev,
                        [nf.name]: {
                          ...prev[nf.name],
                          max: e.target.value === "" ? null : Number(e.target.value),
                        },
                      }))
                    }
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Main KPIs + Insights + Charts */}
        <div className="xl:col-span-3 space-y-6">
          {/* KPI Row */}
          <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
            <KpiCard
              label="Total Customers"
              value={loading ? null : (kpis.total_customers ?? 0).toLocaleString()}
              icon={Users}
              color="text-indigo-600"
            />
            <KpiCard
              label="Churned Customers"
              value={loading ? null : (kpis.churned_customers ?? 0).toLocaleString()}
              icon={UserMinus}
              color="text-red-600"
            />
            <KpiCard
              label="Retained Customers"
              value={loading ? null : (kpis.retained_customers ?? 0).toLocaleString()}
              icon={UserCheck}
              color="text-emerald-600"
            />
            <KpiCard
              label="Churn Rate"
              value={loading ? null : `${kpis.churn_rate ?? 0}%`}
              icon={Percent}
              color="text-orange-600"
            />
            <KpiCard
              label={`Avg ${data?.revenue_column || "Revenue"}`}
              value={loading ? null : Number(kpis.avg_revenue ?? 0).toLocaleString()}
              icon={DollarSign}
              color="text-slate-800"
            />
            <KpiCard
              label={`Revenue at Risk (>${thresholds.high}%)`}
              value={loading ? null : Number(kpis.revenue_at_risk ?? 0).toLocaleString()}
              sub={
                loading
                  ? ""
                  : `${(kpis.high_risk_predicted ?? 0).toLocaleString()} predicted high-risk`
              }
              icon={ShieldAlert}
              color="text-red-600"
            />
          </div>

          {/* Plain-English Automated Insights */}
          {data?.insights?.length > 0 && (
            <div className="bg-indigo-50 border border-indigo-200 rounded-xl p-4 space-y-2">
              <div className="flex items-center gap-2 text-indigo-900 font-semibold text-xs uppercase tracking-wider">
                <Lightbulb className="w-4 h-4 text-amber-500" />
                Automated Data Insights
              </div>
              <ul className="grid grid-cols-1 md:grid-cols-2 gap-2">
                {data.insights.map((ins, i) => (
                  <li
                    key={i}
                    className="text-xs text-indigo-950 bg-white/80 rounded-lg px-3 py-2 border border-indigo-100"
                  >
                    {ins}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Empty state */}
          {!loading && kpis.total_customers === 0 && (
            <div className="bg-white rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
              No records match the current filters. Click Reset to view all customers.
            </div>
          )}

          {/* Categorical Churn Rate Charts */}
          {data?.categorical_charts?.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {data.categorical_charts.map((chart) => (
                <div
                  key={chart.column}
                  className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm"
                >
                  <h3 className="text-sm font-semibold text-slate-900 mb-3">
                    Churn Rate by {chart.column}
                  </h3>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={chart.items}
                        margin={{ top: 5, right: 10, left: -10, bottom: 5 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis
                          dataKey="name"
                          tick={{ fontSize: 11, fill: "#475569" }}
                          interval={0}
                          angle={chart.items.length > 3 ? -12 : 0}
                          textAnchor={chart.items.length > 3 ? "end" : "middle"}
                          height={chart.items.length > 3 ? 45 : 28}
                        />
                        <YAxis unit="%" tick={{ fontSize: 11, fill: "#475569" }} />
                        <Tooltip content={<ChurnTooltip />} />
                        <Bar
                          dataKey="churn_rate"
                          name="Churn Rate (%)"
                          fill="#EF4444"
                          radius={[4, 4, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Numeric Binned Churn Charts */}
          {data?.numeric_binned_charts?.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {data.numeric_binned_charts.map((chart) => (
                <div
                  key={chart.column}
                  className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm"
                >
                  <h3 className="text-sm font-semibold text-slate-900 mb-3">
                    Churn Rate by {chart.column} (Quantile Bins)
                  </h3>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={chart.items}
                        margin={{ top: 5, right: 10, left: -10, bottom: 5 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="name" tick={{ fontSize: 10, fill: "#475569" }} />
                        <YAxis unit="%" tick={{ fontSize: 11, fill: "#475569" }} />
                        <Tooltip content={<ChurnTooltip />} />
                        <Bar
                          dataKey="churn_rate"
                          name="Churn Rate (%)"
                          fill="#F97316"
                          radius={[4, 4, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Churned vs Retained Distributions */}
          {data?.distributions?.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {data.distributions.slice(0, 2).map((dist) => (
                <div
                  key={dist.column}
                  className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm"
                >
                  <h3 className="text-sm font-semibold text-slate-900 mb-3">
                    {dist.column} Distribution: Churned vs Retained
                  </h3>
                  <div className="h-60">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={dist.bins} margin={{ top: 5, right: 10, left: -15, bottom: 5 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="range" tick={{ fontSize: 10 }} />
                        <YAxis tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Legend wrapperStyle={{ fontSize: "12px" }} />
                        <Bar dataKey="retained" name="Retained" fill="#10B981" radius={[3, 3, 0, 0]} />
                        <Bar dataKey="churned" name="Churned" fill="#EF4444" radius={[3, 3, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Top Categories Driving Churn + Correlation Heatmap */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {data?.top_drivers?.length > 0 && (
              <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
                <h3 className="text-sm font-semibold text-slate-900 mb-3">
                  Top Categories Driving Churn
                </h3>
                <div className="space-y-2">
                  {data.top_drivers.map((d, i) => (
                    <div
                      key={i}
                      className="flex items-center justify-between text-xs p-2.5 rounded-lg bg-slate-50 border border-slate-200"
                    >
                      <div>
                        <span className="font-semibold text-slate-900">{d.column}: </span>
                        <span className="text-slate-700">{d.category}</span>
                        <span className="text-slate-400 ml-1">(n={d.total.toLocaleString()})</span>
                      </div>
                      <span className="font-bold text-red-600 shrink-0">
                        {d.churn_rate}% ({d.lift}x)
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {corr.columns.length > 0 && (
              <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200 p-5 shadow-sm overflow-x-auto">
                <h3 className="text-sm font-semibold text-slate-900 mb-3">
                  Numeric Correlation Heatmap
                </h3>
                <table className="w-full text-[11px] text-center border-collapse">
                  <thead>
                    <tr>
                      <th className="p-1.5 text-left text-slate-500">Feature</th>
                      {corr.columns.map((c) => (
                        <th key={c} className="p-1.5 text-slate-600 font-medium truncate max-w-[75px]">
                          {c}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {corr.matrix.map((row) => (
                      <tr key={row.row}>
                        <td className="p-1.5 text-left font-medium text-slate-700 truncate max-w-[100px]">
                          {row.row}
                        </td>
                        {row.values.map((val, j) => {
                          const intensity = Math.min(Math.abs(val), 1);
                          const bg =
                            val >= 0
                              ? `rgba(79, 70, 229, ${0.12 + intensity * 0.55})`
                              : `rgba(239, 68, 68, ${0.12 + intensity * 0.55})`;
                          return (
                            <td
                              key={j}
                              style={{ backgroundColor: bg }}
                              className="p-1.5 border border-white rounded font-semibold text-slate-900"
                            >
                              {val.toFixed(2)}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function KpiCard({ label, value, sub, icon: Icon, color }) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
      <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
        <span className="truncate">{label}</span>
        <Icon className={`w-4 h-4 shrink-0 ${color}`} />
      </div>
      {value === null ? (
        <div className="h-7 w-24 bg-slate-200 animate-pulse rounded mt-2" />
      ) : (
        <p className={`text-2xl font-bold mt-2 ${color}`}>{value}</p>
      )}
      {sub && <p className="text-[11px] text-slate-400 mt-0.5">{sub}</p>}
    </div>
  );
}
