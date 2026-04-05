/**
 * GraphView — Interactive KG subgraph visualiser using react-force-graph.
 *
 * Features:
 *   • Draggable nodes
 *   • Scroll-to-zoom
 *   • Edge labels
 *   • Click node to reveal properties
 *   • Color-coded by entity type
 *
 * Graph data comes from the `subgraph` field of the query response.
 * Internal naming: "Graph Engine" / "Graph Service" — Neo4j is NOT referenced here.
 */
import { useCallback, useRef, useState, useEffect } from "react";
import ForceGraph2D from "react-force-graph-2d";
import type { SubgraphData, GraphNode, GraphLink } from "../types";

interface GraphViewProps {
  subgraph: SubgraphData;
}

interface NodeDetail {
  node: GraphNode;
  x: number;
  y: number;
}

// Label color → background mapping for the legend
const LABEL_META: Record<string, { color: string; emoji: string }> = {
  Crop:      { color: "#2E7D32", emoji: "🌾" },
  Disease:   { color: "#c62828", emoji: "🦠" },
  Pest:      { color: "#e65100", emoji: "🐛" },
  Soil:      { color: "#6d4c41", emoji: "🪨" },
  Treatment: { color: "#00838f", emoji: "💊" },
  Location:  { color: "#1565c0", emoji: "📍" },
  Season:    { color: "#6a1b9a", emoji: "🌤️" },
  Scheme:    { color: "#f9a825", emoji: "📋" },
  Weather:   { color: "#0277bd", emoji: "🌦️" },
};

