"""
FastAPI routes. POST /query matches References/KG_BACKEND_API.md.
"""
from typing import Union, Optional
import re

from fastapi import APIRouter, Request, Query, status
from fastapi.responses import JSONResponse

from app.config import settings
from app.models.schemas import QueryRequest, QueryResponse
from app.services.pipeline import process_query
from app.kg.neo4j_client import get_neo4j_client
from app.utils.logger import get_logger
from app.utils.validation import sanitize_query, validate_query

logger = get_logger(__name__)
from app.api import voice

router = APIRouter()
router.include_router(voice.router)


def _contains_any(text: str, terms: list[str]) -> bool:
    lower = text.lower()
    return any(term in lower for term in terms)


def _build_clarifying_question(text: str) -> Optional[str]:
    """Return a probing follow-up when the query appears incomplete."""
    clean = re.sub(r"\s+", " ", text.strip())
    lower = clean.lower()
    words = [w for w in re.split(r"\s+", lower) if w]

    if len(words) <= 2:
        return (
            "Could you share a bit more detail so I can help properly? "
            "For example: crop name, location, season, and your goal."
        )

    # Vague reference without context
    if re.search(r"\b(this|that|it|these|those)\b", lower) and not _contains_any(
        lower, ["crop", "soil", "disease", "pest", "scheme", "weather", "rice", "wheat", "maize", "potato"]
    ):
        return "Can you specify what 'this/that' refers to (crop, disease, pest, scheme, or weather condition)?"

    # Suitability recommendation queries need constraints
    if _contains_any(lower, ["which crop", "best crop", "suitable crop", "what crop"]) and not _contains_any(
        lower, ["soil", "season", "rain", "rainfall", "district", "state", "location", "temperature", "climate"]
    ):
        return (
            "To recommend the right crop, could you provide at least soil type and location? "
            "Season or rainfall details would make it more accurate."
        )

    # Treatment/diagnosis queries need crop/symptom context
    if _contains_any(lower, ["treat", "treatment", "medicine", "spray", "disease", "pest", "symptom"]) and not _contains_any(
        lower, ["rice", "wheat", "maize", "potato", "tomato", "cotton", "groundnut", "chilli", "crop"]
    ):
        return "Which crop is affected, and what symptoms are you seeing (e.g., leaf spots, wilting, stem rot)?"

    return None


@router.post("/query", response_model=QueryResponse, status_code=status.HTTP_200_OK)
async def query(request: Request, query_request: QueryRequest) -> Union[QueryResponse, JSONResponse]:
    """
    Main endpoint: natural language query → intent, entities, answer, explanation.
    Includes input validation, rate limiting, and error handling.
    Supports multilingual output via language parameter.
    """
    request_id = getattr(request.state, "request_id", None)
    language = getattr(query_request, 'language', 'en') or 'en'
    logger.info("Query received", text_length=len(query_request.text), language=language, request_id=request_id)

    # Input validation
    is_valid, error_msg = validate_query(query_request.text)
    if not is_valid:
        logger.warning("Invalid query", error=error_msg, request_id=request_id)
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": error_msg, "request_id": request_id},
        )

    # Sanitize
    sanitized = sanitize_query(query_request.text, max_length=settings.MAX_QUERY_LENGTH)
    if sanitized is None:
        logger.warning("Query sanitization failed", request_id=request_id)
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Invalid query format", "request_id": request_id},
        )

    clarifying_question = _build_clarifying_question(sanitized)
    if clarifying_question:
        logger.info("Incomplete query detected; asking probing question", request_id=request_id)
        return QueryResponse(
            intent="CLARIFICATION",
            entities={},
            result=clarifying_question,
            explanation="Query appears incomplete; follow-up question requested before final answer.",
            structured_answer={
                "type": "clarification",
                "prompt": clarifying_question,
            },
        )

    try:
        result = process_query(sanitized, language)
        logger.info("Query processed", intent=result["intent"], request_id=request_id)
        print(f"\n[ROUTE DEBUG] Result from pipeline: {result.get('entities')}")
        for entity_type, entities_list in result.get("entities", {}).items():
            for entity in entities_list:
                print(f"[ROUTE DEBUG] Entity {entity.get('text')}: ID={entity.get('node_id')} (type={type(entity.get('node_id'))})")
        return QueryResponse(
            intent=result["intent"],
            entities=result["entities"],
            result=result["result"],
            explanation=result.get("explanation"),
            structured_answer=result.get("structured_answer"),
            kg_data=result.get("kg_data"),
            domain_warning=result.get("domain_warning"),
            intent_display=result.get("intent"),  # Display intent to user
        )
    except Exception as e:
        logger.exception("Query processing failed", error=str(e), request_id=request_id)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "Failed to process query", "request_id": request_id},
        )


