"""
Gemini API-based response generator for KG data.
Simple, clean responses based on actual KG data.
"""
import json
from typing import Dict, Any
import google.generativeai as genai

from app.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

# Configure Gemini
if settings.GEMINI_API_KEY:
    genai.configure(api_key=settings.GEMINI_API_KEY)


def generate_response_with_gemini(
    query: str,
    kg_data: Dict[str, Any],
    intent: str,
    language: str = "en"
) -> str:
    """
    Generate natural language response using Gemini API based on KG data.
    
    Args:
        query: User's original query
        kg_data: Structured data from knowledge graph (diseases, pests, crops, etc.)
        intent: Detected intent (DIAGNOSIS, TREATMENT, etc.)
        language: Response language (default: English)
    
    Returns:
        Natural language response
    """
    if not settings.GEMINI_API_KEY:
        logger.warning("Gemini API key not configured, returning structured data only")
        return _format_fallback(kg_data, intent)
    
    try:
        # Build prompt based on intent
        prompt = _build_prompt(query, kg_data, intent, language)
        
        # Call Gemini
        model = genai.GenerativeModel('gemini-1.5-flash')
        response = model.generate_content(prompt)
        
        if response and response.text:
            logger.info("Gemini response generated successfully")
            return response.text.strip()
        else:
            logger.warning("Gemini returned empty response")
            return _format_fallback(kg_data, intent)
            
    except Exception as e:
        logger.error(f"Gemini API failed: {str(e)}")
        return _format_fallback(kg_data, intent)


def _build_prompt(query: str, kg_data: Dict[str, Any], intent: str, language: str) -> str:
    """Build prompt for Gemini based on intent and KG data."""
    
    # Format KG data as readable text
    kg_text = _format_kg_data_for_prompt(kg_data, intent)
    
    prompt = f"""You are an agricultural expert assistant. Answer the farmer's question using ONLY the data provided below from our knowledge graph.

Farmer's Question: "{query}"
Intent: {intent}

Knowledge Graph Data:
{kg_text}

CRITICAL RULES - NO HALLUCINATION:
1. Use ONLY information present in the Knowledge Graph Data above
2. If data is missing or incomplete, explicitly state "Data not available in knowledge graph"
3. Do NOT add diseases, pests, treatments, or facts not listed above
4. Do NOT make up percentages, numbers, or statistics
5. Do NOT provide general agricultural advice beyond the data
6. If asked about something not in the data, say "I don't have that information in the knowledge graph"

Formatting Instructions:
1. Answer directly in {language}
2. List items with bullet points
3. Include numbers/percentages from the data
4. Use severity indicators: 🔴 High, 🟡 Medium, 🟢 Low
5. Be concise and factual
6. Format as markdown

Provide response now (using ONLY the data above):"""
    
    return prompt


