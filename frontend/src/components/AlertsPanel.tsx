/**
 * AlertsPanel — displays smart risk and warning alerts as colored cards.
 *
 * Severity levels:
 *   high   → red card
 *   medium → orange card
 *   low    → yellow card
 */
import type { SmartAlert } from "../types";

interface AlertsPanelProps {
  alerts: SmartAlert[];
}

const SEVERITY_STYLES: Record<
  string,
  { border: string; bg: string; title: string; badge: string; badgeTxt: string }
> = {
  high: {
    border: "#c62828",
    bg:     "#fff5f5",
    title:  "#c62828",
    badge:  "#c62828",
    badgeTxt: "white",
  },
  medium: {
    border: "#e65100",
    bg:     "#fff8f0",
    title:  "#e65100",
    badge:  "#e65100",
    badgeTxt: "white",
  },
  low: {
    border: "#f9a825",
    bg:     "#fffde7",
    title:  "#f57f17",
    badge:  "#f9a825",
    badgeTxt: "#333",
  },
};

const DEFAULT_SEVERITY = SEVERITY_STYLES.medium;

export default function AlertsPanel({ alerts }: AlertsPanelProps) {
  if (!alerts || alerts.length === 0) return null;

  return (
    <div className="rounded-2xl bg-white shadow-sm border border-gray-100 p-4">
      <h3 className="text-xs font-semibold uppercase tracking-widest text-gray-500 mb-3">
        🚨 Smart Alerts
      </h3>
      <div className="flex flex-col gap-3">
        {alerts.map((alert, idx) => {
          const style = SEVERITY_STYLES[alert.severity] ?? DEFAULT_SEVERITY;
          return (
            <div
              key={idx}
              className="flex items-start gap-3 rounded-xl p-3 border-l-4"
              style={{
                backgroundColor: style.bg,
                borderLeftColor: style.border,
              }}
            >
              {/* Icon */}
              <span className="text-xl flex-shrink-0 mt-0.5">{alert.icon ?? "⚠️"}</span>

              {/* Body */}
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 flex-wrap mb-1">
                  <span
                    className="font-semibold text-sm"
                    style={{ color: style.title }}
                  >
                    {alert.title}
                  </span>
                  <span
                    className="text-[10px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider"
                    style={{ backgroundColor: style.badge, color: style.badgeTxt }}
                  >
                    {alert.severity}
                  </span>
                </div>
                <p className="text-xs text-gray-600 leading-relaxed">{alert.message}</p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
