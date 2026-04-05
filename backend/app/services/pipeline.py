"""
Main pipeline: Query → Intent → Entity Extraction → Entity Linking → MULTI-AGENT SYSTEM → Hybrid Response.

EXPLAINABLE MULTI-AGENT KNOWLEDGE GRAPH-BASED INFORMATION RETRIEVAL SYSTEM:
- Intent classification determines which agents to activate
- Multiple specialized agents execute in coordinated manner
- All information retrieved from Knowledge Graph (Neo4j) - NO EXTERNAL APIs
- Agent results are aggregated by multi-agent orchestrator
- FLAN-T5 generates explainable natural language from agent outputs
- Fully transparent: every answer traceable to KG nodes/relationships
"""
from typing import Any, Dict
import re
import time

from app.config import settings
from app.kg.neo4j_client import get_neo4j_client
from app.nlp.entity_extraction import extract_entities
from app.nlp.entity_linking import link_entities_to_kg
from app.nlp.intent_classifier import classify_intent
from app.services.multi_agent_orchestrator import get_multi_agent_orchestrator
from app.services.flan_verbalizer import get_verbalizer
from app.services.template_formatter import format_agent_results
from app.utils.exceptions import (
    EntityExtractionError,
    EntityLinkingError,
    IntentClassificationError,
    KGConnectionError,
)
from app.utils.logger import get_logger
from app.services.graph_service import (
    get_query_subgraph,
    get_evidence_nodes,
    generate_smart_alerts,
)

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Agricultural domain keywords for out-of-domain detection
# ---------------------------------------------------------------------------
_AGRI_KEYWORDS = {
    'crop', 'soil', 'irrigation', 'fertilizer', 'pesticide', 'harvest',
    'yield', 'farm', 'field', 'agriculture', 'cultivat', 'plant', 'grow',
    'seed', 'sow', 'rice', 'wheat', 'cotton', 'paddy', 'sugarcane', 'maize',
    'corn', 'tomato', 'onion', 'potato', 'vegetable', 'fruit', 'disease',
    'pest', 'weather', 'rain', 'season', 'monsoon', 'drought', 'flood',
    'kharif', 'rabi', 'msp', 'scheme', 'subsidy', 'farmer', 'agri', 'horticulture',
    'pulse', 'oilseed', 'turmeric', 'peanut', 'groundnut', 'teak', 'plantation',
    'mulch', 'compost', 'organic', 'weed', 'spray', 'fungicide', 'herbicide',
    'nitrogen', 'phosphorus', 'potassium', 'ph', 'treatment', 'blast', 'blight',
    'mango', 'banana', 'coconut', 'cashew', 'coffee', 'tea', 'rubber', 'spice',
    'soybean', 'mustard', 'sunflower', 'barley', 'jowar', 'bajra', 'ragi',
}

# Non-agricultural keywords that indicate out-of-scope queries
_NON_AGRI_KEYWORDS = {
    'moon', 'mars', 'space', 'planet', 'asteroid', 'lunar', 'extraterrestrial',
    'alien', 'galaxy', 'universe', 'cosmos', 'satellite', 'rocket', 'spacecraft',
    'ocean', 'underwater', 'submarine', 'deep sea', 'antarctica', 'arctic',
    'desert sand', 'sahara', 'tundra', 'permafrost', 'volcano', 'lava',
}

_AGRI_INTENTS = {
    'SUITABILITY', 'CONTRASTIVE', 'COUNTERFACTUAL', 'DIAGNOSIS',
    'TREATMENT', 'RISK_ASSESSMENT', 'YIELD_QUERY', 'SCHEME_LOOKUP',
    'WHAT_IF', 'CROP_CONFLICT',
}

# ---------------------------------------------------------------------------
# Synonym map: normalize Google Translate output → KG entity names
# Covers Tamil and Hindi translation variants for crops, diseases, pests, soils, seasons
# ---------------------------------------------------------------------------
_SYNONYM_MAP = {
    # Crops — paddy/rice variants
    "paddy": "Rice",
    "paddy rice": "Rice",
    "rice paddy": "Rice",
    "samba rice": "Rice",
    "kuruvai": "Rice",
    "thaladi": "Rice",
    # Crops — Hindi variants
    "dhan": "Rice",
    "chawal": "Rice",
    "gehun": "Wheat",
    "makka": "Maize",
    "makkai": "Maize",
    "jowar": "Sorghum",
    "bajra": "Pearl Millet",
    "ragi": "Finger Millet",
    "arhar": "Pigeonpea",
    "tur": "Pigeonpea",
    "toor": "Pigeonpea",
    "chana": "Chickpea",
    "gram": "Chickpea",
    "moong": "Green Gram",
    "urad": "Black Gram",
    "sarson": "Mustard",
    "til": "Sesame",
    "mungfali": "Groundnut",
    "moongfali": "Groundnut",
    "peanut": "Groundnut",
    "ganna": "Sugarcane",
    "kapas": "Cotton",
    "soyabean": "Soybean",
    "soya": "Soybean",
    "sunflower": "Sunflower",
    "nariyal": "Coconut",
    "kela": "Banana",
    "aam": "Mango",
    # Crops — Tamil translation variants
    "cholam": "Sorghum",
    "kambu": "Pearl Millet",
    "kelvaragu": "Finger Millet",
    "thinai": "Foxtail Millet",
    "ellu": "Sesame",
    "kadugu": "Mustard",
    "nilakadalai": "Groundnut",
    "karambu": "Sugarcane",
    "paruthi": "Cotton",
    "thengai": "Coconut",
    "vazhai": "Banana",
    # Diseases
    "blast": "Rice Blast",
    "paddy blast": "Rice Blast",
    "brown spot": "Brown Spot",
    "leaf curl": "Leaf Curl",
    "wilt": "Wilt",
    "rust": "Rust",
    "blight": "Blight",
    "sheath blight": "Sheath Blight",
    "bacterial blight": "Bacterial Blight",
    "yellow mosaic": "Yellow Mosaic Virus",
    "mosaic": "Mosaic Virus",
    # Pests
    "stem borer": "Stem Borer",
    "leaf roller": "Leaf Roller",
    "leafhopper": "Green Leafhopper",
    "green leafhopper": "Green Leafhopper",
    "whitefly": "Whitefly",
    "aphid": "Aphid",
    "aphids": "Aphid",
    "fruit borer": "Fruit Borer",
    "root grub": "Root Grub",
    "thrips": "Thrips",
    "mealybug": "Mealybug",
    # Soils
    "black soil": "Black Soil",
    "black cotton soil": "Black Soil",
    "red soil": "Red Soil",
    "sandy soil": "Sandy Soil",
    "clay soil": "Clay Soil",
    "alluvial soil": "Alluvial Soil",
    "loamy soil": "Loamy Soil",
    "laterite soil": "Laterite Soil",
    # Seasons
    "kharif": "Kharif",
    "rabi": "Rabi",
    "zaid": "Zaid",
    "summer season": "Summer",
    "rainy season": "Kharif",
    "monsoon season": "Kharif",
    "winter season": "Rabi",
}

