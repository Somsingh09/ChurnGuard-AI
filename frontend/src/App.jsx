import React, { useCallback, useEffect, useRef, useState } from "react";
import { Database, Loader2, Menu, RefreshCw, Settings, UploadCloud, X } from "lucide-react";
import { api } from "./api";
import Sidebar from "./components/Sidebar";
import HomePage from "./pages/HomePage";
import UploadDatasetPage from "./pages/UploadDatasetPage";
import DashboardPage from "./pages/DashboardPage";
import PredictPage from "./pages/PredictPage";
import BatchPage from "./pages/BatchPage";
import ModelPerformancePage from "./pages/ModelPerformancePage";
import FeatureImportancePage from "./pages/FeatureImportancePage";
import HighRiskPage from "./pages/HighRiskPage";
import HistoryPage from "./pages/HistoryPage";
import AboutPage from "./pages/AboutPage";

export default function App() {
  const [activePage, setActivePage] = useState("home");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [apiOnline, setApiOnline] = useState(false);

  const [datasets, setDatasets] = useState([]);
  const [activeDatasetId, setActiveDatasetId] = useState("telco_sample");
  const [schema, setSchema] = useState(null);
  const [retraining, setRetraining] = useState(false);

  const [settingsOpen, setSettingsOpen] = useState(false);
  const [thresholds, setThresholds] = useState(() => {
    try {
      const saved = localStorage.getItem("churn_thresholds");
      return saved ? JSON.parse(saved) : { low: 30, high: 60 };
    } catch {
      return { low: 30, high: 60 };
    }
  });

  const retrainTimerRef = useRef(null);

  const refreshDatasets = useCallback(async (selectId = null) => {
    try {
      const res = await api.getDatasets();
      const list = res.datasets || [];
      setDatasets(list);
      setApiOnline(true);
      if (selectId) {
        setActiveDatasetId(selectId);
      } else if (list.length > 0) {
        setActiveDatasetId((prev) =>
          list.some((d) => d.dataset_id === prev) ? prev : list[0].dataset_id
        );
      }
    } catch {
      setApiOnline(false);
    }
  }, []);

  useEffect(() => {
    api
      .health()
      .then(() => setApiOnline(true))
      .catch(() => setApiOnline(false));
    refreshDatasets();
    return () => {
      if (retrainTimerRef.current) clearInterval(retrainTimerRef.current);
    };
  }, [refreshDatasets]);

  useEffect(() => {
    if (!activeDatasetId) return;
    api
      .getSchema(activeDatasetId)
      .then(setSchema)
      .catch(() => setSchema(null));
  }, [activeDatasetId]);

  const handleRetrain = async () => {
    if (!activeDatasetId || retraining) return;
    const targetId = activeDatasetId;
    setRetraining(true);
    if (retrainTimerRef.current) clearInterval(retrainTimerRef.current);
    try {
      await api.retrainDataset(targetId);
      retrainTimerRef.current = setInterval(async () => {
        try {
          const st = await api.getTrainingStatus(targetId);
          if (st.status === "completed" || st.status === "failed") {
            clearInterval(retrainTimerRef.current);
            retrainTimerRef.current = null;
            setRetraining(false);
            refreshDatasets(targetId);
          }
        } catch {
          clearInterval(retrainTimerRef.current);
          retrainTimerRef.current = null;
          setRetraining(false);
        }
      }, 800);
    } catch {
      setRetraining(false);
    }
  };

  const updateThresholds = (next) => {
    const clean = {
      low: Math.min(Number(next.low), Number(next.high) - 5),
      high: Math.max(Number(next.high), Number(next.low) + 5),
    };
    setThresholds(clean);
    localStorage.setItem("churn_thresholds", JSON.stringify(clean));
  };

  const activeDataset = datasets.find((d) => d.dataset_id === activeDatasetId) || null;

  const renderPage = () => {
    switch (activePage) {
      case "home":
        return (
          <HomePage
            onNavigate={setActivePage}
            activeDataset={activeDataset}
            thresholds={thresholds}
          />
        );
      case "upload":
        return (
          <UploadDatasetPage
            onDatasetReady={async (id) => {
              await refreshDatasets(id);
            }}
            onNavigate={setActivePage}
          />
        );
      case "dashboard":
        return <DashboardPage datasetId={activeDatasetId} thresholds={thresholds} />;
      case "predict":
        return (
          <PredictPage
            datasetId={activeDatasetId}
            schema={schema}
            thresholds={thresholds}
          />
        );
      case "batch":
        return (
          <BatchPage
            datasetId={activeDatasetId}
            schema={schema}
            thresholds={thresholds}
          />
        );
      case "performance":
        return <ModelPerformancePage datasetId={activeDatasetId} />;
      case "importance":
        return <FeatureImportancePage datasetId={activeDatasetId} />;
      case "high-risk":
        return (
          <HighRiskPage
            datasetId={activeDatasetId}
            schema={schema}
            thresholds={thresholds}
          />
        );
      case "history":
        return <HistoryPage datasetId={activeDatasetId} />;
      case "about":
        return <AboutPage />;
      default:
        return (
          <HomePage
            onNavigate={setActivePage}
            activeDataset={activeDataset}
            thresholds={thresholds}
          />
        );
    }
  };

  return (
    <div className="min-h-screen flex bg-slate-50">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        apiOnline={apiOnline}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex-1 flex flex-col min-w-0">
        {/* Global Top Bar with Dataset Selector, Retrain & Settings */}
        <header className="bg-white border-b border-slate-200 px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3 sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100"
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>

            <div className="flex items-center gap-2">
              <Database className="w-4 h-4 text-indigo-600 shrink-0" />
              <select
                value={activeDatasetId}
                onChange={(e) => setActiveDatasetId(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs sm:text-sm font-medium bg-white max-w-[220px] sm:max-w-xs"
              >
                {datasets.map((ds) => (
                  <option key={ds.dataset_id} value={ds.dataset_id}>
                    {ds.name} ({ds.rows?.toLocaleString()} rows)
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handleRetrain}
              disabled={retraining}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 disabled:opacity-50 text-xs font-semibold text-slate-700"
            >
              {retraining ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin text-indigo-600" />
              ) : (
                <RefreshCw className="w-3.5 h-3.5" />
              )}
              {retraining ? "Retraining..." : "Retrain"}
            </button>

            <button
              onClick={() => setActivePage("upload")}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
            >
              <UploadCloud className="w-3.5 h-3.5" />
              Upload
            </button>

            <button
              onClick={() => setSettingsOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700"
              title="Risk Threshold Settings"
            >
              <Settings className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">
                {thresholds.low}% / {thresholds.high}%
              </span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {renderPage()}
        </main>
      </div>

      {/* Risk Threshold Settings Modal */}
      {settingsOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 p-6 max-w-md w-full shadow-xl space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-slate-900">Risk Threshold Settings</h3>
              <button
                onClick={() => setSettingsOpen(false)}
                className="p-1 text-slate-400 hover:text-slate-700"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <p className="text-xs text-slate-500">
              Customize probability cutoffs for Low, Medium, and High churn risk across Predict,
              Batch, Dashboard, and High-Risk views.
            </p>
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Low Risk Upper Limit: <strong>&lt; {thresholds.low}%</strong>
                </label>
                <input
                  type="range"
                  min={10}
                  max={50}
                  step={5}
                  value={thresholds.low}
                  onChange={(e) =>
                    updateThresholds({ ...thresholds, low: Number(e.target.value) })
                  }
                  className="w-full accent-emerald-600"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  High Risk Lower Limit: <strong>&gt; {thresholds.high}%</strong>
                </label>
                <input
                  type="range"
                  min={40}
                  max={90}
                  step={5}
                  value={thresholds.high}
                  onChange={(e) =>
                    updateThresholds({ ...thresholds, high: Number(e.target.value) })
                  }
                  className="w-full accent-red-600"
                />
              </div>
            </div>
            <div className="flex justify-between pt-2">
              <button
                onClick={() => updateThresholds({ low: 30, high: 60 })}
                className="text-xs font-semibold text-indigo-600 hover:text-indigo-700"
              >
                Reset to 30% / 60%
              </button>
              <button
                onClick={() => setSettingsOpen(false)}
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
