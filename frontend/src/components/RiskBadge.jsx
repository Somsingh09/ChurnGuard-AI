import React from "react";

export const RISK_COLORS = {
  Low: {
    hex: "#10B981",
    bg: "bg-emerald-50",
    text: "text-emerald-700",
    border: "border-emerald-200",
    dot: "bg-emerald-500",
  },
  Medium: {
    hex: "#F97316",
    bg: "bg-orange-50",
    text: "text-orange-700",
    border: "border-orange-200",
    dot: "bg-orange-500",
  },
  High: {
    hex: "#EF4444",
    bg: "bg-red-50",
    text: "text-red-700",
    border: "border-red-200",
    dot: "bg-red-500",
  },
};

export function getRiskStyle(level) {
  return RISK_COLORS[level] || RISK_COLORS.Medium;
}

export default function RiskBadge({ level, probability }) {
  const style = getRiskStyle(level);
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border ${style.bg} ${style.text} ${style.border}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${style.dot}`} />
      {level} Risk
      {probability !== undefined && probability !== null ? ` (${probability}%)` : ""}
    </span>
  );
}