def _normalize_translated_terms(text: str) -> str:
    """Replace known translation variants with canonical KG entity names (case-insensitive, preserves unmatched casing)."""
    result = text
    # Longest match first to avoid partial replacements
    for variant, canonical in sorted(_SYNONYM_MAP.items(), key=lambda x: -len(x[0])):
        result = re.sub(re.escape(variant), canonical, result, flags=re.IGNORECASE)
    return result


def _is_agricultural_query(query: str, intent: str = 'GENERAL') -> bool:
    """Check if query is related to agriculture in India/Tamil Nadu."""
    if intent in _AGRI_INTENTS:
        return True
    
    q = query.lower()
    
    # Check for explicit non-agricultural keywords first
    if any(kw in q for kw in _NON_AGRI_KEYWORDS):
        agri_count = sum(1 for kw in _AGRI_KEYWORDS if kw in q)
        if agri_count < 2:
            return False
    
    return any(kw in q for kw in _AGRI_KEYWORDS)


def _parse_properties_block(explanation: str):
    """
    Extract ---PROPERTIES--- block if Qwen emitted one.
    Returns (clean_explanation, props_dict).
    """
    match = re.search(r'---PROPERTIES---\s*\n(.*?)(?:---END---|\Z)', explanation, re.DOTALL)
    if not match:
        return explanation, {}

    props = {}
    for line in match.group(1).strip().split('\n'):
        line = line.strip()
        if '|' in line:
            key, _, val = line.partition('|')
            key = key.strip().lower().replace(' ', '_').replace('/', '_').replace('-', '_')
            val = val.strip()
            if key and val:
                props[key] = val

    clean_explanation = explanation[:match.start()].rstrip()
    return clean_explanation, props


def _to_lines(text: str) -> list[str]:
    return [ln.strip() for ln in (text or "").splitlines() if ln.strip()]


def _normalize_ui_lang(language: str) -> str:
    code = (language or "en").lower()
    if code in {"tamil", "ta"}:
        return "ta"
    if code in {"hindi", "hi"}:
        return "hi"
    return "en"


def _answer_labels(language: str) -> dict:
    lang = _normalize_ui_lang(language)
    if lang == "ta":
        return {
            "top": "முக்கிய பரிந்துரை",
            "points": "முக்கிய குறிப்புகள்",
            "recommendation": "பரிந்துரை",
            "default_bullet": "மண் பொருத்தம் மற்றும் உள்ளூர் காலநிலை அடிப்படையில் பயிரை தேர்வு செய்யவும்.",
            "default_closing": "சிறந்த விளைவுக்காக உள்ளூர் பருவம் மற்றும் நீர்ப்பாசன திட்டத்தின்படி செயல் படுங்கள்.",
        }
    if lang == "hi":
        return {
            "top": "मुख्य सिफारिश",
            "points": "मुख्य बिंदु",
            "recommendation": "सिफारिश",
            "default_bullet": "फसल चयन मिट्टी की उपयुक्तता और स्थानीय जलवायु के आधार पर करें।",
            "default_closing": "बेहतर उपज के लिए स्थानीय मौसम और सिंचाई योजना के अनुसार कार्य करें।",
        }
    return {
        "top": "Top Recommendation",
        "points": "Key Points",
        "recommendation": "Recommendation",
        "default_bullet": "Soil suitability and local climate should guide crop choice.",
        "default_closing": "Follow local season and irrigation planning for best yield outcomes.",
    }


def _explanation_labels(language: str) -> dict:
    lang = _normalize_ui_lang(language)
    if lang == "ta":
        return {
            "why": "இந்த பதிலின் காரணம்",
            "breakdown": "விரிவான பகுப்பு",
            "caveats": "வரம்புகள் / கவனிக்க வேண்டியவை",
            "default_why": "கிடைத்துள்ள வேளாண் தகவல்களுக்கு இந்த பரிந்துரை மிகவும் பொருந்துகிறது.",
            "default_detail": [
                "மண் பொருத்தம்: மண் அமைப்பு மற்றும் pH-க்கு பொருந்தும் பயிரை தேர்வு செய்யவும்.",
                "நீர் தேவை: எதிர்பார்க்கப்படும் மழை/நீர்ப்பாசனத்துடன் பயிரின் நீர் தேவையை பொருத்தவும்.",
                "பருவ பொருத்தம்: உள்ளூர் விதைப்பு காலத்திற்கு ஏற்ற பயிரை முன்னுரிமையாக்கவும்.",
            ],
            "caveat_lines": [
                "விதைப்பதற்கு முன் உள்ளூர் காலநிலை மற்றும் நீர்ப்பாசன கிடைப்பை சரிபார்க்கவும்.",
                "சாத்தியமான இடங்களில் நில மட்ட மண் பரிசோதனையை உறுதிப்படுத்தவும்.",
            ],
        }
    if lang == "hi":
        return {
            "why": "इस उत्तर का कारण",
            "breakdown": "विस्तृत विश्लेषण",
            "caveats": "सीमाएँ / सावधानियाँ",
            "default_why": "उपलब्ध कृषि साक्ष्यों के आधार पर यह सिफारिश सबसे उपयुक्त है।",
            "default_detail": [
                "मिट्टी अनुकूलता: मिट्टी की बनावट और pH के अनुसार फसल चुनें।",
                "जल मांग: अपेक्षित वर्षा/सिंचाई के साथ फसल की जल आवश्यकता मिलाएँ।",
                "मौसमी अनुकूलता: स्थानीय बुवाई अवधि के अनुरूप फसल को प्राथमिकता दें।",
            ],
            "caveat_lines": [
                "बुवाई से पहले स्थानीय मौसम और सिंचाई उपलब्धता की पुष्टि करें।",
                "जहाँ संभव हो, खेत-स्तरीय मिट्टी परीक्षण से सत्यापन करें।",
            ],
        }
    return {
        "why": "Why this answer",
        "breakdown": "Detailed Breakdown",
        "caveats": "Limitations / Caveats",
        "default_why": "This recommendation best matches the available agronomic evidence.",
        "default_detail": [
            "Soil compatibility: Align crop choice with soil texture and pH.",
            "Water demand: Match crop requirement with expected irrigation/rainfall.",
            "Season fit: Prefer crops aligned to local sowing window.",
        ],
        "caveat_lines": [
            "Validate with local weather and irrigation availability before sowing.",
            "Confirm with field-level soil test where possible.",
        ],
    }


