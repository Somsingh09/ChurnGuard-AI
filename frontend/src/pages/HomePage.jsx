import React from "react";
import {
  ArrowRight,
  BarChart3,
  BrainCircuit,
  Database,
  ShieldCheck,
  UploadCloud,
  UserCheck,
} from "lucide-react";

export default function HomePage({ onNavigate, activeDataset, thresholds }) {
  const features = [
    {
      title: "Upload Any Churn Dataset",
      desc: "Drag-and-drop CSV or Excel (.xlsx), auto-detect target/ID/feature columns, review data quality, and auto-train 4 ML models.",
      icon: UploadCloud,
      page: "upload",
      color: "bg-indigo-50 text-indigo-600",
    },
    {
      title: "Real-Time Analytics Dashboard",
      desc: "Dynamic KPIs, revenue at risk, categorical & binned numeric churn charts, correlation heatmap, and plain-English insights.",
      icon: BarChart3,
      page: "dashboard",
      color: "bg-emerald-50 text-emerald-600",
    },
    {
      title: "Dynamic Prediction & What-If",
      desc: "Auto-generated form from your dataset's schema with gauge chart, permutation-grounded drivers, and live What-If simulator.",
      icon: UserCheck,
      page: "predict",
      color: "bg-orange-50 text-orange-600",
    },
    {
      title: "Model Diagnostics & Calibration",
      desc: "Compare Logistic Regression, Decision Tree, Random Forest, and Gradient Boosting with ROC, PR, Gains, and Threshold curves.",
      icon: BrainCircuit,
      page: "performance",
      color: "bg-purple-50 text-purple-600",
    },
  ];

  return (
    <div className="space-y-8">
      <div className="rounded-2xl bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 text-white p-8 shadow-lg">
        <div className="max-w-3xl space-y-4">
          <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-indigo-500/20 text-indigo-200 border border-indigo-400/30">
            <ShieldCheck className="w-3.5 h-3.5" />
            Universal Multi-Dataset Churn Platform
          </span>
          <h2 className="text-3xl sm:text-4xl font-bold tracking-tight">
            Customer Churn Prediction System
          </h2>
          <p className="text-slate-300 text-base leading-relaxed">
            Upload any telecom, banking, SaaS, or employee attrition dataset—automatically clean,
            train balanced ML pipelines, explore real data-driven analytics, and predict churn risk
            with actionable retention recommendations.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <button
              onClick={() => onNavigate("upload")}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-sm transition"
            >
              Upload Dataset
              <ArrowRight className="w-4 h-4" />
            </button>
            <button
              onClick={() => onNavigate("dashboard")}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-white/10 hover:bg-white/20 text-white font-semibold text-sm transition"
            >
              Open Analytics Dashboard
            </button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <p className="text-xs font-medium text-slate-500 uppercase tracking-wider">
            Active Dataset
          </p>
          <p className="text-lg font-bold text-slate-900 mt-1 truncate">
            {activeDataset?.name || "IBM Telco Customer Churn"}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            {activeDataset?.rows ? `${activeDataset.rows.toLocaleString()} rows • ` : ""}
            {activeDataset?.churn_rate_pct ? `${activeDataset.churn_rate_pct}% churn` : "Ready"}
          </p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <p className="text-xs font-medium text-slate-500 uppercase tracking-wider">Best Model</p>
          <p className="text-lg font-bold text-indigo-600 mt-1">
            {activeDataset?.best_model || "Auto-Selected Pipeline"}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            {activeDataset?.best_roc_auc
              ? `Test ROC-AUC: ${(activeDataset.best_roc_auc * 100).toFixed(1)}%`
              : "Stratified CV + Balanced Weights"}
          </p>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <p className="text-xs font-medium text-slate-500 uppercase tracking-wider">
            Risk Thresholds
          </p>
          <div className="flex items-center gap-2 mt-2">
            <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
              Low &lt;{thresholds.low}%
            </span>
            <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-orange-50 text-orange-700 border border-orange-200">
              Med {thresholds.low}–{thresholds.high}%
            </span>
            <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-red-50 text-red-700 border border-red-200">
              High &gt;{thresholds.high}%
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-2">Adjustable in Top Bar Settings</p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {features.map((f) => {
          const Icon = f.icon;
          return (
            <button
              key={f.page}
              onClick={() => onNavigate(f.page)}
              className="text-left bg-white rounded-xl border border-slate-200 p-5 shadow-sm hover:border-indigo-300 hover:shadow-md transition group"
            >
              <div className="flex items-start gap-4">
                <div className={`p-3 rounded-xl ${f.color}`}>
                  <Icon className="w-5 h-5" />
                </div>
                <div className="flex-1">
                  <div className="flex items-center justify-between">
                    <h4 className="font-semibold text-slate-900 group-hover:text-indigo-600 transition">
                      {f.title}
                    </h4>
                    <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-indigo-600 transition" />
                  </div>
                  <p className="text-sm text-slate-600 mt-1">{f.desc}</p>
                </div>
              </div>
            </button>
          );
        })}
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-slate-100 text-slate-700">
            <Database className="w-5 h-5" />
          </div>
          <div>
            <p className="font-semibold text-slate-900 text-sm">
              B.Tech CSE Mini Project • Maa Pateshwari Devi, Rajkiya Engineering College (AKTU)
            </p>
            <p className="text-xs text-slate-500">
              Team: Som Singh, Savita Kumari, Sonali Singh • Guide: Mr. Ankit Kumar Bharti (Assistant Professor)
            </p>
          </div>
        </div>
        <button
          onClick={() => onNavigate("about")}
          className="px-4 py-2 rounded-lg border border-slate-300 text-slate-700 hover:bg-slate-50 text-xs font-semibold shrink-0"
        >
          View Team Info
        </button>
      </div>
    </div>
  );
}
