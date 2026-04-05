"""
Request/response schemas for the FastAPI /query endpoint.
Matches References/KG_BACKEND_API.md contract.
"""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# --- Supported intents (References/MASTER_SYSTEM_DESIGN.md §5) ---
SUPPORTED_INTENTS = [
    "SUITABILITY",
    "CONTRASTIVE",
    "COUNTERFACTUAL",
    "DIAGNOSIS",
    "TREATMENT",
    "RISK_ASSESSMENT",
    "YIELD_QUERY",
    "SCHEME_LOOKUP",
    "WHAT_IF",
    "CROP_CONFLICT",
    "OUT_OF_SCOPE",
]


class QueryRequest(BaseModel):
    """POST /query body."""

    text: str = Field(..., description="Natural language user query")
    language: Optional[str] = Field("en", description="Preferred output language code (en, hi, mr, ta, te, bn, gu, kn, pa)")


class StructuredSection(BaseModel):
    """One section in a structured answer (e.g. summary, bullets, table)."""
    heading: Optional[str] = None
    summary: Optional[str] = None
    bullets: Optional[List[str]] = None
    table: Optional[Dict[str, Any]] = None  # e.g. {"headers": [...], "rows": [[...], ...]}
    key_value: Optional[Dict[str, str]] = None


class GraphNode(BaseModel):
    """A node in the knowledge graph subgraph."""
    id: str
    nodeId: Optional[Any] = None
    label: str
    name: str
    color: Optional[str] = None
    group: Optional[int] = None
    properties: Optional[Dict[str, Any]] = None


class GraphLink(BaseModel):
    """A directed relationship in the knowledge graph subgraph."""
    id: str
    source: str
    target: str
    type: str
    label: Optional[str] = None
    properties: Optional[Dict[str, Any]] = None


class SubgraphData(BaseModel):
    """Subgraph returned for visualization."""
    nodes: List[GraphNode] = Field(default_factory=list)
    links: List[GraphLink] = Field(default_factory=list)


class EvidenceNode(BaseModel):
    """A KG node that grounded the answer."""
    type: str
    name: str
    node_id: Optional[Any] = None
    confidence: Optional[float] = None


class SmartAlert(BaseModel):
    """A smart risk/warning alert generated from the KG."""
    type: str          # pest_risk | disease_risk | crop_warning | weather_risk
    severity: str      # high | medium | low
    title: str
    message: str
    icon: Optional[str] = None


class QueryResponse(BaseModel):
    """POST /query response."""

    intent: str = Field(..., description="Classified intent")
    intent_display: Optional[str] = Field(None, description="User-friendly intent display name")
    entities: Dict[str, Any] = Field(default_factory=dict, description="Extracted & linked entities")
    result: str = Field(..., description="Main answer text")
    explanation: Optional[str] = Field(None, description="Agent execution trace and KG retrieval summary")
    structured_answer: Optional[Dict[str, Any]] = Field(
        None,
        description="Optional structured payload for rich UI rendering"
    )
    kg_data: Optional[Dict[str, Any]] = Field(
        None,
        description="Raw KG data used to ground the response (empty if KG had no relevant results)"
    )
    domain_warning: Optional[str] = Field(
        None,
        description="Warning message if query is outside the agricultural domain"
    )
    # --- Explainability extensions ---
    agents_triggered: Optional[List[str]] = Field(
        None,
        description="Names of agents activated for this query"
    )
    evidence_nodes: Optional[List[EvidenceNode]] = Field(
        None,
        description="KG nodes that directly grounded the answer"
    )
    subgraph: Optional[SubgraphData] = Field(
        None,
        description="Local KG subgraph for interactive visualization"
    )
    alerts: Optional[List[SmartAlert]] = Field(
        None,
        description="Smart risk and warning alerts derived from KG analysis"
    )
