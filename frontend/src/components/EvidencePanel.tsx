/**
 * EvidencePanel — shows the KG anchor nodes that grounded the answer as tags.
 */
import type { EvidenceNode } from "../types";

interface EvidencePanelProps {
  nodes: EvidenceNode[];
}

const TYPE_META: Record<string, { color: string; bg: string; emoji: string }> = {
  Crop:      { color: "#2E7D32", bg: "#e8f5e9", emoji: "🌾" },
  Disease:   { color: "#c62828", bg: "#ffebee", emoji: "🦠" },
  Pest:      { color: "#e65100", bg: "#fbe9e7", emoji: "🐛" },
  Soil:      { color: "#6d4c41", bg: "#efebe9", emoji: "🪨" },
  Treatment: { color: "#00838f", bg: "#e0f7fa", emoji: "💊" },
  Location:  { color: "#1565c0", bg: "#e3f2fd", emoji: "📍" },
  Season:    { color: "#6a1b9a", bg: "#f3e5f5", emoji: "🌤️" },
  Scheme:    { color: "#f9a825", bg: "#fffde7", emoji: "📋" },
  Weather:   { color: "#0277bd", bg: "#e1f5fe", emoji: "🌦️" },
};

export default function EvidencePanel({ nodes }: EvidencePanelProps) {
  if (!nodes || nodes.length === 0) return null;

  return (
    <div className="rounded-2xl bg-white shadow-sm border border-gray-100 p-4">
      <h3 className="text-xs font-semibold uppercase tracking-widest text-gray-500 mb-3">
        🔗 Evidence Nodes
      </h3>
      <div className="flex flex-wrap gap-2">
        {nodes.map((node, idx) => {
          const meta = TYPE_META[node.type] ?? { color: "#455a64", bg: "#eceff1", emoji: "●" };
          const conf = node.confidence !== undefined ? Math.round(node.confidence * 100) : null;
          return (
            <span
              key={`${node.type}-${node.name}-${idx}`}
              title={conf !== null ? `Confidence: ${conf}%` : undefined}
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium border"
              style={{
                backgroundColor: meta.bg,
                color: meta.color,
                borderColor: meta.color + "40",
              }}
            >
              <span>{meta.emoji}</span>
              <span className="font-semibold">{node.name}</span>
              <span
                className="text-[10px] opacity-70 border-l pl-1.5"
                style={{ borderColor: meta.color + "60" }}
              >
                {node.type}
              </span>
              {conf !== null && (
                <span
                  className="ml-1 px-1 py-0.5 rounded text-[10px] font-bold"
                  style={{ backgroundColor: meta.color + "20" }}
                >
                  {conf}%
                </span>
              )}
            </span>
          );
        })}
      </div>
    </div>
  );
}
