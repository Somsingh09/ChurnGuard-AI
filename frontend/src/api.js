const API_BASE =
  import.meta.env.VITE_API_URL !== undefined
    ? import.meta.env.VITE_API_URL
    : import.meta.env.DEV
    ? "http://127.0.0.1:8000"
    : "/api";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) {
        message = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(message);
  }
  return res.json();
}

export const api = {
  health: () => request("/health"),

  // Dataset management & training
  getDatasets: () => request("/datasets"),
  useSampleDataset: () => request("/datasets/sample", { method: "POST" }),
  uploadDataset: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("/datasets/upload", { method: "POST", body: fd });
  },
  configureDataset: (datasetId, body) =>
    request(`/datasets/${encodeURIComponent(datasetId)}/configure`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  retrainDataset: (datasetId) =>
    request(`/datasets/${encodeURIComponent(datasetId)}/train`, { method: "POST" }),
  getTrainingStatus: (datasetId) =>
    request(`/datasets/${encodeURIComponent(datasetId)}/status`),
  getSchema: (datasetId) =>
    request(`/datasets/${encodeURIComponent(datasetId)}/schema`),

  // Analytics
  getAnalytics: (datasetId, { cat_filters = {}, num_filters = {}, high_threshold = 60 } = {}) =>
    request(`/datasets/${encodeURIComponent(datasetId)}/analytics`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cat_filters, num_filters, high_threshold }),
    }),

  // Prediction
  predict: (datasetId, features, { low = 30, high = 60, saveToHistory = true } = {}) =>
    request(
      `/predict?dataset_id=${encodeURIComponent(datasetId)}&low_threshold=${low}&high_threshold=${high}&save_to_history=${saveToHistory}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dataset_id: datasetId, features }),
      }
    ),

  predictBatch: (datasetId, file, { low = 30, high = 60 } = {}) => {
    const fd = new FormData();
    fd.append("file", file);
    return request(
      `/predict-batch?dataset_id=${encodeURIComponent(datasetId)}&low_threshold=${low}&high_threshold=${high}`,
      {
        method: "POST",
        body: fd,
      }
    );
  },

  getMetrics: (datasetId) =>
    request(`/metrics?dataset_id=${encodeURIComponent(datasetId)}`),

  getFeatureImportance: (datasetId) =>
    request(`/feature-importance?dataset_id=${encodeURIComponent(datasetId)}`),

  getHighRisk: (datasetId, { includeDataset = true, high = 60 } = {}) =>
    request(
      `/high-risk?dataset_id=${encodeURIComponent(datasetId)}&include_dataset=${includeDataset}&high_threshold=${high}`
    ),

  getHistory: (datasetId, riskLevel = "") => {
    const params = new URLSearchParams();
    if (datasetId) params.append("dataset_id", datasetId);
    if (riskLevel) params.append("risk_level", riskLevel);
    return request(`/history?${params.toString()}`);
  },
};
