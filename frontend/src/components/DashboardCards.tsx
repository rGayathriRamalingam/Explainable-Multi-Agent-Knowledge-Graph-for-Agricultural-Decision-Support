/**
 * DashboardCards — AgriTech Smart Dashboard showing live KG statistics.
 *
 * Cards:
 *   • Total KG Nodes
 *   • Total Relations
 *   • Active Agents
 *   • Crop Nodes  (from by_type)
 *   • Disease Nodes
 *   • Pest Nodes
 *   • Recent Queries (session counter)
 */
import { useEffect, useState } from "react";
import { getDashboardStats } from "../services/api";
import type { DashboardStats } from "../types";

// ── Stat card ─────────────────────────────────────────────────────────────────

interface StatCardProps {
  icon: string;
  label: string;
  value: string | number;
  sub?: string;
  color: string;
  bg: string;
  loading?: boolean;
}

function StatCard({ icon, label, value, sub, color, bg, loading }: StatCardProps) {
  return (
    <div
      className="rounded-2xl p-5 flex items-start gap-4 shadow-sm border border-white/60 transition-transform hover:scale-[1.02]"
      style={{ backgroundColor: bg }}
    >
      <div
        className="w-12 h-12 rounded-xl flex items-center justify-center text-white text-xl flex-shrink-0 shadow"
        style={{ backgroundColor: color }}
      >
        {icon}
      </div>
      <div className="min-w-0">
        <p className="text-xs font-semibold uppercase tracking-wider text-gray-500 mb-0.5">
          {label}
        </p>
        {loading ? (
          <div className="h-6 w-16 rounded bg-gray-200 animate-pulse" />
        ) : (
          <p className="text-2xl font-bold" style={{ color }}>
            {typeof value === "number" ? value.toLocaleString() : value}
          </p>
        )}
        {sub && <p className="text-xs text-gray-400 mt-0.5">{sub}</p>}
      </div>
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

interface DashboardCardsProps {
  sessionQueryCount?: number;
}

export default function DashboardCards({ sessionQueryCount = 0 }: DashboardCardsProps) {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getDashboardStats()
      .then((data) => {
        if (!cancelled) {
          setStats(data as DashboardStats);
          setLoading(false);
        }
      })
      .catch(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, []);

  const byType = stats?.nodes?.by_type ?? {};

  const cardDefs: StatCardProps[] = [
    {
      icon: "🗂️",
      label: "Total KG Nodes",
      value: stats?.nodes?.total ?? 0,
      sub: "Across all entity types",
      color: "#2E7D32",
      bg: "#f1f8f1",
    },
    {
      icon: "🔗",
      label: "Total Relations",
      value: stats?.relationships?.total ?? 0,
      sub: "Graph edges",
      color: "#1565c0",
      bg: "#e8f0fe",
    },
    {
      icon: "🤖",
      label: "Active Agents",
      value: 9,
      sub: "Crop • Disease • Pest • Treatment • Soil • Scheme • Conflict • Yield • Validation",
      color: "#6a1b9a",
      bg: "#f5eefe",
    },
    {
      icon: "🔍",
      label: "Recent Queries",
      value: sessionQueryCount,
      sub: "This session",
      color: "#00838f",
      bg: "#e0f7fa",
    },
    {
      icon: "🌾",
      label: "Crop Nodes",
      value: byType["Crop"] ?? 0,
      color: "#2E7D32",
      bg: "#e8f5e9",
    },
    {
      icon: "🦠",
      label: "Disease Nodes",
      value: byType["Disease"] ?? 0,
      color: "#c62828",
      bg: "#ffebee",
    },
    {
      icon: "🐛",
      label: "Pest Nodes",
      value: byType["Pest"] ?? 0,
      color: "#e65100",
      bg: "#fbe9e7",
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {cardDefs.map((card) => (
        <StatCard key={card.label} {...card} loading={loading && card.label !== "Active Agents" && card.label !== "Recent Queries"} />
      ))}
    </div>
  );
}