@router.post("/kg/neighborhood")
async def get_kg_neighborhood(request: Request):
    """
    Given a list of entity names, find them in Neo4j and return their
    1-hop neighbourhood so the frontend can render a 'pool' context
    around the response subgraph.
    """
    try:
        body = await request.json()
        names = body.get("names", [])
        if not names or not isinstance(names, list):
            return {"nodes": [], "edges": []}

        # Sanitize: take first 15 names, each max 100 chars
        clean_names = [str(n)[:100].strip() for n in names[:15] if n]
        if not clean_names:
            return {"nodes": [], "edges": []}

        client = get_neo4j_client()

        # Neo4j node names contain suffixes like _Var_3, _District_1.
        # Run targeted label-specific queries to find seeds, then expand.
        seed_ids = set()  # (element_id, name, type)
        seed_info = []

        for term in clean_names:
            lterm = term.lower()
            # Try each label with its name field
            label_queries = [
                ("Crop", "n.name"),
                ("Disease", "n.name"),
                ("Pest", "n.name"),
                ("Treatment", "n.name"),
                ("Soil", "n.soil_name"),
                ("Location", "n.location_name"),
                ("Scheme", "n.scheme_name"),
                ("Season", "n.name"),
            ]
            for label, field in label_queries:
                try:
                    q = f"MATCH (n:{label}) WHERE toLower({field}) CONTAINS $term RETURN n LIMIT 3"
                    rows = client.run_query(q, {"term": lterm})
                    for r in rows:
                        nd = r["n"]
                        eid = nd.element_id if hasattr(nd, 'element_id') else id(nd)
                        if eid not in seed_ids:
                            seed_ids.add(eid)
                            props = dict(nd)
                            name_val = props.get("name") or props.get("soil_name") or props.get("location_name") or props.get("scheme_name") or ""
                            seed_info.append({"eid": eid, "name": name_val, "type": label, "props": props})
                except Exception:
                    continue
            if len(seed_info) >= 12:
                break

        if not seed_info:
            return {"nodes": [], "edges": [], "seed_names": []}

        # Now expand each seed by 1 hop
        color_map = {
            "Crop": "#4caf50", "Disease": "#f44336", "Pest": "#ff9800",
            "Location": "#2196f3", "Soil": "#795548", "Season": "#9c27b0",
            "Treatment": "#00bcd4", "Scheme": "#ffc107",
        }

        node_map = {}
        edges_out = []
        edge_set = set()

        def add_node(props, ntype):
            name_val = props.get("name") or props.get("soil_name") or props.get("location_name") or props.get("scheme_name") or ""
            nid = name_val.lower().replace(" ", "_") if name_val else None
            if not nid or nid in node_map:
                return nid
            node_map[nid] = {
                "id": nid,
                "name": name_val,
                "type": ntype,
                "color": color_map.get(ntype, "#9e9e9e"),
            }
            return nid

        # Add seed nodes
        seed_names_set = set()
        for s in seed_info:
            nid = add_node(s["props"], s["type"])
            if nid:
                seed_names_set.add(s["name"].lower())

        # Expand 1-hop from each seed (by name match)
        for s in seed_info[:10]:
            name_val = s["name"]
            stype = s["type"]
            name_field = {"Soil": "soil_name", "Location": "location_name", "Scheme": "scheme_name"}.get(stype, "name")
            try:
                q = f"""
                MATCH (n:{stype})-[r]-(m)
                WHERE n.{name_field} = $name
                RETURN type(r) AS rel_type, labels(m)[0] AS m_type, m
                LIMIT 20
                """
                rows = client.run_query(q, {"name": name_val})
                src_id = name_val.lower().replace(" ", "_")
                for row in rows:
                    m_node = row["m"]
                    m_props = dict(m_node)
                    m_type = row.get("m_type") or "Unknown"
                    tgt_id = add_node(m_props, m_type)
                    if not tgt_id or tgt_id == src_id:
                        continue
                    rel_type = row.get("rel_type", "RELATED_TO")
                    ekey = f"{src_id}-{rel_type}-{tgt_id}"
                    if ekey not in edge_set:
                        edge_set.add(ekey)
                        edges_out.append({"source": src_id, "target": tgt_id, "label": rel_type})
            except Exception:
                continue

        # Limit output
        nodes_out = list(node_map.values())[:80]
        valid_ids = {n["id"] for n in nodes_out}
        edges_out = [e for e in edges_out if e["source"] in valid_ids and e["target"] in valid_ids][:120]

        return {
            "nodes": nodes_out,
            "edges": edges_out,
            "seed_names": list(seed_names_set),
        }

    except Exception as e:
        logger.exception("Failed to retrieve KG neighborhood", error=str(e))
        return {"nodes": [], "edges": [], "seed_names": []}


