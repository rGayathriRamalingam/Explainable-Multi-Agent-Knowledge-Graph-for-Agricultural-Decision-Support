/**
 * SmartDashboard — AgriTech intelligence overview page.
 *
 * Sections:
 *   • KG Statistics cards (DashboardCards)
 *   • Recent query log (session-local)
 *   • Risk Alerts feed
 *   • Top Crops table
 *
 * Integrated cleanly into the existing sidebar navigation as 'dashboard' view.
 */
import { useEffect, useState } from "react";
import DashboardCards from "./DashboardCards";
import { getTopCrops, getDiseaseAlerts } from "../services/api";

interface TopCrop {
  name: string;
  yield: number | null;
  msp: number | null;
  cost_level: string | null;
}

interface DiseaseAlert {
  disease_name?: string;
  name?: string;
  severity?: string;
  type?: string;
  crop?: string;
}

interface SmartDashboardProps {
  sessionQueryCount?: number;
  recentQueries?: string[];
}

// ── Small reusable section header ──────────────────────────────────────────

function SectionHeader({ icon, title }: { icon: string; title: string }) {
  return (
    <div className="flex items-center gap-2 mb-4">
      <span className="text-xl">{icon}</span>
      <h2 className="text-base font-bold text-gray-700 tracking-tight">{title}</h2>
    </div>
  );
}

// ── Top Crops mini-table ──────────────────────────────────────────────────

function TopCropsTable() {
  const [crops, setCrops] = useState<TopCrop[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getTopCrops(8)
      .then((d) => { setCrops(d.crops ?? []); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-4">
      <SectionHeader icon="🌾" title="Top Crops by Yield" />
      {loading ? (
        <div className="space-y-2">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="h-8 rounded-lg bg-gray-100 animate-pulse" />
          ))}
        </div>
      ) : crops.length === 0 ? (
        <p className="text-sm text-gray-400">No crop data available.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-gray-500 uppercase tracking-wider border-b border-gray-100">
                <th className="text-left py-2 pr-3 font-semibold">Crop</th>
                <th className="text-right py-2 pr-3 font-semibold">Yield (kg/ha)</th>
                <th className="text-right py-2 pr-3 font-semibold">MSP (₹/qtl)</th>
                <th className="text-right py-2 font-semibold">Cost</th>
              </tr>
            </thead>
            <tbody>
              {crops.map((crop, i) => (
                <tr
                  key={crop.name}
                  className={`border-b border-gray-50 ${i % 2 === 0 ? "bg-gray-50/50" : "bg-white"}`}
                >
                  <td className="py-2 pr-3 font-medium text-gray-800">{crop.name.replace(/_Var_\d+$/,'')}</td>
                  <td className="py-2 pr-3 text-right text-agri-primary font-bold">
                    {crop.yield?.toLocaleString() ?? "—"}
                  </td>
                  <td className="py-2 pr-3 text-right text-gray-600">
                    {crop.msp ? `₹${crop.msp.toLocaleString()}` : "—"}
                  </td>
                  <td className="py-2 text-right">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase ${
                        crop.cost_level === "high"
                          ? "bg-red-100 text-red-700"
                          : crop.cost_level === "medium"
                          ? "bg-yellow-100 text-yellow-700"
                          : "bg-green-100 text-green-700"
                      }`}
                    >
                      {crop.cost_level ?? "—"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ── Disease alerts feed ────────────────────────────────────────────────────

function DiseaseAlertsFeed() {
  const [alerts, setAlerts] = useState<DiseaseAlert[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getDiseaseAlerts(6)
      .then((d) => { setAlerts(d.alerts ?? d.diseases ?? []); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  const severityStyle = (sev?: string) => {
    switch ((sev ?? "").toLowerCase()) {
      case "high":
      case "severe":
      case "critical":
        return { dot: "#c62828", bg: "#ffebee", text: "#c62828" };
      case "medium":
      case "moderate":
        return { dot: "#e65100", bg: "#fbe9e7", text: "#e65100" };
      default:
        return { dot: "#2E7D32", bg: "#e8f5e9", text: "#2E7D32" };
    }
  };

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-4">
      <SectionHeader icon="🦠" title="Disease Risk Alerts" />
      {loading ? (
        <div className="space-y-2">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="h-10 rounded-lg bg-gray-100 animate-pulse" />
          ))}
        </div>
      ) : alerts.length === 0 ? (
        <p className="text-sm text-gray-400">No active disease alerts.</p>
      ) : (
        <ul className="space-y-2">
          {alerts.map((a, i) => {
            const name = a.disease_name ?? a.name ?? "Unknown";
            const sev = a.severity ?? "low";
            const style = severityStyle(sev);
            return (
              <li
                key={i}
                className="flex items-center gap-3 p-2 rounded-xl border"
                style={{ backgroundColor: style.bg, borderColor: style.dot + "30" }}
              >
                <span
                  className="w-2.5 h-2.5 rounded-full flex-shrink-0"
                  style={{ backgroundColor: style.dot }}
                />
                <div className="flex-1 min-w-0">
                  <span className="font-semibold text-sm" style={{ color: style.text }}>
                    {name}
                  </span>
                  {a.crop && (
                    <span className="ml-2 text-xs text-gray-500">({a.crop})</span>
                  )}
                </div>
                <span
                  className="text-[10px] font-bold px-2 py-0.5 rounded-full uppercase text-white"
                  style={{ backgroundColor: style.dot }}
                >
                  {sev}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

// ── Recent queries (session local) ────────────────────────────────────────

function RecentQueriesPanel({ queries }: { queries: string[] }) {
  if (!queries.length) {
    return (
      <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-4">
        <SectionHeader icon="🔍" title="Recent Queries" />
        <p className="text-sm text-gray-400">No queries yet in this session.</p>
      </div>
    );
  }
  return (
    <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-4">
      <SectionHeader icon="🔍" title="Recent Queries" />
      <ul className="space-y-1.5">
        {queries
          .slice()
          .reverse()
          .slice(0, 8)
          .map((q, i) => (
            <li
              key={i}
              className="text-sm text-gray-700 bg-gray-50 rounded-lg px-3 py-2 border border-gray-100 truncate"
              title={q}
            >
              <span className="text-agri-primary font-semibold mr-2">#{queries.length - i}</span>
              {q}
            </li>
          ))}
      </ul>
    </div>
  );
}

// ── Main export ───────────────────────────────────────────────────────────

export default function SmartDashboard({
  sessionQueryCount = 0,
  recentQueries = [],
}: SmartDashboardProps) {
  return (
    <div className="space-y-6" style={{ backgroundColor: "#F6F8F4", minHeight: "100%" }}>
      {/* Section: KG Statistics */}
      <section>
        <SectionHeader icon="📊" title="Knowledge Graph Statistics" />
        <DashboardCards sessionQueryCount={sessionQueryCount} />
      </section>

      {/* Section: Data tables */}
      <section className="grid grid-cols-1 gap-4">
        <TopCropsTable />
      </section>
    </div>
  );
}