def _extract_json_like_field(text: str, field: str) -> str:
    """Best-effort extraction of a quoted field from JSON-like model output."""
    if not text or f'"{field}"' not in text:
        return ""

    m = re.search(rf'"{re.escape(field)}"\s*:\s*"', text)
    if not m:
        return ""

    i = m.end()
    buf = []
    escaped = False
    while i < len(text):
        ch = text[i]
        if escaped:
            buf.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == '"':
            break
        else:
            buf.append(ch)
        i += 1

    if not buf:
        return ""
    return "".join(buf).replace("\\n", "\n").replace('\\"', '"').strip()


def _ensure_answer_format(answer: str, language: str = "en") -> str:
    """Ensure answer follows: Top Recommendation / Key Points / Recommendation."""
    labels = _answer_labels(language)
    text = (answer or "").strip()
    json_answer = _extract_json_like_field(text, "answer")
    if json_answer:
        text = json_answer
    if not text:
        return text

    lower = text.lower()
    if (
        "top recommendation:" in lower and "key points:" in lower and "recommendation:" in lower
    ) or (
        f"{labels['top'].lower()}:" in lower and f"{labels['points'].lower()}:" in lower and f"{labels['recommendation'].lower()}:" in lower
    ):
        return text

    lines = _to_lines(text)
    first = lines[0]

    bullets = []
    for ln in lines[1:]:
        if ln.startswith(("-", "•", "*")):
            bullets.append("- " + ln.lstrip("-•* ").strip())
    if not bullets:
        for ln in lines[1:6]:
            if ln:
                bullets.append(f"- {ln}")
    bullets = bullets[:8] if bullets else [f"- {labels['default_bullet']}"]

    closing = lines[-1]
    if closing.lower().startswith(("key points", "top recommendation", labels["points"].lower(), labels["top"].lower())):
        closing = labels["default_closing"]

    return (
        f"{labels['top']}: {first}\n\n"
        f"{labels['points']}:\n" + "\n".join(bullets) + "\n\n"
        f"{labels['recommendation']}: {closing}"
    )


def _ensure_explanation_format(explanation: str, answer: str = "", language: str = "en") -> str:
    """Ensure explanation follows: Why this answer / Detailed Breakdown / Limitations."""
    labels = _explanation_labels(language)
    text = (explanation or "").strip()
    json_expl = _extract_json_like_field(text, "explanation")
    if json_expl:
        text = json_expl
    if not text:
        text = answer or ""
    if not text:
        return ""

    lower = text.lower()
    if (
        "why this answer:" in lower and "detailed breakdown:" in lower and "limitations" in lower
    ) or (
        f"{labels['why'].lower()}:" in lower and f"{labels['breakdown'].lower()}:" in lower
    ):
        return text

    lines = _to_lines(text)
    why = lines[0] if lines else labels["default_why"]

    detail = []
    for ln in lines[1:]:
        if ln.startswith(("-", "•", "*")):
            detail.append("- " + ln.lstrip("-•* ").strip())
        elif ":" in ln and len(detail) < 8:
            detail.append(f"- {ln}")
    if not detail:
        detail = [f"- {d}" for d in labels["default_detail"]]

    caveats = [f"- {c}" for c in labels["caveat_lines"]]

    return (
        f"{labels['why']}: {why}\n\n"
        f"{labels['breakdown']}:\n" + "\n".join(detail[:8]) + "\n\n"
        f"{labels['caveats']}:\n" + "\n".join(caveats)
    )
USE_FLAN_VERBALIZER = True
USE_MULTI_AGENT_SYSTEM = True  # Multi-agent architecture enabled