@router.get("/kg/graph")
async def get_kg_graph(
    node_type: Optional[str] = Query(None, description="Filter by node type (e.g., Crop, Disease, Pest)"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of nodes to return")
):
    """
    Get Knowledge Graph data for visualization.
    Returns nodes and edges in Cytoscape.js format with actual relationships from AuraDB.
    """
    try:
        client = get_neo4j_client()
        
        # Fetch nodes WITH their relationships - balanced sampling
        per_type = max(10, limit // 8)
        if node_type:
            query = f"""
            MATCH (n:{node_type})-[r]-(m)
            RETURN n, r, m
            LIMIT $limit
            """
            result = client.run_query(query, {"limit": limit})
        else:
            # Balanced sample across all types, respecting the requested limit
            all_rows = []
            for lbl in ["Crop", "Disease", "Pest", "Treatment", "Location", "Soil", "Season", "Scheme"]:
                rows = client.run_query(
                    f"MATCH (n:{lbl})-[r]-(m) RETURN n, r, m LIMIT $pt",
                    {"pt": per_type}
                )
                all_rows.extend(rows)
            result = all_rows
        
        elements = []
        nodes_seen = set()   # keyed by stable name+type, not element_id
        edges_seen = set()

        color_map = {
            "Crop": "#4caf50", "Disease": "#f44336", "Pest": "#ff9800",
            "Location": "#2196f3", "Soil": "#795548", "Season": "#9c27b0",
            "Treatment": "#00bcd4", "Scheme": "#ffc107"
        }

        def get_node_name(node_props, node_type):
            name = (node_props.get('name') or
                    node_props.get('soil_name') or
                    node_props.get('location_name') or
                    node_props.get('scheme_name') or
                    node_props.get('season_name') or
                    f"{node_type}_{node_props.get('id', 'unknown')}")
            # Strip _Var_123, _2022, _2023, any trailing _word_digits or _digits
            name = re.sub(r'[_\s]+\d{4}$', '', name).strip()  # year suffix
            name = re.sub(r'(?:_Var)?_\d+$', '', name).strip()  # _ID suffix
            name = re.sub(r'\s+\d+$', '', name).strip()         # trailing number
            return name

        def enrich_node_properties(node_props, node_type):
            enriched = dict(node_props)
            if node_type == "Crop":
                enriched.setdefault('yield_kg_per_hectare', 'Data being collected')
                enriched.setdefault('water_requirement', 'Medium')
                enriched.setdefault('growth_duration_days', '90-120')
            elif node_type == "Disease":
                enriched.setdefault('severity', 'Medium')
                enriched.setdefault('symptoms', 'Leaf discoloration, wilting')
                enriched.setdefault('spread_rate', 'Moderate')
            elif node_type == "Pest":
                enriched.setdefault('damage_type', 'Leaf damage')
                enriched.setdefault('active_season', 'Monsoon')
            elif node_type == "Location":
                enriched.setdefault('climate_type', 'Tropical')
                enriched.setdefault('rainfall_mm_avg', '800-1200')
                enriched.setdefault('soil_type', 'Alluvial')
            elif node_type == "Soil":
                enriched.setdefault('ph_level', '6.5-7.5')
                enriched.setdefault('texture', 'Loamy')
                enriched.setdefault('fertility', 'Medium to High')
            elif node_type == "Treatment":
                enriched.setdefault('application_method', 'Spray/Drench')
                enriched.setdefault('dosage', 'As per label')
                enriched.setdefault('effectiveness', 'High')
            elif node_type == "Scheme":
                enriched.setdefault('benefits', 'Financial assistance, subsidies')
                enriched.setdefault('eligibility', 'Small and marginal farmers')
            elif node_type == "Season":
                enriched.setdefault('months', 'Jun-Sep')
                enriched.setdefault('temperature_range', '25-35°C')
            return enriched

        def add_node(node, node_type):
            node_props = dict(node)
            node_name = get_node_name(node_props, node_type)
            # Use name+type as stable dedup key — same logical node always maps to same ID
            stable_id = f"{node_type}::{node_name.lower()}"
            if stable_id not in nodes_seen:
                nodes_seen.add(stable_id)
                elements.append({
                    "group": "nodes",
                    "data": {
                        "id": stable_id,
                        "label": node_name,
                        "type": node_type,
                        "color": color_map.get(node_type, "#9e9e9e"),
                        "properties": enrich_node_properties(node_props, node_type)
                    }
                })
            return stable_id
        
        # Process all relationships
        for row in result:
            n_node = row['n']
            m_node = row['m']
            rel = row['r']

            n_type = (list(n_node.labels)[0] if n_node.labels else "Unknown")
            m_type = (list(m_node.labels)[0] if m_node.labels else "Unknown")

            n_id = add_node(n_node, n_type)
            m_id = add_node(m_node, m_type)

            rel_type = type(rel).__name__
            # Undirected dedup: sort the pair so A->B and B->A don't both appear
            edge_key = f"{min(n_id,m_id)}|{rel_type}|{max(n_id,m_id)}"
            if edge_key not in edges_seen:
                edges_seen.add(edge_key)
                elements.append({
                    "group": "edges",
                    "data": {
                        "id": edge_key,
                        "source": n_id,
                        "target": m_id,
                        "label": rel_type.replace("_", " "),
                        "type": rel_type
                    }
                })
        
        logger.info(f"KG graph data retrieved: {len(nodes_seen)} nodes, {len(edges_seen)} edges")
        
        return {
            "elements": elements,
            "stats": {
                "nodes": len(nodes_seen),
                "edges": len(edges_seen)
            }
        }
        
    except Exception as e:
        logger.exception("Failed to retrieve KG graph data", error=str(e))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Failed to retrieve graph data: {str(e)}"},
        )


@router.get("/dashboard/stats")
async def get_dashboard_stats():
    """
    Get real-time dashboard statistics from Neo4j
    """
    try:
        client = get_neo4j_client()
        
        # Get node counts by type
        node_counts_query = """
        MATCH (n)
        RETURN labels(n)[0] as label, count(n) as count
        """
        node_results = client.run_query(node_counts_query, {})
        node_counts = {row['label']: row['count'] for row in node_results if row['label']}
        
        # Get total relationship count
        relationship_count_query = """
        MATCH ()-[r]->()
        RETURN count(r) as total
        """
        rel_result = client.run_query(relationship_count_query, {})
        total_relationships = rel_result[0]['total'] if rel_result else 0
        
        # Calculate total nodes
        total_nodes = sum(node_counts.values())
        
        return {
            "nodes": {
                "total": total_nodes,
                "by_type": node_counts
            },
            "relationships": {
                "total": total_relationships
            },
            "last_updated": "2026-02-20T10:30:00Z"
        }
    except Exception as e:
        logger.exception("Failed to retrieve dashboard stats", error=str(e))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Failed to retrieve stats: {str(e)}"},
        )


