"""
Graph Service  — Graph Engine layer for query subgraph generation and smart alerts.

Internal naming conventions (DO NOT expose Neo4j directly in the API layer):
  Graph Engine  → this module
  Graph Service → get_query_subgraph / get_evidence_nodes
  Graph Repository → Neo4jClient

Provides:
  get_query_subgraph(query_entities)  → nodes + links for react-force-graph
  get_evidence_nodes(query_entities)  → anchor EvidenceNode list
  generate_smart_alerts(...)          → SmartAlert list
"""
from typing import Any, Dict, List

from app.kg.neo4j_client import get_neo4j_client
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ── Visual configuration ────────────────────────────────────────────────────

_NODE_COLORS: Dict[str, str] = {
    "Crop":      "#2E7D32",
    "Disease":   "#c62828",
    "Pest":      "#e65100",
    "Soil":      "#6d4c41",
    "Treatment": "#00838f",
    "Location":  "#1565c0",
    "Season":    "#6a1b9a",
    "Scheme":    "#f9a825",
    "Weather":   "#0277bd",
}

_NODE_GROUPS: Dict[str, int] = {
    "Crop": 1, "Disease": 2, "Pest": 3, "Soil": 4,
    "Treatment": 5, "Location": 6, "Season": 7, "Scheme": 8, "Weather": 9,
}

_ENTITY_TYPE_TO_LABEL: Dict[str, str] = {
    "crops":      "Crop",
    "diseases":   "Disease",
    "pests":      "Pest",
    "soils":      "Soil",
    "treatments": "Treatment",
    "locations":  "Location",
    "seasons":    "Season",
    "schemes":    "Scheme",
}

# ── Helpers ─────────────────────────────────────────────────────────────────

def _node_uid(label: str, node_id: str) -> str:
    return f"{label}:{node_id}"


def _safe_str(val: Any) -> str:
    return str(val) if val is not None else ""


# ── Public API ───────────────────────────────────────────────────────────────

def get_query_subgraph(
    query_entities: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, Any]:
    """
    Build a 1-hop subgraph around the entities extracted from the user query.

    Returns a dict compatible with react-force-graph:
    {
        "nodes": [ {id, label, name, color, group, properties}, ... ],
        "links": [ {id, source, target, type, label}, ... ],
    }
    """
    client = get_neo4j_client()
    nodes: List[Dict[str, Any]] = []
    links: List[Dict[str, Any]] = []
    seen_nodes: set = set()
    seen_links: set = set()

    def _add_node(node_id: str, label: str, name: str, props: Dict[str, Any]) -> None:
        uid = _node_uid(label, node_id)
        if uid not in seen_nodes:
            seen_nodes.add(uid)
            nodes.append({
                "id": uid,
                "nodeId": node_id,
                "label": label,
                "name": name,
                "color": _NODE_COLORS.get(label, "#9e9e9e"),
                "group": _NODE_GROUPS.get(label, 10),
                "properties": {
                    k: v for k, v in props.items()
                    if v is not None and not k.endswith("_id")
                },
            })

    def _add_link(src_uid: str, tgt_uid: str, rel_type: str) -> None:
        lid = f"{src_uid}→{rel_type}→{tgt_uid}"
        if lid not in seen_links:
            seen_links.add(lid)
            links.append({
                "id": lid,
                "source": src_uid,
                "target": tgt_uid,
                "type": rel_type,
                "label": rel_type.replace("_", " "),
            })

    # ── Seed initial nodes from query entities ──────────────────────────────
    for entity_type, entities in query_entities.items():
        label = _ENTITY_TYPE_TO_LABEL.get(entity_type)
        if not label:
            continue
        for ent in entities:
            node_id = ent.get("node_id")
            if node_id is None:
                continue
            _add_node(_safe_str(node_id), label, ent.get("text", _safe_str(node_id)), {})

    # ── Expand 1-hop neighbourhood ──────────────────────────────────────────
    for entity_type, entities in query_entities.items():
        label = _ENTITY_TYPE_TO_LABEL.get(entity_type)
        if not label:
            continue
        id_field = f"{label.lower()}_id"

        for ent in entities:
            node_id = ent.get("node_id")
            if node_id is None:
                continue

            cypher = (
                f"MATCH (n:{label} {{{id_field}: $nid}})-[r]-(m) "
                "RETURN type(r) AS rel_type, "
                "       labels(n) AS n_labels, labels(m) AS m_labels, "
                "       properties(n) AS n_props, properties(m) AS m_props "
                "LIMIT 30"
            )
            try:
                rows = client.run_query(cypher, {"nid": node_id})
            except Exception as exc:
                logger.warning(f"Subgraph query failed for {label}:{node_id}: {exc}")
                continue

            for row in rows:
                rel_type = row.get("rel_type", "RELATED")
                n_labels: List[str] = row.get("n_labels") or [label]
                m_labels: List[str] = row.get("m_labels") or ["Unknown"]
                n_props: Dict = row.get("n_props") or {}
                m_props: Dict = row.get("m_props") or {}

                n_label = n_labels[0] if n_labels else label
                m_label = m_labels[0] if m_labels else "Unknown"

                n_id = _safe_str(n_props.get(f"{n_label.lower()}_id", node_id))
                m_id = _safe_str(m_props.get(f"{m_label.lower()}_id", ""))
                if not m_id:
                    # fallback: use name-based key to avoid collisions
                    m_id = m_props.get("name", f"_m_{len(seen_nodes)}")

                n_name = n_props.get("name", f"{n_label} {n_id}")
                m_name = m_props.get("name", f"{m_label} {m_id}")

                _add_node(n_id, n_label, n_name, n_props)
                _add_node(m_id, m_label, m_name, m_props)
                _add_link(_node_uid(n_label, n_id), _node_uid(m_label, m_id), rel_type)

    logger.info(
        "Graph Engine: subgraph built",
        nodes=len(nodes),
        links=len(links),
    )
    return {"nodes": nodes, "links": links}


