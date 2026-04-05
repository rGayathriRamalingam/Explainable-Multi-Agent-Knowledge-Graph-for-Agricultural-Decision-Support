"""
Template-based response formatter
Formats agent results into structured, readable responses
NO data dumping - shows top N results with clear formatting
"""
from typing import Any, Dict, List
import re


def _clean_name(name: str) -> str:
    """Normalize KG node names for user-facing output."""
    if not name:
        return "Unknown"
    cleaned = re.sub(r"(?:_Var)?_\d+$", "", str(name)).strip()
    return cleaned.replace("_", " ")


def format_diagnosis_response(crop_name: str, diseases: List[Dict], pests: List[Dict]) -> str:
    """Format diagnosis results with template"""
    
    lines = [f"🌾 DIAGNOSIS: {crop_name}", ""]
    
    if diseases:
        lines.append(f"⚠️ DISEASE THREATS ({len(diseases)} found):")
        for i, d in enumerate(diseases[:5], 1):
            name = d.get("name", "Unknown")
            severity = d.get("severity", "Unknown")
            incidence = d.get("incidence", 0)
            risk_pct = int(incidence * 100) if incidence else 0
            risk_emoji = "🔴" if risk_pct >= 70 else "🟡" if risk_pct >= 40 else "🟢"
            lines.append(f"  {i}. {name} - Severity: {severity} - Risk: {risk_pct}% {risk_emoji}")
        lines.append("")
    
    if pests:
        lines.append(f"🐛 PEST THREATS ({len(pests)} found):")
        for i, p in enumerate(pests[:5], 1):
            name = p.get("name", "Unknown")
            damage = p.get("damage_type", "Unknown")
            prob = p.get("probability", 0)
            prob_pct = int(prob * 100) if prob else 0
            risk_emoji = "🔴" if prob_pct >= 70 else "🟡" if prob_pct >= 40 else "🟢"
            lines.append(f"  {i}. {name} - Damage: {damage} - Risk: {prob_pct}% {risk_emoji}")
        lines.append("")
    
    # Summary
    high_risk_diseases = sum(1 for d in diseases if d.get("incidence", 0) > 0.7)
    high_risk_pests = sum(1 for p in pests if p.get("probability", 0) > 0.7)
    total_high_risk = high_risk_diseases + high_risk_pests
    
    if total_high_risk > 0:
        lines.append(f"📊 RISK ANALYSIS: {total_high_risk} high-risk threat(s) identified")
        lines.append("💡 RECOMMENDATION: Immediate action recommended. Check treatment options.")
    else:
        lines.append("📊 RISK ANALYSIS: Low overall risk")
        lines.append("💡 RECOMMENDATION: Monitor regularly. Preventive measures recommended.")
    
    return "\n".join(lines)


def format_treatment_response(disease_treatments: Dict, pest_treatments: Dict) -> str:
    """Format treatment results with template"""
    
    lines = ["💊 TREATMENT RECOMMENDATIONS", ""]
    
    if disease_treatments and disease_treatments.get("treatments"):
        treatments = disease_treatments["treatments"]
        lines.append(f"✅ FOR DISEASES ({len(treatments)} options):")
        for i, t in enumerate(treatments[:5], 1):
            name = t.get("name", "Unknown")
            ttype = t.get("type", "Unknown")
            efficacy = t.get("efficacy", 0)
            eff_pct = int(efficacy * 100) if efficacy else 0
            eff_emoji = "✅" if eff_pct >= 80 else "⚠️" if eff_pct >= 60 else "❌"
            lines.append(f"  {i}. {name} ({ttype}) - Efficacy: {eff_pct}% {eff_emoji}")
        lines.append("")
    
    if pest_treatments and pest_treatments.get("treatments"):
        treatments = pest_treatments["treatments"]
        lines.append(f"🪲 FOR PESTS ({len(treatments)} options):")
        for i, t in enumerate(treatments[:5], 1):
            name = t.get("name", "Unknown")
            ttype = t.get("type", "Unknown")
            efficacy = t.get("efficacy", 0)
            eff_pct = int(efficacy * 100) if efficacy else 0
            eff_emoji = "✅" if eff_pct >= 80 else "⚠️" if eff_pct >= 60 else "❌"
            lines.append(f"  {i}. {name} ({ttype}) - Efficacy: {eff_pct}% {eff_emoji}")
        lines.append("")
    
    lines.append("💡 RECOMMENDATION: Consult local agricultural expert for application guidance.")
    
    return "\n".join(lines)


def format_suitability_response(location_name: str, crops: List[Dict]) -> str:
    """Format crop suitability results with template"""

    clean_location = _clean_name(location_name)
    lines = [f"Crop recommendations for {clean_location}", ""]

    if crops:
        unique_crops = []
        seen = set()
        for c in crops:
            base_name = _clean_name(c.get("name", "Unknown"))
            key = base_name.lower()
            if key in seen:
                continue
            seen.add(key)
            unique_crops.append((base_name, c))

        best_name, best_crop = unique_crops[0]
        best_yield = best_crop.get("yield", 0)
        best_suit = int((best_crop.get("suitability_score", 0) or 0) * 100)

        lines.append(f"Best crop: {best_name} (Suitability: {best_suit}%, Yield: {best_yield:,} kg/ha)")
        lines.append("")
        lines.append("Top alternatives:")
        for i, (name, c) in enumerate(unique_crops[1:4], 1):
            y = c.get("yield", 0)
            s = int((c.get("suitability_score", 0) or 0) * 100)
            lines.append(f"  {i}. {name} - Suitability: {s}%, Yield: {y:,} kg/ha")

    return "\n".join(lines)