@router.get("/dashboard/top-crops")
async def get_top_crops(limit: int = Query(10, ge=1, le=50)):
    """
    Get top crops by yield or MSP
    """
    try:
        client = get_neo4j_client()
        
        query = """
        MATCH (c:Crop)
        WHERE c.yield_kg_per_hectare IS NOT NULL
        RETURN c.name as name, 
               c.yield_kg_per_hectare as yield,
               c.msp_rs_per_quintal as msp,
               c.input_cost_level as cost_level
        ORDER BY c.yield_kg_per_hectare DESC
        LIMIT $limit
        """
        
        results = client.run_query(query, {"limit": limit})
        
        crops = []
        for row in results:
            crops.append({
                "name": row['name'],
                "yield": row['yield'],
                "msp": row['msp'],
                "cost_level": row['cost_level']
            })
        
        return {"crops": crops}
        
    except Exception as e:
        logger.exception("Failed to retrieve top crops", error=str(e))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Failed to retrieve crops: {str(e)}"},
        )


@router.get("/dashboard/disease-alerts")
async def get_disease_alerts(limit: int = Query(5, ge=1, le=20)):
    """
    Get disease alerts with severity information
    """
    try:
        client = get_neo4j_client()
        
        query = """
        MATCH (d:Disease)
        WHERE d.severity IS NOT NULL
        OPTIONAL MATCH (d)-[:AFFECTS]->(c:Crop)
        WITH d, collect(c.name) as affected_crops
        RETURN d.name as disease,
               d.type as pathogen,
               d.severity as severity,
               affected_crops
        ORDER BY 
            CASE d.severity 
                WHEN 'High' THEN 1 
                WHEN 'Medium' THEN 2 
                ELSE 3 
            END
        LIMIT $limit
        """
        
        results = client.run_query(query, {"limit": limit})
        
        alerts = []
        for row in results:
            crops = row.get('affected_crops') or []
            alerts.append({
                "disease": row['disease'],
                "pathogen": row.get('pathogen'),
                "severity": row['severity'],
                "affected_crops": [c for c in crops if c][:5]
            })
        
        return {"alerts": alerts}
        
    except Exception as e:
        logger.exception("Failed to retrieve disease alerts", error=str(e))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Failed to retrieve alerts: {str(e)}"},
        )


