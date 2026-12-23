import React, { useEffect, useMemo, useState } from "react";
import { ArrowUpDown, Search } from "lucide-react";
import { api } from "../api";
import RiskBadge from "../components/RiskBadge";

export default function HighRiskPage({ datasetId, schema, thresholds }) {
  const [customers, setCustomers] = useState([]);
  const [search, setSearch] = useState("");
  const [sortKey, setSortKey] = useState("churn_probability");
  const [sortAsc, setSortAsc] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!datasetId) return;
    setLoading(true);
    setError("");
    api
      .getHighRisk(datasetId, { includeDataset: true, high: thresholds.high })
      .then((res) => setCustomers(res.customers || []))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [datasetId, thresholds.high]);

  const toggleSort = (key) => {
    if (sortKey === key) {
      setSortAsc(!sortAsc);
    } else {
      setSortKey(key);
      setSortAsc(false);
    }
  };

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = q
      ? customers.filter(
          (c) =>
            c.customer_id.toLowerCase().includes(q) ||
            (c.summary_text || "").toLowerCase().includes(q)
        )
      : customers;

    return [...list].sort((a, b) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      if (typeof av === "number" && typeof bv === "number") {
        return sortAsc ? av - bv : bv - av;
      }
      return sortAsc
        ? String(av).localeCompare(String(bv))
        : String(bv).localeCompare(String(av));
    });
  }, [customers, search, sortKey, sortAsc]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">High-Risk Customers</h2>
          <p className="text-sm text-slate-500">
            Customers with &gt;{thresholds.high}% churn probability in{" "}
            <span className="font-semibold">{schema?.name || datasetId}</span>.
          </p>
        </div>

        <div className="relative w-full sm:w-64">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search ID or attributes..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          />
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
                <SortableHeader label="Customer ID" k="customer_id" onSort={toggleSort} />
                <th className="px-4 py-3">Profile Summary</th>
                <SortableHeader
                  label={schema?.revenue_column || "Value"}
                  k="revenue_value"
                  onSort={toggleSort}
                />
                <SortableHeader label="Probability" k="churn_probability" onSort={toggleSort} />
                <th className="px-4 py-3">Top Factor</th>
                <th className="px-4 py-3">Recommended Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    Scoring high-risk customers...
                  </td>
                </tr>
              ) : filtered.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    No customers exceed the {thresholds.high}% risk threshold.
                  </td>
                </tr>
              ) : (
                filtered.map((c, idx) => (
                  <tr key={`${c.customer_id}-${idx}`} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-semibold text-slate-900">{c.customer_id}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{c.summary_text}</td>
                    <td className="px-4 py-3 text-slate-700">
                      {Number(c.revenue_value || 0).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">
                      <RiskBadge level="High" probability={c.churn_probability} />
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600 max-w-xs">
                      {c.top_factors?.[0] || "—"}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600 max-w-xs">
                      {c.retention_suggestion}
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

function SortableHeader({ label, k, onSort }) {
  return (
    <th
      onClick={() => onSort(k)}
      className="px-4 py-3 cursor-pointer select-none hover:text-slate-800"
    >
      <span className="inline-flex items-center gap-1">
        {label}
        <ArrowUpDown className="w-3 h-3" />
      </span>
    </th>
  );
}