def collect_kg_data_from_entities(
    intent: str,
    entities_linked: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Collect relevant KG data based on linked entities for FLAN-T5 verbalization.
    Intent-aware: fetches different relationships and properties based on query type.
    """
    client = get_neo4j_client()
    kg_data = {
        "nodes": [],
        "relationships": [],
        "intent": intent,
        "summary": {}
    }
    
    # Collect all entity nodes with their properties
    for entity_type, entities in entities_linked.items():
        for entity in entities:
            node_id = entity.get("node_id")
            if node_id is None:
                continue
            
            # Map entity type to Neo4j label
            type_mapping = {
                "crops": "Crop",
                "locations": "Location",
                "soils": "Soil",
                "seasons": "Season",
                "diseases": "Disease",
                "pests": "Pest",
                "schemes": "Scheme",
                "treatments": "Treatment",
            }
            
            label = type_mapping.get(entity_type)
            if not label:
                continue
            
            # Get node properties
            id_field = f"{label.lower()}_id"
            query = f"""
            MATCH (n:{label})
            WHERE n.{id_field} = $node_id
            RETURN n, labels(n) as labels, properties(n) as props
            """
            
            try:
                result = client.run_query(query, {"node_id": node_id})
                if result:
                    kg_data["nodes"].append({
                        "type": entity_type,
                        "labels": result[0]["labels"],
                        "properties": result[0]["props"]
                    })
            except Exception as e:
                logger.warning(f"Failed to fetch node data for {entity_type}:{node_id}", error=str(e))
    
    # Intent-aware relationship collection
    try:
        if intent == "DIAGNOSIS" or intent == "RISK_ASSESSMENT":
            # Get diseases and pests attacking crops
            for node in kg_data["nodes"]:
                if node["type"] == "crops":
                    crop_id = node["properties"].get("crop_id")
                    crop_name = node["properties"].get("name")
                    
                    # Get diseases
                    disease_query = """
                    MATCH (c:Crop {crop_id: $crop_id})-[r:ATTACKED_BY]->(d:Disease)
                    RETURN d.name AS disease_name, d.type AS disease_type, 
                           d.severity AS severity, r.incidence_score AS incidence
                    ORDER BY r.incidence_score DESC LIMIT 5
                    """
                    diseases = client.run_query(disease_query, {"crop_id": crop_id}) or []
                    
                    # Get pests
                    pest_query = """
                    MATCH (c:Crop {crop_id: $crop_id})-[r:ATTACKED_BY]->(p:Pest)
                    RETURN p.name AS pest_name, p.damage_type AS damage_type, 
                           r.infestation_probability AS probability
                    ORDER BY r.infestation_probability DESC LIMIT 5
                    """
                    pests = client.run_query(pest_query, {"crop_id": crop_id}) or []
                    
                    kg_data["summary"][f"{crop_name}_threats"] = {
                        "diseases": diseases,
                        "pests": pests
                    }
        
        elif intent == "TREATMENT":
            # Get treatments for diseases
            for node in kg_data["nodes"]:
                if node["type"] == "diseases":
                    disease_id = node["properties"].get("disease_id")
                    disease_name = node["properties"].get("name")
                    
                    treatment_query = """
                    MATCH (d:Disease {disease_id: $disease_id})-[r:TREATED_BY]->(t:Treatment)
                    RETURN t.name AS treatment_name, t.type AS treatment_type,
                           r.efficacy_score AS efficacy, r.recommendation_level AS recommendation
                    ORDER BY r.efficacy_score DESC LIMIT 5
                    """
                    treatments = client.run_query(treatment_query, {"disease_id": disease_id}) or []
                    kg_data["summary"][f"{disease_name}_treatments"] = treatments
        
        elif intent == "CONTRASTIVE":
            # For comparison, collect comprehensive properties
            crop_comparisons = []
            for node in kg_data["nodes"]:
                if node["type"] == "crops":
                    props = node["properties"]
                    crop_comparisons.append({
                        "name": props.get("name"),
                        "yield": props.get("yield_kg_per_hectare"),
                        "msp": props.get("msp_rs_per_quintal"),
                        "temp_range": f"{props.get('temp_min_c')}-{props.get('temp_max_c')}°C",
                        "ph_range": f"{props.get('ph_min')}-{props.get('ph_max')}",
                        "duration": f"{props.get('duration_days')} days",
                        "cost": props.get("input_cost_level")
                    })
            kg_data["summary"]["crop_comparison"] = crop_comparisons
        
        elif intent == "SUITABILITY":
            # Get soil and location suitability
            for node in kg_data["nodes"]:
                if node["type"] == "soils":
                    soil_type = node["properties"].get("type")
                    soil_ph = node["properties"].get("ph")
                    
                    # Find suitable crops for this soil
                    if soil_ph:
                        suitable_crop_query = """
                        MATCH (c:Crop)
                        WHERE c.ph_min <= $ph AND c.ph_max >= $ph
                        RETURN c.name AS crop_name, c.yield_kg_per_hectare AS yield
                        ORDER BY c.yield_kg_per_hectare DESC LIMIT 5
                        """
                        suitable_crops = client.run_query(suitable_crop_query, {"ph": soil_ph}) or []
                        kg_data["summary"]["suitable_crops"] = suitable_crops
        
        elif intent == "YIELD_QUERY":
            # Get yield and production data for crops
            for node in kg_data["nodes"]:
                if node["type"] == "crops":
                    crop_id = node["properties"].get("crop_id")
                    crop_name = node["properties"].get("name")
                    
                    # Get locations where this crop is grown with production volumes
                    location_query = """
                    MATCH (c:Crop {crop_id: $crop_id})-[r:GROWN_IN]->(l:Location)
                    RETURN l.name AS location, r.production_volume_tonnes AS production,
                           r.is_major_producer AS is_major
                    ORDER BY r.production_volume_tonnes DESC LIMIT 5
                    """
                    locations = client.run_query(location_query, {"crop_id": crop_id}) or []
                    
                    kg_data["summary"][f"{crop_name}_production"] = {
                        "yield_per_hectare": node["properties"].get("yield_kg_per_hectare"),
                        "top_locations": locations
                    }
        
        elif intent == "SCHEME_LOOKUP":
            # Get schemes benefiting the entities
            for node in kg_data["nodes"]:
                if node["type"] == "crops":
                    crop_id = node["properties"].get("crop_id")
                    crop_name = node["properties"].get("name")
                    
                    scheme_query = """
                    MATCH (s:Scheme)-[r:BENEFITS]->(c:Crop {crop_id: $crop_id})
                    RETURN s.name AS scheme_name, s.type AS scheme_type,
                           r.subsidy_percentage AS subsidy, s.benefits AS benefits
                    LIMIT 5
                    """
                    schemes = client.run_query(scheme_query, {"crop_id": crop_id}) or []
                    kg_data["summary"][f"{crop_name}_schemes"] = schemes
        
        elif intent in ["COUNTERFACTUAL", "WHAT_IF"]:
            # Get scenario data for what-if analysis
            for node in kg_data["nodes"]:
                if node["type"] == "crops":
                    props = node["properties"]
                    kg_data["summary"]["scenario_data"] = {
                        "crop_name": props.get("name"),
                        "temp_range": f"{props.get('temp_min_c')}-{props.get('temp_max_c')}°C",
                        "ph_range": f"{props.get('ph_min')}-{props.get('ph_max')}",
                        "water": props.get("water_requirement"),
                        "duration": f"{props.get('duration_days')} days"
                    }
                elif node["type"] == "locations":
                    props = node["properties"]
                    kg_data["summary"]["location_conditions"] = {
                        "name": props.get("name"),
                        "climate": props.get("climate_type"),
                        "rainfall": props.get("rainfall_mm_avg"),
                        "temp_avg": props.get("temp_avg_c")
                    }
        
        elif intent == "CROP_CONFLICT":
            # Get crop rotation conflicts
            crop_nodes = [n for n in kg_data["nodes"] if n["type"] == "crops"]
            if len(crop_nodes) >= 2:
                crop1_id = crop_nodes[0]["properties"].get("crop_id")
                crop2_id = crop_nodes[1]["properties"].get("crop_id")
                crop1_name = crop_nodes[0]["properties"].get("name")
                crop2_name = crop_nodes[1]["properties"].get("name")
                
                # Check for conflict relationship
                conflict_query = """
                MATCH (c1:Crop {crop_id: $crop1_id})-[r:CONFLICTS_WITH]->(c2:Crop {crop_id: $crop2_id})
                RETURN r.conflict_type AS conflict_type, r.reason AS reason,
                       r.severity AS severity
                """
                conflicts = client.run_query(conflict_query, {"crop1_id": crop1_id, "crop2_id": crop2_id}) or []
                
                kg_data["summary"]["crop_conflict"] = {
                    "crop1": crop1_name,
                    "crop2": crop2_name,
                    "conflicts": conflicts
                }
        
    except Exception as e:
        logger.warning(f"Failed to collect intent-specific relationships", error=str(e))
    
    # Collect general relationships between entities
    for i, node1 in enumerate(kg_data["nodes"]):
        for node2 in kg_data["nodes"][i+1:]:
            props1 = node1["properties"]
            props2 = node2["properties"]
            
            # Try to find relationships between these nodes
            label1 = node1["labels"][0] if node1["labels"] else ""
            label2 = node2["labels"][0] if node2["labels"] else ""
            
            id1 = props1.get(f"{label1.lower()}_id")
            id2 = props2.get(f"{label2.lower()}_id")
            
            if id1 and id2:
                query = f"""
                MATCH (n1:{label1})-[r]-(n2:{label2})
                WHERE n1.{label1.lower()}_id = $id1 
                  AND n2.{label2.lower()}_id = $id2
                RETURN type(r) as rel_type, properties(r) as rel_props
                LIMIT 5
                """
                
                try:
                    result = client.run_query(query, {"id1": id1, "id2": id2})
                    for row in result:
                        kg_data["relationships"].append({
                            "type": row["rel_type"],
                            "properties": row["rel_props"],
                            "source": node1,
                            "target": node2
                        })
                except Exception as e:
                    logger.debug(f"No relationship found between {label1} and {label2}", error=str(e))
    
    return kg_data


def process_query(text: str, language: str = "en") -> Dict[str, Any]:
    """
    Full pipeline. Returns dict with intent, entities, answer, explanation.
    No numeric confidence shown to user.
    
    Args:
        text: Query text
        language: Output language code (en=english, ta=tamil, hi=hindi)
    """
    timings = {}
    start_total = time.time()

    # 0. Translate non-English queries to English for all downstream processing.
    #    The original language is preserved in `language` so Qwen still responds in it.
    _lang_norm = {"en": "en", "english": "en", "ta": "ta", "tamil": "ta", "hi": "hi", "hindi": "hi"}
    _lang_code = _lang_norm.get(language.lower(), "en")
    if _lang_code != "en":
        try:
            from deep_translator import GoogleTranslator
            text = GoogleTranslator(source='auto', target='en').translate(text)
            logger.info(f"Query translated to English: {text}")
            # Normalize translation variants to KG entity names
            text = _normalize_translated_terms(text)
            logger.info(f"After synonym normalization: {text}")
        except Exception as _te:
            logger.warning(f"Translation failed ({_te}), processing in original language")

    # 1. Intent classification
    start = time.time()
    try:
        intent, confidence = classify_intent(text)
        timings["intent_classification"] = time.time() - start
        logger.debug("Intent classified", intent=intent, confidence=confidence)
    except FileNotFoundError as e:
        logger.warning("Intent model not found, routing to Gemini", error=str(e))
        intent, confidence = "OUT_OF_SCOPE", 0.0
    except Exception as e:
        logger.error("Intent classification failed", error=str(e))
        raise IntentClassificationError(f"Intent classification error: {str(e)}")

    # 1b. Keyword-based intent correction for common misclassifications
    text_lower = text.lower()
    
    # SUITABILITY keywords
    suitability_keywords = [
        'suitable', 'best crop', 'which crop', 'what crop', 'grow in', 'grows well',
        'good for', 'can i grow', 'should i grow', 'recommended crop', 'ideal crop',
        'crops for', 'cultivation in', 'farming in', 'agriculture in'
    ]
    if any(kw in text_lower for kw in suitability_keywords):
        if intent in ["OUT_OF_SCOPE", "DIAGNOSIS", "YIELD_QUERY"]:
            logger.info(f"Intent corrected from {intent} to SUITABILITY (keyword match)")
            intent = "SUITABILITY"
            confidence = 0.85
    
    # RISK_ASSESSMENT keywords
    risk_keywords = [
        'disease', 'pest', 'threat', 'affect', 'attack', 'damage', 'harm',
        'what diseases', 'what pests', 'common disease', 'common pest'
    ]
    if any(kw in text_lower for kw in risk_keywords) and not any(x in text_lower for x in ['treat', 'cure', 'control', 'fix']):
        if intent == "OUT_OF_SCOPE":
            logger.info(f"Intent corrected from {intent} to RISK_ASSESSMENT (keyword match)")
            intent = "RISK_ASSESSMENT"
            confidence = 0.85
    
    # TREATMENT keywords
    treatment_keywords = [
        'treat', 'cure', 'control', 'fix', 'remedy', 'solution', 'how to treat',
        'treatment for', 'manage', 'prevent', 'spray'
    ]
    if any(kw in text_lower for kw in treatment_keywords):
        if intent in ["OUT_OF_SCOPE", "DIAGNOSIS"]:
            logger.info(f"Intent corrected from {intent} to TREATMENT (keyword match)")
            intent = "TREATMENT"
            confidence = 0.85
    
    # CONTRASTIVE keywords  
    contrastive_keywords = [
        'compare', 'vs', 'versus', 'difference between', 'better', 'which is',
        'or', 'between'
    ]
    if any(kw in text_lower for kw in contrastive_keywords):
        if intent in ["OUT_OF_SCOPE", "SUITABILITY"]:
            # Check if there are multiple entities mentioned
            words = text_lower.split()
            if ' and ' in text_lower or ' or ' in text_lower:
                logger.info(f"Intent corrected from {intent} to CONTRASTIVE (keyword match)")  
                intent = "CONTRASTIVE"
                confidence = 0.85
    
    # COUNTERFACTUAL keywords
    counterfactual_keywords = [
        'what if', 'what happens if', 'can i', 'is it possible'
    ]
    if any(kw in text_lower for kw in counterfactual_keywords):
        if intent in ["OUT_OF_SCOPE", "WHAT_IF"]:
            logger.info(f"Intent corrected from {intent} to COUNTERFACTUAL (keyword match)")
            intent = "COUNTERFACTUAL"
            confidence = 0.85
    
    # YIELD_QUERY keywords
    yield_keywords = [
        'yield', 'production', 'harvest', 'output', 'how much', 'quantity'
    ]
    if any(kw in text_lower for kw in yield_keywords):
        if intent in ["OUT_OF_SCOPE", "DIAGNOSIS"]:
            logger.info(f"Intent corrected from {intent} to YIELD_QUERY (keyword match)")
            intent = "YIELD_QUERY"
            confidence = 0.85

    # 2. Low confidence / out-of-scope → still try to answer via LLM
    if confidence < settings.INTENT_CONFIDENCE_THRESHOLD or intent == "OUT_OF_SCOPE":
        logger.info("Low-confidence query — attempting LLM general response", confidence=confidence, intent=intent)
        _lang_map = {"en": "english", "ta": "tamil", "hi": "hindi"}
        _target_lang = _lang_map.get(language, "english")
        _result = None
        _explanation = None
        try:
            from app.services.qwen_service_api import get_qwen_service
            qwen = get_qwen_service()
            _combined = qwen.generate_combined_response(
                query=text, kg_data={}, target_language=_target_lang,
                intent="GENERAL", kg_relevant=False,
            )
            _result = _combined.get("answer")
            _explanation = _combined.get("explanation")
        except Exception as _e:
            logger.warning(f"LLM fallback for out-of-scope query failed: {_e}")
        if _result:
            _result = _ensure_answer_format(_result, language)
            _explanation = _ensure_explanation_format(_explanation or _result, _result, language)
            return {
                "intent": "OUT_OF_SCOPE",
                "entities": {},
                "result": _result,
                "explanation": _explanation or _result,
                "structured_answer": None,
                "kg_data": {},
                "agents_triggered": [],
                "evidence_nodes": [],
                "subgraph": {"nodes": [], "links": []},
                "alerts": [],
            }
        # LLM also unavailable — return a graceful minimal message
        return {
            "intent": "OUT_OF_SCOPE",
            "entities": {},
            "result": "I was unable to retrieve information for this query. Please try asking about a specific crop, disease, pest, or farming location.",
            "explanation": "No matching data was found in the Knowledge Graph and the language model is currently unavailable.",
            "structured_answer": None,
            "kg_data": {},
        }

    # 4. Entity extraction (dictionary from KG)
    start = time.time()
    client = None
    try:
        client = get_neo4j_client()
        kg_dict = client.get_kg_dictionary()
        logger.debug("KG dictionary loaded", dict_keys=list(kg_dict.keys()))
    except Exception as e:
        logger.warning("KG dictionary fetch failed, using fallback", error=str(e))
        kg_dict = {}
    try:
        entities_raw = extract_entities(text, kg_dict)
        timings["entity_extraction"] = time.time() - start
        logger.debug(
            "Entities extracted",
            entities=entities_raw,
        )
    except Exception as e:
        logger.error("Entity extraction failed", error=str(e))
        raise EntityExtractionError(f"Entity extraction error: {str(e)}")

    # 5. Entity linking
    start = time.time()
    try:
        if client is None:
            client = get_neo4j_client()
        kg_nodes = client.get_kg_nodes_by_type()
        print(f"\n[PIPELINE DEBUG] About to link entities: {entities_raw}")
        print(f"[PIPELINE DEBUG] KG nodes available: {list(kg_nodes.keys())}")
        entities_linked = link_entities_to_kg(entities_raw, kg_nodes)
        timings["entity_linking"] = time.time() - start
        print(f"[PIPELINE DEBUG] Entity linking returned: {entities_linked}")
        logger.info("Entities linked successfully", entities=entities_linked)
        # Debug: verify IDs are present
        for entity_type, entities_list in entities_linked.items():
            for entity in entities_list:
                if isinstance(entity, dict) and 'node_id' in entity:
                    logger.info(f"Linked entity: {entity.get('text')} -> ID={entity.get('node_id')} (type={type(entity.get('node_id'))})")
    except Exception as e:
        logger.error("Entity linking failed", error=str(e))
        raise EntityLinkingError(f"Entity linking error: {str(e)}")
    
    # 5b. No KG entities found — still generate an LLM answer, never block the user
    if intent not in ["OUT_OF_SCOPE"]:
        has_entities = any(len(entities_linked.get(et, [])) > 0 for et in ["crops", "diseases", "pests", "locations", "soils", "schemes"])
        if not has_entities:
            logger.info(f"No entities found for intent {intent} — using LLM general knowledge")
            _lang_map = {"en": "english", "ta": "tamil", "hi": "hindi"}
            _target_lang = _lang_map.get(language, "english")
            _result = None
            _explanation_raw = "The recommendation is based on practical agronomy guidance. Use local soil test and field observations to fine-tune decisions."
            _domain_warning = None if _is_agricultural_query(text, intent) else (
                "This query appears to be outside the agricultural domain. Answering from general knowledge."
            )
            try:
                from app.services.qwen_service_api import get_qwen_service
                qwen = get_qwen_service()
                _combined = qwen.generate_combined_response(
                    query=text, kg_data={}, target_language=_target_lang,
                    intent=intent, kg_relevant=False,
                )
                _result = _combined.get("answer")
                _explanation_raw = _combined.get("explanation") or _explanation_raw
            except Exception as e:
                logger.warning(f"LLM fallback failed: {str(e)}")
            if not _result:
                _result = "Based on standard agricultural practice, follow a crop- and stage-specific plan: monitor symptoms early, apply preventive control, and adjust irrigation and nutrients using soil-test guidance."
            _result = _ensure_answer_format(_result, language)
            _explanation, _props_kg = _parse_properties_block(_explanation_raw)
            _explanation = _ensure_explanation_format(_explanation, _result, language)
            return {
                "intent": intent,
                "entities": entities_linked,
                "result": _result,
                "explanation": _explanation,
                "structured_answer": None,
                "kg_data": _props_kg,
                "domain_warning": _domain_warning,
                "timings": {},
                "agents_triggered": [],
                "evidence_nodes": [],
                "subgraph": {"nodes": [], "links": []},
                "alerts": [],
            }

    # 6. Multi-Agent Orchestration (Pure KG-based, no external APIs)
    start = time.time()
    try:
        # Use multi-agent orchestrator
        orchestrator = get_multi_agent_orchestrator()
        context = {"query": text, "language": language}
        agent_results = orchestrator.coordinate(intent, entities_linked, context)
        timings["multi_agent_orchestration"] = time.time() - start
        
        # Format agent results into response structure
        answer = agent_results.get("summary", "")
        structured_answer = agent_results.get("unified_data", {})
        explanation = ""
        
        # Build explanation from agent results (explainability)
        for agent_name, agent_result in agent_results.get("agent_results", {}).items():
            explanation += f"\n🤖 {agent_name.upper()} AGENT:\n"
            explanation += f"  {agent_result['summary']}\n"
        
        logger.info(f"Multi-agent orchestration completed. Agents executed: {agent_results.get('agents_executed', [])}")
    except Exception as e:
        logger.error("Multi-agent orchestration failed", error=str(e))
        raise

    # 7. Generate natural language response using Qwen (with KG grounding if relevant)
    _lang_map = {"en": "english", "ta": "tamil", "hi": "hindi"}
    _target_lang = _lang_map.get(language, "english")
    start = time.time()
    result = None
    explanation = None
    unified_data = agent_results.get("unified_data", {})

    # Check whether the retrieved KG data actually addresses this query
    from app.services.response_builder import check_kg_relevance
    kg_relevant, relevance_reason = check_kg_relevance(intent, unified_data)
    logger.info(f"KG relevance: {kg_relevant} ({relevance_reason})")
    weak_kg_evidence = (not kg_relevant) and bool(unified_data)

    try:
        from app.services.qwen_service_api import get_qwen_service
        qwen = get_qwen_service()
        
        # Single call - generate both answer and explanation together
        combined_response = qwen.generate_combined_response(
            query=text,
            kg_data=unified_data,
            target_language=_target_lang,
            intent=intent,
            kg_relevant=kg_relevant,
            weak_evidence=weak_kg_evidence,
            allow_clarification=True,
        )
        
        # Split the combined response
        result = combined_response.get("answer", "")
        explanation = combined_response.get("explanation", "")
        if combined_response.get("mode") == "clarification":
            result = combined_response.get("follow_up_question") or result
            explanation = explanation or "More information is required before providing a final recommendation."
        else:
            result = _ensure_answer_format(result, language)
            explanation = _ensure_explanation_format(explanation, result, language)
        
        timings["response_generation"] = time.time() - start
        logger.info("Qwen combined response generated successfully")
    except Exception as e:
        timings["response_generation"] = time.time() - start
        logger.warning(f"Qwen generation failed, falling back to template: {str(e)}")

    if not result:
        try:
            result = format_agent_results(intent, agent_results.get("agent_results", {}), entities_linked)
        except Exception as e:
            logger.error(f"Template formatting failed: {str(e)}")
            explanation_parts = []
            for agent_name, agent_result in agent_results.get("agent_results", {}).items():
                explanation_parts.append(f"{agent_name}: {agent_result.get('summary', 'No summary')}")
            result = "\n".join(explanation_parts) if explanation_parts else "Unable to process query. Please try rephrasing."

    if not explanation:
        try:
            explanation = format_agent_results(intent, agent_results.get("agent_results", {}), entities_linked)
        except Exception as e:
            logger.error(f"Explanation fallback failed: {str(e)}")
            explanation = "Detailed explanation unavailable."

    # 8. Return explainable hybrid response
    timings["total_time"] = time.time() - start_total

    logger.info("Pipeline performance", timings=timings)
    print(f"\n{'='*60}")
    print(f"PERFORMANCE METRICS:")
    print(f"{'='*60}")
    for stage, duration in timings.items():
        print(f"{stage:.<40} {duration:.2f}s")
    print(f"{'='*60}\n")

    # 9. Build explainability extensions (subgraph, evidence, alerts) - OPTIONAL FOR SPEED
    agents_triggered = agent_results.get("agents_executed", [])
    evidence_nodes = get_evidence_nodes(entities_linked)
    subgraph = {"nodes": [], "links": []}  # Skip subgraph generation to save time
    alerts: list = []  # Skip alerts generation to save time
    
    # Uncomment below to enable subgraph and alerts (adds ~2-3 seconds)
    # try:
    #     subgraph = get_query_subgraph(entities_linked)
    # except Exception as _sg_err:
    #     logger.warning(f"Subgraph generation failed: {_sg_err}")
    # try:
    #     alerts = generate_smart_alerts(intent, entities_linked, agent_results)
    # except Exception as _al_err:
    #     logger.warning(f"Smart alert generation failed: {_al_err}")

    return {
        "intent": intent,
        "confidence": confidence,
        "entities": entities_linked,
        "result": result,
        "explanation": explanation,
        "structured_answer": structured_answer,
        "kg_data": unified_data,
        "timings": timings,
        "agents_triggered": agents_triggered,
        "evidence_nodes": evidence_nodes,
        "subgraph": subgraph,
        "alerts": alerts,
    }


def _format_structured_data(structured_data: Dict[str, Any], intent: str, query: str = "") -> str:
    """
    Template-based formatter - no AI, just show the data!
    Each intent gets a specific template with actual data from KG.
    """
    if not structured_data:
        return ""
    
    sections = []
    
    # ========== DIAGNOSIS INTENT ==========
    if intent == "DIAGNOSIS" and "threats" in structured_data:
        crop = structured_data.get("crop", "your crop")
        threats = structured_data["threats"]
        diseases = threats.get("diseases", [])
        pests = threats.get("pests", [])
        
        # Header
        sections.append(f"🌾 **DIAGNOSIS RESULTS FOR {crop.upper()}**\n")
        
        # Disease threats
        if diseases:
            sections.append("⚠️ **DISEASE THREATS:**")
            for i, disease in enumerate(diseases[:8], 1):
                name = disease.get("name", "Unknown")
                severity = disease.get("severity", "")
                incidence = disease.get("incidence", 0)
                risk_pct = int(incidence * 100) if incidence else 0
                risk_emoji = "🔴" if risk_pct >= 70 else "🟡" if risk_pct >= 40 else "🟢"
                
                line = f"  {i}. **{name}**"
                if severity:
                    line += f" - Severity: {severity}"
                if risk_pct > 0:
                    line += f" - Risk: {risk_pct}% {risk_emoji}"
                sections.append(line)
            sections.append("")
        
        # Pest threats
        if pests:
            sections.append("🐛 **PEST THREATS:**")
            for i, pest in enumerate(pests[:8], 1):
                name = pest.get("name", "Unknown")
                damage_type = pest.get("damage_type", "")
                probability = pest.get("probability", 0)
                prob_pct = int(probability * 100) if probability else 0
                risk_emoji = "🔴" if prob_pct >= 70 else "🟡" if prob_pct >= 40 else "🟢"
                
                line = f"  {i}. **{name}**"
                if damage_type:
                    line += f" - Affects: {damage_type}"
                if prob_pct > 0:
                    line += f" - Risk: {prob_pct}% {risk_emoji}"
                sections.append(line)
            sections.append("")
        
        # Summary
        total = len(diseases) + len(pests)
        sections.append(f"📊 **SUMMARY:** {len(diseases)} disease(s) and {len(pests)} pest(s) identified for {crop}.")
    
    # ========== TREATMENT INTENT ==========
    elif intent == "TREATMENT":
        sections.append("💊 **TREATMENT RECOMMENDATIONS**\n")
        
        if "disease_treatments" in structured_data:
            treatments = structured_data["disease_treatments"].get("treatments", [])
            if treatments:
                sections.append("🦠 **FOR DISEASES:**")
                for i, t in enumerate(treatments[:8], 1):
                    name = t.get("name", "Unknown")
                    ttype = t.get("type", "")
                    efficacy = t.get("efficacy", 0)
                    eff_pct = int(efficacy * 100) if efficacy else 0
                    eff_emoji = "✅" if eff_pct >= 80 else "⚠️" if eff_pct >= 60 else "❌"
                    
                    line = f"  {i}. **{name}**"
                    if ttype:
                        line += f" ({ttype})"
                    if eff_pct > 0:
                        line += f" - Efficacy: {eff_pct}% {eff_emoji}"
                    sections.append(line)
                sections.append("")
        
        if "pest_treatments" in structured_data:
            treatments = structured_data["pest_treatments"].get("treatments", [])
            if treatments:
                sections.append("🪲 **FOR PESTS:**")
                for i, t in enumerate(treatments[:8], 1):
                    name = t.get("name", "Unknown")
                    ttype = t.get("type", "")
                    efficacy = t.get("efficacy", 0)
                    eff_pct = int(efficacy * 100) if efficacy else 0
                    eff_emoji = "✅" if eff_pct >= 80 else "⚠️" if eff_pct >= 60 else "❌"
                    
                    line = f"  {i}. **{name}**"
                    if ttype:
                        line += f" ({ttype})"
                    if eff_pct > 0:
                        line += f" - Efficacy: {eff_pct}% {eff_emoji}"
                    sections.append(line)
    
    # ========== CONTRASTIVE INTENT ==========
    elif intent == "CONTRASTIVE" and "comparison" in structured_data:
        crops = structured_data["comparison"]
        sections.append("🌾 **CROP COMPARISON**\n")
        
        for i, crop in enumerate(crops[:5], 1):
            name = crop.get("name", "Unknown")
            sections.append(f"**{i}. {name}**")
            
            if "yield_kg_per_hectare" in crop:
                sections.append(f"   • Yield: {crop['yield_kg_per_hectare']:,} kg/ha")
            if "msp_rs_per_quintal" in crop:
                sections.append(f"   • MSP: ₹{crop['msp_rs_per_quintal']}/quintal")
            if "duration_days" in crop:
                sections.append(f"   • Duration: {crop['duration_days']} days")
            sections.append("")
    
    # ========== SUITABILITY INTENT ==========
    elif intent == "SUITABILITY":
        sections.append("🌱 **CROP SUITABILITY ANALYSIS**\n")
        
        if "suitable_crops" in structured_data:
            crops = structured_data["suitable_crops"]
            if crops:
                sections.append("✅ **RECOMMENDED CROPS:**")
                for i, crop in enumerate(crops[:8], 1):
                    name = crop.get("name", "Unknown")
                    score = crop.get("suitability_score", 0)
                    score_pct = int(score * 100) if score else 0
                    sections.append(f"  {i}. **{name}** - Suitability: {score_pct}%")
    
    # ========== YIELD QUERY INTENT ==========
    elif intent == "YIELD_QUERY":
        sections.append("📈 **YIELD & ECONOMIC ANALYSIS**\n")
        
        if "yield_data" in structured_data:
            data = structured_data["yield_data"]
            for crop_data in data[:5]:
                name = crop_data.get("name", "Unknown")
                sections.append(f"**{name}:**")
                if "yield_kg_per_hectare" in crop_data:
                    sections.append(f"  • Yield: {crop_data['yield_kg_per_hectare']:,} kg/ha")
                if "msp_rs_per_quintal" in crop_data:
                    sections.append(f"  • MSP: ₹{crop_data['msp_rs_per_quintal']}/quintal")
                if "profit_estimate" in crop_data:
                    sections.append(f"  • Est. Profit: ₹{crop_data['profit_estimate']:,}/ha")
                sections.append("")
    
    # ========== SCHEME LOOKUP INTENT ==========
    elif intent == "SCHEME_LOOKUP":
        sections.append("💰 **GOVERNMENT SCHEMES & SUBSIDIES**\n")
        
        if "schemes" in structured_data:
            schemes = structured_data["schemes"]
            for i, scheme in enumerate(schemes[:8], 1):
                name = scheme.get("name", "Unknown Scheme")
                subsidy = scheme.get("subsidy_percentage", 0)
                sections.append(f"  {i}. **{name}** - Subsidy: {subsidy}%")
    
    # ========== CROP CONFLICT INTENT ==========
    elif intent == "CROP_CONFLICT":
        sections.append("⚔️ **CROP ROTATION CONFLICTS**\n")
        
        if "conflicts" in structured_data:
            conflicts = structured_data["conflicts"]
            for i, conflict in enumerate(conflicts[:8], 1):
                crop1 = conflict.get("crop1", "Crop A")
                crop2 = conflict.get("crop2", "Crop B")
                conflict_type = conflict.get("conflict_type", "Unknown")
                sections.append(f"  {i}. **{crop1}** ⚔️ **{crop2}** - {conflict_type}")
    
    return "\n".join(sections) if sections else ""