@router.get("/dashboard/locations")
async def get_locations_with_crops(limit: int = Query(10, ge=1, le=50)):
    """
    Get locations with their suitable crops
    """
    try:
        client = get_neo4j_client()
        
        query = """
        MATCH (l:Location)
        OPTIONAL MATCH (c:Crop)-[:GROWS_IN]->(l)
        WITH l, collect(c.name) as crops
        RETURN l.name as location,
               l.climate_type as climate,
               l.rainfall_mm_avg as rainfall,
               l.temp_avg_c as temp,
               crops
        LIMIT $limit
        """
        
        results = client.run_query(query, {"limit": limit})
        
        locations = []
        for row in results:
            locations.append({
                "name": row['location'],
                "climate": row['climate'],
                "rainfall": row['rainfall'],
                "temperature": row['temp'],
                "suitable_crops": row['crops'][:8]  # Limit to 8 crops
            })
        
        return {"locations": locations}
        
    except Exception as e:
        logger.exception("Failed to retrieve locations", error=str(e))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Failed to retrieve locations: {str(e)}"},
        )


@router.get("/dashboard/schemes")
async def get_schemes(limit: int = Query(10, ge=1, le=50)):
    """
    Get government schemes information
    """
    try:
        client = get_neo4j_client()
        
        query = """
        MATCH (s:Scheme)
        OPTIONAL MATCH (s)-[:BENEFITS]->(c:Crop)
        WITH s, collect(c.name) as applicable_crops
        RETURN s.scheme_name as name,
               s.description as description,
               s.focus_area as focus_area,
               s.applicable_crop_categories as applicable_crop_categories,
               applicable_crops
        LIMIT $limit
        """
        
        results = client.run_query(query, {"limit": limit})
        
        schemes = []
        for row in results:
            schemes.append({
                "name": row['name'] or "Unnamed Scheme",
                "description": row['description'] or "",
                "focus_area": row.get('focus_area'),
                "applicable_crop_categories": row.get('applicable_crop_categories'),
                "applicable_crops": (row.get('applicable_crops') or [])[:10]
            })
        
        return {"schemes": schemes}
        
    except Exception as e:
        logger.exception("Failed to retrieve schemes", error=str(e))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Failed to retrieve schemes: {str(e)}"},
        )


@router.get("/dashboard/analytics")
async def get_analytics():
    """
    Get comprehensive analytics computed from Knowledge Graph
    """
    try:
        client = get_neo4j_client()
        
        # Get node counts by type
        node_counts_query = """
        MATCH (n)
        RETURN labels(n)[0] as label, count(n) as count
        ORDER BY count DESC
        """
        node_results = client.run_query(node_counts_query, {})
        node_counts = {row['label']: row['count'] for row in node_results if row['label']}
        
        # Get relationship counts by type
        rel_counts_query = """
        MATCH ()-[r]->()
        RETURN type(r) as rel_type, count(r) as count
        ORDER BY count DESC
        LIMIT 10
        """
        rel_results = client.run_query(rel_counts_query, {})
        rel_counts = {row['rel_type']: row['count'] for row in rel_results}
        
        # Get top crops by yield
        top_crops_query = """
        MATCH (c:Crop)
        WHERE c.yield_kg_per_hectare IS NOT NULL
        RETURN c.name as name, c.yield_kg_per_hectare as yield
        ORDER BY c.yield_kg_per_hectare DESC
        LIMIT 5
        """
        top_crops_results = client.run_query(top_crops_query, {})
        top_crops = [{"name": row['name'], "yield": row['yield']} for row in top_crops_results]
        
        # Get disease severity distribution
        disease_severity_query = """
        MATCH (d:Disease)
        WHERE d.severity IS NOT NULL
        RETURN d.severity as severity, count(d) as count
        """
        severity_results = client.run_query(disease_severity_query, {})
        disease_distribution = {row['severity']: row['count'] for row in severity_results}
        
        # Get crops per location (location coverage)
        location_coverage_query = """
        MATCH (l:Location)
        OPTIONAL MATCH (c:Crop)-[:GROWS_IN]->(l)
        WITH l, count(c) as crop_count
        RETURN avg(crop_count) as avg_crops_per_location, 
               max(crop_count) as max_crops,
               min(crop_count) as min_crops
        """
        coverage_result = client.run_query(location_coverage_query, {})
        location_stats = coverage_result[0] if coverage_result else {}
        
        total_nodes = sum(node_counts.values())
        total_relationships = sum(rel_counts.values())
        
        return {
            "summary": {
                "total_nodes": total_nodes,
                "total_relationships": total_relationships,
                "entity_types": len(node_counts),
                "relationship_types": len(rel_counts)
            },
            "node_distribution": node_counts,
            "relationship_distribution": rel_counts,
            "top_crops": top_crops,
            "disease_severity": disease_distribution,
            "location_stats": {
                "avg_crops_per_location": float(location_stats.get('avg_crops_per_location', 0) or 0),
                "max_crops": location_stats.get('max_crops', 0) or 0,
                "min_crops": location_stats.get('min_crops', 0) or 0
            }
        }
        
    except Exception as e:
        logger.exception("Failed to retrieve analytics", error=str(e))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Failed to retrieve analytics: {str(e)}"},
        )


