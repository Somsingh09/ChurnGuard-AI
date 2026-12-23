import React from "react";
import {
  Home,
  UploadCloud,
  LayoutDashboard,
  UserCheck,
  FileSpreadsheet,
  BarChart3,
  Layers,
  AlertTriangle,
  History,
  Info,
  ShieldAlert,
  X,
} from "lucide-react";

export const NAV_ITEMS = [
  { id: "home", label: "Home", icon: Home },
  { id: "upload", label: "Upload Dataset", icon: UploadCloud },
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "predict", label: "Predict Customer", icon: UserCheck },
  { id: "batch", label: "Batch Prediction", icon: FileSpreadsheet },
  { id: "performance", label: "Model Performance", icon: BarChart3 },
  { id: "importance", label: "Feature Importance", icon: Layers },
  { id: "high-risk", label: "High-Risk Customers", icon: AlertTriangle },
  { id: "history", label: "Prediction History", icon: History },
  { id: "about", label: "About", icon: Info },
];

export default function Sidebar({ activePage, onNavigate, apiOnline, mobileOpen, onCloseMobile }) {
  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-slate-900/50 z-30 lg:hidden"
          onClick={onCloseMobile}
        />
      )}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-64 bg-slate-900 text-slate-100 flex flex-col shrink-0 transition-transform duration-200 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="px-5 py-5 border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-lg bg-indigo-600 text-white">
              <ShieldAlert className="w-5 h-5" />
            </div>
            <div>
              <h1 className="font-bold text-base tracking-tight text-white">ChurnGuard AI</h1>
              <p className="text-[11px] text-slate-400">Universal Churn Platform</p>
            </div>
          </div>
          <button
            onClick={onCloseMobile}
            className="lg:hidden p-1 text-slate-400 hover:text-white"
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activePage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  onNavigate(item.id);
                  onCloseMobile();
                }}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800">
          <div className="flex items-center gap-2 text-xs">
            <span
              className={`w-2 h-2 rounded-full ${
                apiOnline ? "bg-emerald-400 animate-pulse" : "bg-red-400"
              }`}
            />
            <span className="text-slate-300">
              Backend API: {apiOnline ? "Connected" : "Offline"}
            </span>
          </div>
        </div>
      </aside>
    </>
  );
}