def _format_kg_data_for_prompt(kg_data: Dict[str, Any], intent: str) -> str:
    """Format KG data into readable text for the prompt."""
    lines = []
    
    if intent == "DIAGNOSIS" and "threats" in kg_data:
        threats = kg_data["threats"]
        crop = kg_data.get("crop", "the crop")
        lines.append(f"Crop: {crop}")
        lines.append(f"Total threats: {threats.get('total_count', 0)}")
        
        # Diseases
        diseases = threats.get("diseases", [])
        if diseases:
            lines.append("\nDiseases identified:")
            for d in diseases[:10]:
                name = d.get("name", "Unknown")
                severity = d.get("severity", "")
                dtype = d.get("type", "")
                confidence = d.get("confidence", 0)
                incidence = d.get("incidence", 0)
                
                parts = [f"  - {name}"]
                if dtype:
                    parts.append(f"Type={dtype}")
                if severity:
                    parts.append(f"Severity={severity}")
                if confidence:
                    parts.append(f"Confidence={int(confidence*100)}%")
                elif incidence:
                    parts.append(f"Risk={int(incidence*100)}%")
                
                # Add matching symptoms if available
                symptoms = d.get("matching_symptoms", [])
                if symptoms:
                    parts.append(f"Symptoms={', '.join(symptoms)}")
                
                lines.append(", ".join(parts))
        
        # Pests
        pests = threats.get("pests", [])
        if pests:
            lines.append("\nPests identified:")
            for p in pests[:10]:
                name = p.get("name", "Unknown")
                damage_type = p.get("damage_type", "")
                probability = p.get("probability", 0)
                prob_pct = int(probability * 100) if probability else 0
                lines.append(f"  - {name}: Affects={damage_type}, Risk={prob_pct}%")
    
    elif intent == "TREATMENT":
        if "disease_treatments" in kg_data:
            treatments = kg_data["disease_treatments"].get("treatments", [])
            if treatments:
                lines.append("Disease treatments:")
                for t in treatments[:10]:
                    name = t.get("name", "Unknown")
                    ttype = t.get("type", "")
                    efficacy = t.get("efficacy", 0)
                    eff_pct = int(efficacy * 100) if efficacy else 0
                    lines.append(f"  - {name} ({ttype}): Efficacy={eff_pct}%")
        
        if "pest_treatments" in kg_data:
            treatments = kg_data["pest_treatments"].get("treatments", [])
            if treatments:
                lines.append("\nPest treatments:")
                for t in treatments[:10]:
                    name = t.get("name", "Unknown")
                    ttype = t.get("type", "")
                    efficacy = t.get("efficacy", 0)
                    eff_pct = int(efficacy * 100) if efficacy else 0
                    lines.append(f"  - {name} ({ttype}): Efficacy={eff_pct}%")
    
    elif intent == "CONTRASTIVE" and "comparison" in kg_data:
        crops = kg_data["comparison"]
        lines.append("Crop comparison:")
        for crop in crops[:5]:
            name = crop.get("name", "Unknown")
            lines.append(f"\n{name}:")
            if "yield_kg_per_hectare" in crop:
                lines.append(f"  Yield: {crop['yield_kg_per_hectare']} kg/ha")
            if "msp_rs_per_quintal" in crop:
                lines.append(f"  MSP: ₹{crop['msp_rs_per_quintal']}/quintal")
            if "duration_days" in crop:
                lines.append(f"  Duration: {crop['duration_days']} days")
    
    elif intent == "YIELD_QUERY":
        crops = kg_data.get("crops", [])
        if crops:
            lines.append("Crop yield data:")
            for crop in crops[:5]:
                name = crop.get("name", "Unknown")
                lines.append(f"\n{name}:")
                if "yield_kg_per_hectare" in crop:
                    lines.append(f"  Yield: {crop['yield_kg_per_hectare']} kg/ha")
                if "production_tonnes" in crop:
                    lines.append(f"  Production: {crop['production_tonnes']} tonnes")
        
        locations = kg_data.get("top_locations", [])
        if locations:
            lines.append("\nTop producing locations:")
            for loc in locations[:5]:
                lines.append(f"  - {loc.get('name', 'Unknown')}")
    
    elif intent == "SCHEME_LOOKUP":
        schemes = kg_data.get("schemes", [])
        if schemes:
            lines.append("Government schemes:")
            for scheme in schemes[:8]:
                name = scheme.get("name", "Unknown")
                benefit = scheme.get("benefit_amount", "")
                lines.append(f"  - {name}")
                if benefit:
                    lines.append(f"    Benefit: ₹{benefit}")
    
    else:
        # Generic format
        lines.append(json.dumps(kg_data, indent=2))
    
    return "\n".join(lines) if lines else "No data available"


def _format_fallback(kg_data: Dict[str, Any], intent: str) -> str:
    """Fallback response if Gemini fails."""
    return f"Based on the knowledge graph data for intent {intent}:\n\n" + json.dumps(kg_data, indent=2)