@router.get("/dashboard/entity-stats")
async def get_entity_stats():
    """
    Get detailed entity statistics for agent monitoring view
    Shows data availability per domain/agent
    """
    try:
        client = get_neo4j_client()
        
        # Define agent domains mapped to entity types
        agent_domains = {
            "Crop Agent": {"label": "Crop", "relationships": ["GROWS_IN", "REQUIRES", "AFFECTED_BY"]},
            "Disease Risk Agent": {"label": "Disease", "relationships": ["AFFECTS", "TREATED_BY"]},
            "Pest Agent": {"label": "Pest", "relationships": ["AFFECTS", "TREATED_BY"]},
            "Soil Agent": {"label": "Soil", "relationships": ["SUITABLE_FOR"]},
            "Location Agent": {"label": "Location", "relationships": ["HAS_CLIMATE", "GROWS"]},
            "Treatment Agent": {"label": "Treatment", "relationships": ["TREATS", "CONTROLS"]},
            "Season Agent": {"label": "Season", "relationships": ["BEST_FOR"]},
            "Scheme Agent": {"label": "Scheme", "relationships": ["BENEFITS", "COVERS"]}
        }
        
        entity_stats = []
        
        for agent_name, config in agent_domains.items():
            label = config["label"]
            
            # Count entities
            count_query = f"""
            MATCH (n:{label})
            RETURN count(n) as total
            """
            count_result = client.run_query(count_query, {})
            total_entities = count_result[0]['total'] if count_result else 0
            
            # Count relationships
            rel_query = f"""
            MATCH (n:{label})-[r]-()
            RETURN count(r) as total_rels
            """
            rel_result = client.run_query(rel_query, {})
            total_rels = rel_result[0]['total_rels'] if rel_result else 0
            
            # Calculate data completeness (entities with properties)
            completeness_query = f"""
            MATCH (n:{label})
            WITH n, size(keys(n)) as prop_count
            RETURN avg(prop_count) as avg_properties,
                   count(CASE WHEN prop_count > 3 THEN 1 END) * 100.0 / count(n) as completeness_pct
            """
            completeness_result = client.run_query(completeness_query, {})
            completeness = completeness_result[0] if completeness_result else {}
            
            entity_stats.append({
                "agent": agent_name,
                "domain": label,
                "total_entities": total_entities,
                "total_relationships": total_rels,
                "avg_properties": float(completeness.get('avg_properties', 0) or 0),
                "completeness_pct": float(completeness.get('completeness_pct', 0) or 0),
                "status": "active" if total_entities > 0 else "inactive"
            })
        
        return {"agents": entity_stats}
        
    except Exception as e:
        logger.exception("Failed to retrieve entity stats", error=str(e))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Failed to retrieve entity stats: {str(e)}"},
        )