export default function GraphView({ subgraph }: GraphViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [dimensions, setDimensions] = useState({ width: 700, height: 420 });
  const [nodeDetail, setNodeDetail] = useState<NodeDetail | null>(null);
  const [hoveredNode, setHoveredNode] = useState<string | null>(null);

  // Responsive sizing
  useEffect(() => {
    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const { width, height } = entry.contentRect;
        setDimensions({ width: Math.floor(width), height: Math.max(420, Math.floor(height)) });
      }
    });
    if (containerRef.current) observer.observe(containerRef.current);
    return () => observer.disconnect();
  }, []);

  const handleNodeClick = useCallback(
    (node: GraphNode, event: MouseEvent) => {
      setNodeDetail({ node, x: event.clientX, y: event.clientY });
    },
    [],
  );

  const handleNodeHover = useCallback((node: GraphNode | null) => {
    setHoveredNode(node ? node.id : null);
  }, []);

  const nodeCanvasObject = useCallback(
    (node: GraphNode, ctx: CanvasRenderingContext2D, globalScale: number) => {
      const label = node.name || node.label;
      const fontSize = Math.max(10, 13 / globalScale);
      const r = 8;
      const isHovered = hoveredNode === node.id;

      ctx.beginPath();
      ctx.arc(node.x ?? 0, node.y ?? 0, r + (isHovered ? 2 : 0), 0, 2 * Math.PI);
      ctx.fillStyle = node.color ?? "#9e9e9e";
      ctx.fill();

      if (isHovered) {
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 2;
        ctx.stroke();
      }

      ctx.font = `${fontSize}px sans-serif`;
      ctx.fillStyle = "#1a1a1a";
      ctx.textAlign = "center";
      ctx.fillText(label, node.x ?? 0, (node.y ?? 0) + r + fontSize);
    },
    [hoveredNode],
  );

  const linkColor = useCallback(
    (link: GraphLink) => {
      const srcId = typeof link.source === "object" ? link.source.id : link.source;
      const tgtId = typeof link.target === "object" ? link.target.id : link.target;
      if (hoveredNode && (srcId === hoveredNode || tgtId === hoveredNode)) {
        return "#F9A825";
      }
      return "#aab8c2";
    },
    [hoveredNode],
  );

  const linkWidth = useCallback(
    (link: GraphLink) => {
      const srcId = typeof link.source === "object" ? link.source.id : link.source;
      const tgtId = typeof link.target === "object" ? link.target.id : link.target;
      return hoveredNode && (srcId === hoveredNode || tgtId === hoveredNode) ? 2.5 : 1;
    },
    [hoveredNode],
  );

  if (!subgraph.nodes.length) {
    return (
      <div className="flex items-center justify-center h-40 text-gray-400 text-sm rounded-xl bg-white/60 border border-gray-200">
        No graph data available for this query.
      </div>
    );
  }

  // Unique labels present in this subgraph
  const presentLabels = Array.from(new Set(subgraph.nodes.map((n) => n.label)));

  return (
    <div className="relative bg-white rounded-2xl shadow-md border border-gray-100 overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-100 bg-agri-bg">
        <div className="flex items-center gap-2">
          <span className="text-lg">🕸️</span>
          <span className="font-semibold text-agri-primary text-sm">Knowledge Graph Subgraph</span>
        </div>
        <div className="flex gap-3 flex-wrap">
          {presentLabels.map((lbl) => {
            const meta = LABEL_META[lbl] ?? { color: "#9e9e9e", emoji: "●" };
            return (
              <span
                key={lbl}
                className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full text-white font-medium"
                style={{ backgroundColor: meta.color }}
              >
                {meta.emoji} {lbl}
              </span>
            );
          })}
        </div>
      </div>

      {/* Canvas */}
      <div ref={containerRef} style={{ height: 420 }}>
        <ForceGraph2D
          graphData={subgraph as unknown as { nodes: GraphNode[]; links: GraphLink[] }}
          width={dimensions.width}
          height={dimensions.height}
          nodeCanvasObject={nodeCanvasObject as never}
          nodePointerAreaPaint={(node: GraphNode, color: string, ctx: CanvasRenderingContext2D) => {
            ctx.fillStyle = color;
            ctx.beginPath();
            ctx.arc(node.x ?? 0, node.y ?? 0, 10, 0, 2 * Math.PI);
            ctx.fill();
          }}
          linkColor={linkColor as never}
          linkWidth={linkWidth as never}
          linkDirectionalArrowLength={4}
          linkDirectionalArrowRelPos={1}
          linkLabel={(link: GraphLink) => link.label ?? link.type}
          onNodeClick={handleNodeClick as never}
          onNodeHover={handleNodeHover as never}
          enableNodeDrag
          enableZoomInteraction
          cooldownTicks={120}
          d3AlphaDecay={0.02}
          d3VelocityDecay={0.3}
        />
      </div>

      {/* Node detail tooltip */}
      {nodeDetail && (
        <div
          className="fixed z-50 bg-white rounded-xl shadow-xl border border-gray-200 p-4 max-w-xs text-sm"
          style={{ top: nodeDetail.y + 12, left: nodeDetail.x + 12 }}
        >
          <div className="flex items-center justify-between mb-2">
            <span
              className="font-bold text-white px-2 py-0.5 rounded-full text-xs"
              style={{ backgroundColor: nodeDetail.node.color ?? "#9e9e9e" }}
            >
              {nodeDetail.node.label}
            </span>
            <button
              className="text-gray-400 hover:text-gray-600 ml-2 font-bold"
              onClick={() => setNodeDetail(null)}
            >
              ✕
            </button>
          </div>
          <p className="font-semibold text-gray-800 mb-2">{nodeDetail.node.name}</p>
          {nodeDetail.node.properties && Object.keys(nodeDetail.node.properties).length > 0 && (
            <ul className="space-y-1 max-h-40 overflow-y-auto">
              {Object.entries(nodeDetail.node.properties)
                .filter(([, v]) => v !== null && v !== undefined && v !== "")
                .slice(0, 10)
                .map(([k, v]) => (
                  <li key={k} className="flex gap-1 text-xs">
                    <span className="text-gray-500 capitalize">{k.replace(/_/g, " ")}:</span>
                    <span className="text-gray-800 font-medium">{String(v)}</span>
                  </li>
                ))}
            </ul>
          )}
        </div>
      )}

      {/* Dismiss overlay */}
      {nodeDetail && (
        <div
          className="fixed inset-0 z-40"
          onClick={() => setNodeDetail(null)}
        />
      )}

      {/* Footer stats */}
      <div className="px-4 py-2 bg-gray-50 border-t border-gray-100 text-xs text-gray-500 flex gap-4">
        <span>Nodes: <strong className="text-agri-primary">{subgraph.nodes.length}</strong></span>
        <span>Edges: <strong className="text-agri-primary">{subgraph.links.length}</strong></span>
        <span className="ml-auto italic">Drag nodes • Scroll to zoom • Click to inspect</span>
      </div>
    </div>
  );
}
