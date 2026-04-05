/**
 * AgentTrace — displays the agents that were triggered for a query as badges.
 */
interface AgentTraceProps {
  agents: string[];
}

const AGENT_META: Record<string, { color: string; bg: string; emoji: string }> = {
  crop:         { color: "#2E7D32", bg: "#e8f5e9", emoji: "🌾" },
  disease_risk: { color: "#c62828", bg: "#ffebee", emoji: "🦠" },
  pest:         { color: "#e65100", bg: "#fbe9e7", emoji: "🐛" },
  treatment:    { color: "#00838f", bg: "#e0f7fa", emoji: "💊" },
  soil:         { color: "#6d4c41", bg: "#efebe9", emoji: "🪨" },
  scheme:       { color: "#f9a825", bg: "#fffde7", emoji: "📋" },
  conflict:     { color: "#6a1b9a", bg: "#f3e5f5", emoji: "⚔️" },
  yield:        { color: "#1565c0", bg: "#e3f2fd", emoji: "📈" },
  validation:   { color: "#37474f", bg: "#eceff1", emoji: "✅" },
};

function agentLabel(name: string): string {
  return name
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

export default function AgentTrace({ agents }: AgentTraceProps) {
  if (!agents || agents.length === 0) return null;

  return (
    <div className="rounded-2xl bg-white shadow-sm border border-gray-100 p-4">
      <h3 className="text-xs font-semibold uppercase tracking-widest text-gray-500 mb-3">
        🤖 Agents Triggered
      </h3>
      <div className="flex flex-wrap gap-2">
        {agents.map((agent) => {
          const meta = AGENT_META[agent] ?? {
            color: "#455a64",
            bg: "#eceff1",
            emoji: "⚙️",
          };
          return (
            <span
              key={agent}
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold border"
              style={{
                backgroundColor: meta.bg,
                color: meta.color,
                borderColor: meta.color + "40",
              }}
            >
              <span>{meta.emoji}</span>
              <span>{agentLabel(agent)}</span>
              <span
                className="ml-1 w-2 h-2 rounded-full inline-block"
                style={{ backgroundColor: meta.color }}
              />
            </span>
          );
        })}
      </div>
    </div>
  );
}
