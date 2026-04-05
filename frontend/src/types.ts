export interface StructuredSection {
  heading?: string;
  summary?: string;
  bullets?: string[];
  table?: { headers: string[]; rows: string[][] };
  key_value?: Record<string, string>;
}

// ── KG Subgraph types ────────────────────────────────────────────────────────

export interface GraphNode {
  id: string;
  nodeId?: string | number;
  label: string;
  name: string;
  color?: string;
  group?: number;
  properties?: Record<string, unknown>;
  /** runtime fields added by react-force-graph */
  x?: number;
  y?: number;
  vx?: number;
  vy?: number;
  fx?: number | null;
  fy?: number | null;
}

export interface GraphLink {
  id: string;
  source: string | GraphNode;
  target: string | GraphNode;
  type: string;
  label?: string;
  properties?: Record<string, unknown>;
}

export interface SubgraphData {
  nodes: GraphNode[];
  links: GraphLink[];
}

export interface EvidenceNode {
  type: string;
  name: string;
  node_id?: string | number;
  confidence?: number;
}

export interface SmartAlert {
  type: "pest_risk" | "disease_risk" | "crop_warning" | "weather_risk" | string;
  severity: "high" | "medium" | "low";
  title: string;
  message: string;
  icon?: string;
}

// ── Main query response ──────────────────────────────────────────────────────

export interface QueryResponse {
  intent: string;
  confidence?: number;
  entities: Record<string, unknown>;
  result: string;
  explanation: string;
  structured_answer?: {
    status?: string;
    reason?: string;
    suggestions?: string[];
    [key: string]: unknown;
  };
  kg_data?: Record<string, unknown>;
  domain_warning?: string;
  /** New explainability fields */
  agents_triggered?: string[];
  evidence_nodes?: EvidenceNode[];
  subgraph?: SubgraphData;
  alerts?: SmartAlert[];
}

export interface ErrorResponse {
  error: string;
  request_id?: string;
}

// ── Dashboard types ──────────────────────────────────────────────────────────

export interface DashboardStats {
  nodes: {
    total: number;
    by_type: Record<string, number>;
  };
  relationships: {
    total: number;
  };
  last_updated?: string;
}