def get_evidence_nodes(
    query_entities: Dict[str, List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    """
    Return the anchor KG nodes that directly grounded the answer.
    """
    evidence: List[Dict[str, Any]] = []
    for entity_type, entities in query_entities.items():
        label = _ENTITY_TYPE_TO_LABEL.get(entity_type, entity_type.capitalize())
        for ent in entities:
            evidence.append({
                "type": label,
                "name": ent.get("text", ""),
                "node_id": ent.get("node_id"),
                "confidence": round(float(ent.get("confidence", 1.0)), 3),
            })
    return evidence


def generate_smart_alerts(
    intent: str,
    query_entities: Dict[str, List[Dict[str, Any]]],
    agent_results: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Derive smart alerts (pest risk, disease risk, crop warnings) from the KG
    and previously executed agent results.
    """
    alerts: List[Dict[str, Any]] = []
    client = get_neo4j_client()

    try:
        # ── Pest-risk alerts from crops ─────────────────────────────────────
        for crop_ent in query_entities.get("crops", []):
            crop_id = crop_ent.get("node_id")
            if crop_id is None:
                continue
            rows = client.run_query(
                """
                MATCH (c:Crop {crop_id: $cid})-[r:ATTACKED_BY]->(p:Pest)
                WHERE r.infestation_probability >= 0.6
                RETURN p.name AS name,
                       r.infestation_probability AS risk,
                       p.damage_type AS damage_type
                ORDER BY r.infestation_probability DESC LIMIT 3
                """,
                {"cid": crop_id},
            )
            for row in rows:
                risk_pct = int(round((row.get("risk") or 0.0) * 100))
                alerts.append({
                    "type": "pest_risk",
                    "severity": "high" if risk_pct >= 75 else "medium",
                    "title": f"Pest Risk: {row.get('name', 'Unknown Pest')}",
                    "message": (
                        f"{row.get('damage_type', 'Damage')} — "
                        f"{risk_pct}% infestation probability"
                    ),
                    "icon": "🐛",
                })

        # ── Disease-severity alerts ──────────────────────────────────────────
        for disease_ent in query_entities.get("diseases", []):
            disease_id = disease_ent.get("node_id")
            if disease_id is None:
                continue
            rows = client.run_query(
                """
                MATCH (d:Disease {disease_id: $did})
                RETURN d.name AS name, d.severity AS severity
                """,
                {"did": disease_id},
            )
            for row in rows:
                sev = (row.get("severity") or "").lower()
                if sev in ("high", "severe", "critical"):
                    alerts.append({
                        "type": "disease_risk",
                        "severity": "high",
                        "title": f"Disease Alert: {row.get('name', 'Unknown Disease')}",
                        "message": (
                            f"Severity: {sev.capitalize()} — "
                            "Immediate attention required"
                        ),
                        "icon": "⚠️",
                    })

        # ── Crop-level multi-threat warning ─────────────────────────────────
        if intent in ("RISK_ASSESSMENT", "DIAGNOSIS") and agent_results:
            for _agent_name, ar in agent_results.get("agent_results", {}).items():
                threats = (ar.get("data") or {}).get("threats", {})
                if not threats:
                    continue
                d_count = len(threats.get("diseases", []))
                p_count = len(threats.get("pests", []))
                if d_count + p_count > 3:
                    alerts.append({
                        "type": "crop_warning",
                        "severity": "medium",
                        "title": "Multiple Threats Detected",
                        "message": (
                            f"{d_count} disease(s) and {p_count} pest(s) "
                            "identified for this crop — review KG details"
                        ),
                        "icon": "🌾",
                    })
                    break   # one warning is enough

    except Exception as exc:
        logger.warning(f"Smart alert generation failed: {exc}")

    return alerts