@router.get("/dashboard/kg-insights")
async def get_kg_insights():
    """
    Get interesting insights and patterns from the Knowledge Graph
    """
    try:
        client = get_neo4j_client()
        
        insights = []
        
        # Insight 1: Most versatile crops (grow in most locations)
        versatile_crops_query = """
        MATCH (c:Crop)-[:GROWS_IN]->(l:Location)
        WITH c, count(l) as location_count
        WHERE location_count > 5
        RETURN c.name as crop, location_count
        ORDER BY location_count DESC
        LIMIT 3
        """
        versatile_results = client.run_query(versatile_crops_query, {})
        if versatile_results:
            crops = ", ".join([r['crop'] for r in versatile_results])
            insights.append({
                "type": "success",
                "icon": "🌾",
                "title": "Most Versatile Crops",
                "description": f"{crops} can be grown in {versatile_results[0]['location_count']}+ locations, offering farmers flexibility.",
                "priority": "high"
            })
        
        # Insight 2: High-risk diseases
        severe_diseases_query = """
        MATCH (d:Disease)
        WHERE d.severity = 'Severe'
        OPTIONAL MATCH (d)<-[:AFFECTED_BY]-(c:Crop)
        WITH d, count(c) as affected_count
        RETURN d.name as disease, affected_count
        ORDER BY affected_count DESC
        LIMIT 3
        """
        disease_results = client.run_query(severe_diseases_query, {})
        if disease_results:
            disease_names = ", ".join([r['disease'] for r in disease_results])
            insights.append({
                "type": "alert",
                "icon": "⚠️",
                "title": "High-Risk Disease Alert",
                "description": f"Severe diseases identified: {disease_names}. Preventive measures recommended for affected crops.",
                "priority": "high"
            })
        
        # Insight 3: Treatment coverage
        treatment_coverage_query = """
        MATCH (t:Treatment)
        OPTIONAL MATCH (t)-[:TREATS|CONTROLS]->(target)
        WITH count(DISTINCT t) as total_treatments, count(DISTINCT target) as covered_targets
        RETURN total_treatments, covered_targets
        """
        treatment_results = client.run_query(treatment_coverage_query, {})
        if treatment_results and treatment_results[0]['total_treatments'] > 0:
            result = treatment_results[0]
            insights.append({
                "type": "info",
                "icon": "💊",
                "title": "Treatment Database Coverage",
                "description": f"Knowledge base contains {result['total_treatments']} treatment options for {result['covered_targets']} diseases/pests.",
                "priority": "medium"
            })
        
        # Insight 4: Soil diversity
        soil_diversity_query = """
        MATCH (s:Soil)
        WITH count(DISTINCT s.type) as soil_types, count(s) as total_soils
        RETURN soil_types, total_soils
        """
        soil_results = client.run_query(soil_diversity_query, {})
        if soil_results and soil_results[0]['soil_types'] > 0:
            result = soil_results[0]
            insights.append({
                "type": "info",
                "icon": "🌱",
                "title": "Soil Type Diversity",
                "description": f"Database covers {result['soil_types']} different soil types with detailed properties for crop matching.",
                "priority": "medium"
            })
        
        # Insight 5: Government scheme coverage
        scheme_coverage_query = """
        MATCH (s:Scheme)
        OPTIONAL MATCH (s)-[:BENEFITS]->(c:Crop)
        WITH count(DISTINCT s) as total_schemes, count(DISTINCT c) as covered_crops
        RETURN total_schemes, covered_crops
        """
        scheme_results = client.run_query(scheme_coverage_query, {})
        if scheme_results and scheme_results[0]['total_schemes'] > 0:
            result = scheme_results[0]
            insights.append({
                "type": "success",
                "icon": "📋",
                "title": "Government Scheme Database",
                "description": f"{result['total_schemes']} government schemes covering {result['covered_crops']} crop types for farmer support.",
                "priority": "medium"
            })
        
        # If no insights generated, provide a default
        if not insights:
            insights.append({
                "type": "info",
                "icon": "💡",
                "title": "Knowledge Graph Statistics",
                "description": "The agricultural knowledge graph is being populated. Check back for insights as data grows.",
                "priority": "low"
            })
        
        return {"insights": insights}
        
    except Exception as e:
        logger.exception("Failed to retrieve KG insights", error=str(e))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Failed to retrieve insights: {str(e)}"},
        )


# ─────────────────────────────────────────────────────────────────────────────
# Weather Advisory Endpoint (GPS-based)
# ─────────────────────────────────────────────────────────────────────────────
import httpx
from datetime import datetime