def format_comparison_response(crops: List[Dict]) -> str:
    """Format crop comparison results with template"""
    
    lines = ["📊 CROP COMPARISON", ""]
    
    for i, crop in enumerate(crops[:5], 1):
        name = crop.get("name", "Unknown")
        lines.append(f"**{i}. {name}**")
        
        if "yield" in crop:
            lines.append(f"   • Yield: {crop['yield']:,} kg/ha")
        if "msp" in crop:
            lines.append(f"   • MSP: ₹{crop['msp']}/quintal")
        if "duration" in crop:
            lines.append(f"   • Duration: {crop['duration']} days")
        if "water" in crop:
            lines.append(f"   • Water Requirement: {crop['water']}")
        if "cost" in crop:
            lines.append(f"   • Input Cost: {crop['cost']}")
        
        lines.append("")
    
    return "\n".join(lines)


def format_scheme_response(crop_name: str, schemes: List[Dict]) -> str:
    """Format government scheme results with template"""
    
    lines = [f"💰 GOVERNMENT SCHEMES for {crop_name}", ""]
    
    if schemes:
        lines.append(f"AVAILABLE SCHEMES ({len(schemes)} found):")
        for i, s in enumerate(schemes[:10], 1):
            name = s.get("name", "Unknown")
            stype = s.get("type", "Unknown")
            focus = s.get("focus_area", "")
            lines.append(f"  {i}. {name} ({stype})")
            if focus:
                lines.append(f"      Focus: {focus}")
        lines.append("")
        lines.append("💡 RECOMMENDATION: Contact local agriculture office for eligibility and application process.")
    
    return "\n".join(lines)


def format_yield_response(crops: List[Dict]) -> str:
    """Format yield query results with template"""
    
    lines = ["📈 YIELD & ECONOMIC ANALYSIS", ""]
    
    for crop in crops[:5]:
        name = crop.get("name", "Unknown")
        lines.append(f"**{name}:**")
        
        if "average_yield" in crop:
            lines.append(f"  • Yield: {crop['average_yield']:,} kg/ha")
        if "msp" in crop:
            lines.append(f"  • MSP: ₹{crop['msp']}/quintal")
        if "duration" in crop:
            lines.append(f"  • Duration: {crop['duration']} days")
        
        lines.append("")
    
    return "\n".join(lines)


def format_agent_results(intent: str, agent_results: Dict[str, Any], entities: Dict) -> str:
    """
    Main formatter - routes to appropriate template based on intent
    """
    
    if intent == "DIAGNOSIS":
        crop_name = entities.get("crops", [{}])[0].get("node_name", "Unknown Crop")
        diseases = agent_results.get("disease_risk", {}).get("data", {}).get("diseases", [])
        pests = agent_results.get("pest", {}).get("data", {}).get("pests", [])
        return format_diagnosis_response(crop_name, diseases, pests)
    
    elif intent == "TREATMENT":
        disease_treatments = agent_results.get("treatment", {}).get("data", {}).get("disease_treatments", {})
        pest_treatments = agent_results.get("treatment", {}).get("data", {}).get("pest_treatments", {})
        return format_treatment_response(disease_treatments, pest_treatments)
    
    elif intent == "SUITABILITY":
        location_name = entities.get("locations", [{}])[0].get("node_name", "Unknown Location")
        crops = agent_results.get("crop", {}).get("data", {}).get("crops", [])
        if not crops:
            crops = agent_results.get("soil", {}).get("data", {}).get("crops", [])
        return format_suitability_response(location_name, crops)
    
    elif intent == "CONTRASTIVE":
        crops = agent_results.get("crop", {}).get("data", {}).get("crops", [])
        return format_comparison_response(crops)
    
    elif intent == "SCHEME_LOOKUP":
        crop_name = entities.get("crops", [{}])[0].get("node_name", "Unknown Crop")
        schemes = agent_results.get("scheme", {}).get("data", {}).get("schemes", [])
        return format_scheme_response(crop_name, schemes)
    
    elif intent == "YIELD_QUERY":
        crops = agent_results.get("crop", {}).get("data", {}).get("crops", [])
        if not crops:
            crops = agent_results.get("yield", {}).get("data", {}).get("crops", [])
        return format_yield_response(crops)
    
    else:
        # Generic formatting
        summary_parts = []
        for agent_name, result in agent_results.items():
            if result.get("success"):
                summary_parts.append(f"{agent_name}: {result.get('summary', '')}")
        return "\n".join(summary_parts) if summary_parts else "No results available"
