"""
Gemini API-based response formatter.
ONLY formats KG data - does NOT generate content.
All responses must come from KG data provided.
"""
import json
from typing import Dict, Any, Optional
import google.generativeai as genai

from app.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

# Configure Gemini
if settings.GEMINI_API_KEY:
    genai.configure(api_key=settings.GEMINI_API_KEY)


class GeminiResponder:
    """Uses Gemini ONLY to format KG data into readable responses."""
    
    def __init__(self, model_name: str = "gemini-1.5-flash"):
        if settings.GEMINI_API_KEY:
            self.model = genai.GenerativeModel(model_name)
        else:
            self.model = None
        self.logger = get_logger(self.__class__.__name__)
    
    def generate_response(
        self,
        query: str,
        intent: str,
        kg_data: Dict[str, Any],
        language: str = "en"
    ) -> str:
        """
        Format KG data into natural language response.
        ONLY formats existing data - does NOT generate new content.
        
        Args:
            query: User's original query
            intent: Classified intent (DIAGNOSIS, TREATMENT, etc.)
            kg_data: Structured data from knowledge graph
            language: Output language (default: en)
        
        Returns:
            Formatted response from KG data only
        """
        if not self.model:
            return self._format_without_gemini(kg_data, intent, language)
        
        try:
            # Format KG data properly
            formatted_data = self._format_kg_data_for_prompt(kg_data, intent)
            
            # Check if we have sufficient data
            if not formatted_data or formatted_data.strip() == "No data available":
                return self._no_data_response(intent, language)
            
            # Build formatting-only prompt
            prompt = self._build_formatting_prompt(query, intent, formatted_data, language)
            
            # Generate formatted response
            response = self.model.generate_content(prompt)
            
            if response and response.text:
                formatted = response.text.strip()
                # Verify response contains actual data (not just template)
                if self._verify_kg_data_in_response(formatted, kg_data):
                    return formatted
                else:
                    self.logger.warning("Gemini response doesn't contain KG data, using direct formatting")
                    return self._format_without_gemini(kg_data, intent, language)
            else:
                return self._format_without_gemini(kg_data, intent, language)
                
        except Exception as e:
            self.logger.error(f"Gemini formatting failed: {str(e)}")
            return self._format_without_gemini(kg_data, intent, language)
    
    def _build_formatting_prompt(self, query: str, intent: str, formatted_data: str, language: str) -> str:
        """Build prompt that ONLY asks Gemini to format KG data."""
        
        # Strict formatting-only prompt
        prompt = f"""You are a text formatter. Your ONLY job is to format the provided Knowledge Graph data into a readable response.

CRITICAL RULES:
1. Use ONLY the data provided below - do NOT add, invent, or infer any information
2. Format the data clearly with sections, bullet points, and emojis
3. Include ALL numbers, percentages, and specific values from the data
4. Use emojis: 🌾 (crops), ⚠️ (diseases), 🐛 (pests), 💊 (treatments), 📊 (data), 💰 (schemes)
5. Write in {language} language
6. Structure with clear headings and bullet points
7. If data is missing for a field, skip it - do NOT make up values

Knowledge Graph Data:
{formatted_data}

User Query: "{query}"
Intent: {intent}

Task: Format the above KG data into a clear, readable response. Use the exact values from the data. Do not add any information not present in the data.

Format the response now:"""
        
        return prompt
    
    def _format_kg_data_for_prompt(self, kg_data: Dict[str, Any], intent: str) -> str:
        """Format KG data into readable text for formatting prompt."""
        if not kg_data:
            return "No data available"
        
        lines = []
        
        # Handle agent_results structure
        if "agent_results" in kg_data and kg_data["agent_results"]:
            lines.append("=== KNOWLEDGE GRAPH DATA ===")
            
            for agent_name, agent_data in kg_data["agent_results"].items():
                if not isinstance(agent_data, dict):
                    continue
                
                data = agent_data.get("data", {})
                summary = agent_data.get("summary", "")
                
                if summary:
                    lines.append(f"\n[{agent_name.upper()} AGENT]")
                    lines.append(f"Summary: {summary}")
                
                # Extract crops
                if "crops" in data and data["crops"]:
                    lines.append("\nCROPS:")
                    for crop in data["crops"][:10]:
                        if isinstance(crop, dict):
                            crop_info = []
                            if "name" in crop:
                                crop_info.append(f"Name: {crop['name']}")
                            if "yield_kg_per_hectare" in crop:
                                crop_info.append(f"Yield: {crop['yield_kg_per_hectare']} kg/ha")
                            if "msp_rs_per_quintal" in crop:
                                crop_info.append(f"MSP: ₹{crop['msp_rs_per_quintal']}/quintal")
                            if "duration_days" in crop:
                                crop_info.append(f"Duration: {crop['duration_days']} days")
                            if "temp_min_c" in crop and "temp_max_c" in crop:
                                crop_info.append(f"Temperature: {crop['temp_min_c']}-{crop['temp_max_c']}°C")
                            if "ph_min" in crop and "ph_max" in crop:
                                crop_info.append(f"pH: {crop['ph_min']}-{crop['ph_max']}")
                            if "water_requirement" in crop:
                                crop_info.append(f"Water: {crop['water_requirement']}")
                            if crop_info:
                                lines.append(f"  • {', '.join(crop_info)}")
                
                # Extract diseases
                if "diseases" in data and data["diseases"]:
                    lines.append("\nDISEASES:")
                    for disease in data["diseases"][:10]:
                        if isinstance(disease, dict):
                            disease_info = []
                            if "name" in disease:
                                disease_info.append(f"Name: {disease['name']}")
                            if "severity" in disease:
                                disease_info.append(f"Severity: {disease['severity']}")
                            if "type" in disease:
                                disease_info.append(f"Type: {disease['type']}")
                            if "incidence" in disease:
                                disease_info.append(f"Incidence: {int(disease['incidence'] * 100)}%")
                            elif "incidence_score" in disease:
                                disease_info.append(f"Incidence: {int(disease['incidence_score'] * 100)}%")
                            if "favorable_temp_min_c" in disease and "favorable_temp_max_c" in disease:
                                disease_info.append(f"Favorable Temp: {disease['favorable_temp_min_c']}-{disease['favorable_temp_max_c']}°C")
                            if disease_info:
                                lines.append(f"  • {', '.join(disease_info)}")
                
                # Extract pests
                if "pests" in data and data["pests"]:
                    lines.append("\nPESTS:")
                    for pest in data["pests"][:10]:
                        if isinstance(pest, dict):
                            pest_info = []
                            if "name" in pest:
                                pest_info.append(f"Name: {pest['name']}")
                            if "damage_type" in pest:
                                pest_info.append(f"Damage Type: {pest['damage_type']}")
                            if "probability" in pest:
                                pest_info.append(f"Probability: {int(pest['probability'] * 100)}%")
                            elif "infestation_probability" in pest:
                                pest_info.append(f"Probability: {int(pest['infestation_probability'] * 100)}%")
                            if pest_info:
                                lines.append(f"  • {', '.join(pest_info)}")
                
                # Extract treatments
                if "treatments" in data and data["treatments"]:
                    lines.append("\nTREATMENTS:")
                    for treatment in data["treatments"][:10]:
                        if isinstance(treatment, dict):
                            treatment_info = []
                            if "name" in treatment:
                                treatment_info.append(f"Name: {treatment['name']}")
                            if "type" in treatment:
                                treatment_info.append(f"Type: {treatment['type']}")
                            if "efficacy" in treatment:
                                treatment_info.append(f"Efficacy: {int(treatment['efficacy'] * 100)}%")
                            elif "efficacy_score" in treatment:
                                treatment_info.append(f"Efficacy: {int(treatment['efficacy_score'] * 100)}%")
                            if "application_method" in treatment:
                                treatment_info.append(f"Application: {treatment['application_method']}")
                            if "dosage" in treatment:
                                treatment_info.append(f"Dosage: {treatment['dosage']}")
                            if treatment_info:
                                lines.append(f"  • {', '.join(treatment_info)}")
                
                # Extract schemes
                if "schemes" in data and data["schemes"]:
                    lines.append("\nGOVERNMENT SCHEMES:")
                    for scheme in data["schemes"][:10]:
                        if isinstance(scheme, dict):
                            scheme_info = []
                            if "name" in scheme or "scheme_name" in scheme:
                                scheme_info.append(f"Name: {scheme.get('name') or scheme.get('scheme_name')}")
                            if "subsidy_percentage" in scheme:
                                scheme_info.append(f"Subsidy: {scheme['subsidy_percentage']}%")
                            if "benefits" in scheme:
                                scheme_info.append(f"Benefits: {scheme['benefits']}")
                            if "eligibility" in scheme:
                                scheme_info.append(f"Eligibility: {scheme['eligibility']}")
                            if scheme_info:
                                lines.append(f"  • {', '.join(scheme_info)}")
        
        # Handle unified_data structure
        elif "unified_data" in kg_data:
            unified = kg_data["unified_data"]
            lines.append("=== KNOWLEDGE GRAPH DATA ===")
            
            # Diagnosis data
            if "threats" in unified:
                threats = unified["threats"]
                if "crop" in unified:
                    lines.append(f"\nCROP: {unified['crop']}")
                
                if "diseases" in threats:
                    lines.append("\nDISEASES:")
                    for disease in threats["diseases"][:10]:
                        if isinstance(disease, dict):
                            parts = []
                            if "name" in disease:
                                parts.append(f"Name: {disease['name']}")
                            if "severity" in disease:
                                parts.append(f"Severity: {disease['severity']}")
                            if "incidence" in disease:
                                parts.append(f"Incidence: {int(disease['incidence'] * 100)}%")
                            if parts:
                                lines.append(f"  • {', '.join(parts)}")
                
                if "pests" in threats:
                    lines.append("\nPESTS:")
                    for pest in threats["pests"][:10]:
                        if isinstance(pest, dict):
                            parts = []
                            if "name" in pest:
                                parts.append(f"Name: {pest['name']}")
                            if "damage_type" in pest:
                                parts.append(f"Damage: {pest['damage_type']}")
                            if "probability" in pest:
                                parts.append(f"Probability: {int(pest['probability'] * 100)}%")
                            if parts:
                                lines.append(f"  • {', '.join(parts)}")
            
            # Treatment data
            if "disease_treatments" in unified:
                dt = unified["disease_treatments"]
                if "treatments" in dt:
                    lines.append("\nDISEASE TREATMENTS:")
                    for t in dt["treatments"][:10]:
                        if isinstance(t, dict):
                            parts = []
                            if "name" in t:
                                parts.append(f"Name: {t['name']}")
                            if "efficacy" in t:
                                parts.append(f"Efficacy: {int(t['efficacy'] * 100)}%")
                            if parts:
                                lines.append(f"  • {', '.join(parts)}")
            
            # Suitability data
            if "suitable_crops" in unified:
                lines.append("\nSUITABLE CROPS:")
                for crop in unified["suitable_crops"][:10]:
                    if isinstance(crop, dict):
                        parts = []
                        if "name" in crop or "crop_name" in crop:
                            parts.append(f"Name: {crop.get('name') or crop.get('crop_name')}")
                        if "suitability_score" in crop:
                            parts.append(f"Suitability: {int(crop['suitability_score'] * 100)}%")
                        if parts:
                            lines.append(f"  • {', '.join(parts)}")
            
            # Comparison data
            if "comparison" in unified:
                lines.append("\nCROP COMPARISON:")
                for crop in unified["comparison"][:5]:
                    if isinstance(crop, dict):
                        parts = []
                        if "name" in crop:
                            parts.append(f"Name: {crop['name']}")
                        if "yield_kg_per_hectare" in crop:
                            parts.append(f"Yield: {crop['yield_kg_per_hectare']} kg/ha")
                        if "msp_rs_per_quintal" in crop:
                            parts.append(f"MSP: ₹{crop['msp_rs_per_quintal']}/quintal")
                        if parts:
                            lines.append(f"  • {', '.join(parts)}")
        
        # Handle summary structure
        elif "summary" in kg_data:
            summary = kg_data["summary"]
            lines.append("=== KNOWLEDGE GRAPH DATA ===")
            for key, value in summary.items():
                if isinstance(value, dict):
                    lines.append(f"\n{key.upper()}:")
                    for sub_key, sub_value in value.items():
                        if isinstance(sub_value, list):
                            lines.append(f"  {sub_key}:")
                            for item in sub_value[:5]:
                                if isinstance(item, dict):
                                    item_str = ", ".join([f"{k}: {v}" for k, v in list(item.items())[:3] if v is not None])
                                    if item_str:
                                        lines.append(f"    • {item_str}")
        
        result = "\n".join(lines) if lines else "No data available"
        
        # Limit length
        if len(result) > 3000:
            result = result[:3000] + "\n...(data truncated)"
        
        return result
    
    def _verify_kg_data_in_response(self, response: str, kg_data: Dict[str, Any]) -> bool:
        """Verify that response contains actual KG data, not just template."""
        # Check if response contains actual values (numbers, names) from KG
        # Simple heuristic: check for common KG field names
        kg_indicators = ["kg/ha", "₹", "%", "°C", "days"]
        return any(indicator in response for indicator in kg_indicators)
    
    def _format_without_gemini(self, kg_data: Dict[str, Any], intent: str, language: str) -> str:
        """Format KG data directly without Gemini."""
        formatted = self._format_kg_data_for_prompt(kg_data, intent)
        
        if not formatted or formatted == "No data available":
            return self._no_data_response(intent, language)
        
        # Simple direct formatting
        lines = []
        lines.append(f"📊 {intent.replace('_', ' ').title()} Results from Knowledge Graph:\n")
        lines.append(formatted)
        
        return "\n".join(lines)
    
    def _no_data_response(self, intent: str, language: str) -> str:
        """Response when no KG data is available."""
        lang_responses = {
            "en": "⚠️ No data found in the knowledge graph for this query. The knowledge graph may need more data for this topic.",
            "hi": "⚠️ इस क्वेरी के लिए ज्ञान ग्राफ में कोई डेटा नहीं मिला। इस विषय के लिए ज्ञान ग्राफ में अधिक डेटा की आवश्यकता हो सकती है।",
            "mr": "⚠️ या क्वेरीसाठी ज्ञान ग्राफमध्ये डेटा सापडला नाही. या विषयासाठी ज्ञान ग्राफमध्ये अधिक डेटा आवश्यक असू शकतो.",
        }
        return lang_responses.get(language, lang_responses["en"])


# Singleton instance
_gemini_responder: Optional[GeminiResponder] = None


def get_gemini_responder() -> GeminiResponder:
    """Get singleton GeminiResponder instance."""
    global _gemini_responder
    if _gemini_responder is None:
        _gemini_responder = GeminiResponder()
    return _gemini_responder