@router.get("/weather/advisory")
async def get_weather_advisory(
    lat: float = Query(..., description="Latitude", ge=-90, le=90),
    lon: float = Query(..., description="Longitude", ge=-180, le=180),
):
    """
    Get weather data and agricultural advisory based on GPS coordinates.
    Uses Open-Meteo API (free, no key required).
    """
    try:
        # Open-Meteo API - free, no API key needed
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,weather_code",
            "timezone": "auto",
            "forecast_days": 7,
        }
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
        
        # Parse current weather
        current = data.get("current", {})
        daily = data.get("daily", {})
        
        temp = current.get("temperature_2m", 0)
        humidity = current.get("relative_humidity_2m", 0)
        precipitation = current.get("precipitation", 0)
        wind_speed = current.get("wind_speed_10m", 0)
        weather_code = current.get("weather_code", 0)
        
        # Weather code to condition mapping
        condition_map = {
            0: ("Clear sky", "☀️"),
            1: ("Mainly clear", "🌤️"),
            2: ("Partly cloudy", "⛅"),
            3: ("Overcast", "☁️"),
            45: ("Fog", "🌫️"),
            48: ("Depositing rime fog", "🌫️"),
            51: ("Light drizzle", "🌦️"),
            53: ("Moderate drizzle", "🌧️"),
            55: ("Dense drizzle", "🌧️"),
            61: ("Slight rain", "🌧️"),
            63: ("Moderate rain", "🌧️"),
            65: ("Heavy rain", "🌧️"),
            71: ("Slight snow", "🌨️"),
            73: ("Moderate snow", "🌨️"),
            75: ("Heavy snow", "❄️"),
            80: ("Slight rain showers", "🌦️"),
            81: ("Moderate rain showers", "🌧️"),
            82: ("Violent rain showers", "⛈️"),
            95: ("Thunderstorm", "⛈️"),
            96: ("Thunderstorm with hail", "⛈️"),
            99: ("Thunderstorm with heavy hail", "⛈️"),
        }
        condition_text, condition_icon = condition_map.get(weather_code, ("Unknown", "🌡️"))
        
        # Build 7-day forecast
        forecast = []
        if daily.get("time"):
            days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
            for i, date_str in enumerate(daily["time"][:7]):
                dt = datetime.fromisoformat(date_str)
                day_name = days[dt.weekday()]
                day_code = daily.get("weather_code", [0]*7)[i] if i < len(daily.get("weather_code", [])) else 0
                _, day_icon = condition_map.get(day_code, ("", "🌡️"))
                forecast.append({
                    "day": day_name,
                    "date": date_str,
                    "icon": day_icon,
                    "tempMax": round(daily.get("temperature_2m_max", [0]*7)[i], 1),
                    "tempMin": round(daily.get("temperature_2m_min", [0]*7)[i], 1),
                    "precipitation": round(daily.get("precipitation_sum", [0]*7)[i], 1),
                })
        
        # Generate agricultural advisories based on conditions
        advisories = []
        
        # Temperature-based advisories
        if temp > 35:
            advisories.append({
                "type": "warning",
                "icon": "🌡️",
                "message": "High temperature alert: Increase irrigation frequency and mulch to retain soil moisture."
            })
        elif temp < 10:
            advisories.append({
                "type": "warning",
                "icon": "❄️",
                "message": "Low temperature alert: Protect tender crops with covers. Delay sowing heat-sensitive varieties."
            })
        elif 20 <= temp <= 30:
            advisories.append({
                "type": "success",
                "icon": "✓",
                "message": f"Optimal temperature ({temp}°C) for most kharif and rabi crops."
            })
        
        # Humidity advisories
        if humidity > 85:
            advisories.append({
                "type": "warning",
                "icon": "💧",
                "message": "High humidity increases disease risk. Monitor for fungal infections and apply preventive sprays."
            })
        elif humidity < 30:
            advisories.append({
                "type": "info",
                "icon": "💨",
                "message": "Low humidity: Increase irrigation. Mist spraying recommended for vegetable crops."
            })
        
        # Precipitation advisories
        if precipitation > 20:
            advisories.append({
                "type": "warning",
                "icon": "🌧️",
                "message": "Heavy rainfall: Delay spraying operations. Ensure proper drainage in fields."
            })
        elif precipitation > 5:
            advisories.append({
                "type": "info",
                "icon": "🌦️",
                "message": "Light to moderate rainfall: Good conditions for transplanting and fertilizer application."
            })
        elif precipitation == 0 and humidity < 50:
            advisories.append({
                "type": "info",
                "icon": "☀️",
                "message": "Dry conditions: Ideal for harvesting. Schedule irrigation for standing crops."
            })
        
        # Wind advisories
        if wind_speed > 30:
            advisories.append({
                "type": "warning",
                "icon": "💨",
                "message": "Strong winds: Avoid pesticide spraying. Secure structures and staked crops."
            })
        
        # Season-based sowing advice (rough estimate based on month)
        month = datetime.now().month
        if 6 <= month <= 7:
            advisories.append({
                "type": "success",
                "icon": "🌱",
                "message": "Kharif sowing season: Good time for rice, maize, cotton, soybean, and groundnut."
            })
        elif 10 <= month <= 11:
            advisories.append({
                "type": "success",
                "icon": "🌾",
                "message": "Rabi sowing season: Good time for wheat, mustard, chickpea, and lentil."
            })
        elif 3 <= month <= 4:
            advisories.append({
                "type": "info",
                "icon": "🥬",
                "message": "Zaid/summer season: Suitable for cucumber, watermelon, muskmelon, and vegetables."
            })
        
        # Ensure at least one advisory
        if not advisories:
            advisories.append({
                "type": "info",
                "icon": "ℹ️",
                "message": "Normal weather conditions. Continue regular farming activities."
            })
        
        return {
            "location": {
                "latitude": lat,
                "longitude": lon,
                "timezone": data.get("timezone", "UTC"),
            },
            "current": {
                "temperature": round(temp, 1),
                "humidity": humidity,
                "precipitation": round(precipitation, 1),
                "windSpeed": round(wind_speed, 1),
                "condition": condition_text,
                "icon": condition_icon,
            },
            "forecast": forecast,
            "advisories": advisories,
            "lastUpdated": datetime.utcnow().isoformat() + "Z",
        }
    
    except httpx.TimeoutException:
        logger.warning("Weather API timeout", lat=lat, lon=lon)
        return JSONResponse(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            content={"error": "Weather service timeout. Please try again."},
        )
    except httpx.HTTPStatusError as e:
        logger.error("Weather API error", status=e.response.status_code, lat=lat, lon=lon)
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"error": "Weather service unavailable."},
        )
    except Exception as e:
        logger.exception("Failed to fetch weather", error=str(e), lat=lat, lon=lon)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": f"Failed to fetch weather data: {str(e)}"},
        )
