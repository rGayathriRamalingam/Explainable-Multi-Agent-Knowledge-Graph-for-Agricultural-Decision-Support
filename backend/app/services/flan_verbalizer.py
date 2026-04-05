"""
FLAN-T5 Zero-Shot Verbalizer Service
Converts KG query results into natural language responses using FLAN-T5 without fine-tuning
"""

from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
import torch
import json
from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger(__name__)


class FlanVerbalizer:
    """
    Uses FLAN-T5 in zero-shot mode to generate natural language responses
    from structured KG data based on user queries.
    """
    
    def __init__(self, model_name: str = "google/flan-t5-base"):
        """
        Initialize FLAN-T5 model for zero-shot verbalization
        
        Args:
            model_name: HuggingFace model name (default: flan-t5-base, 250M params)
                       Options: flan-t5-small (80M), flan-t5-base (250M), 
                               flan-t5-large (780M), flan-t5-xl (3B)
        """
        logger.info(f"Loading FLAN-T5 model: {model_name}")
        
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"Using device: {self.device}")
        
        # Load model and tokenizer
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
        self.model.to(self.device)
        self.model.eval()
        
        logger.info(f"FLAN-T5 model loaded successfully on {self.device}")
    
    def verbalize(
        self,
        query: str,
        kg_data: Dict[str, Any],
        intent: str,
        language: str = "en",
        max_length: int = 300,
        temperature: float = 0.7,
        top_p: float = 0.9
    ) -> str:
        """
        Generate natural language response from KG data using FLAN-T5 zero-shot
        
        Args:
            query: User's original question
            kg_data: Structured data from KG query
            intent: Detected intent (for context)
            language: Output language code (en, hi, mr, ta, etc.)
            max_length: Maximum response length in tokens
            temperature: Sampling temperature (higher = more creative)
            top_p: Nucleus sampling parameter
            
        Returns:
            Natural language response string
        """
        try:
            # Create instruction prompt for FLAN-T5
            prompt = self._create_instruction_prompt(query, kg_data, intent, language)
            
            logger.debug(f"Verbalization prompt: {prompt[:200]}...")
            
            # Tokenize input
            inputs = self.tokenizer(
                prompt,
                return_tensors="pt",
                max_length=512,
                truncation=True
            ).to(self.device)
            
            # Generate response
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_length=max_length,
                    temperature=temperature,
                    top_p=top_p,
                    do_sample=True,
                    num_beams=4,
                    early_stopping=True
                )
            
            # Decode response
            response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
            
            logger.info(f"Generated response ({len(response)} chars)")
            return response
            
        except Exception as e:
            logger.error(f"Verbalization error: {e}", exc_info=True)
            return self._fallback_response(kg_data)
    
    def _create_instruction_prompt(
        self,
        query: str,
        kg_data: Dict[str, Any],
        intent: str,
        language: str = "en"
    ) -> str:
        """
        Create instruction prompt for FLAN-T5 based on intent type and target language
        
        This prompt engineering is crucial for zero-shot performance.
        FLAN-T5 is instruction-tuned, so clear instructions work well.
        """
        # Format KG data as readable text
        data_summary = self._format_kg_data(kg_data, intent)
        
        # Language instruction suffix
        lang_instructions = {
            "en": "Write your response in clear English.",
            "hi": "Write your response in clear Hindi (हिन्दी में लिखें).",
            "mr": "Write your response in clear Marathi (मराठी में लिखें).",
            "ta": "Write your response in clear Tamil (தமிழில் எழுதவும்).",
            "te": "Write your response in clear Telugu (తెలుగులో రాయండి).",
            "bn": "Write your response in clear Bengali (বাংলায় লিখুন).",
            "gu": "Write your response in clear Gujarati (ગુજરાતીમાં લખો).",
            "kn": "Write your response in clear Kannada (ಕನ್ನಡದಲ್ಲಿ ಬರೆಯಿರಿ).",
            "pa": "Write your response in clear Punjabi (ਪੰਜਾਬੀ ਵਿੱਚ ਲਿਖੋ)."
        }
        lang_instruction = lang_instructions.get(language, lang_instructions["en"])
        
        # Intent-specific instructions with improved prompts
        if intent == "CONTRASTIVE" or intent == "crop_comparison":
            instruction = (
                f"You are an agricultural advisor. Compare the crops mentioned in this question: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Write a clear comparison in 3-4 sentences. Focus ONLY on:\n"
                f"1. Growing conditions (temperature, pH, duration)\n"
                f"2. Yield differences and economic returns (MSP, input costs)\n"
                f"3. Practical recommendation for farmers\n\n"
                f"Use the exact numbers from the data. Write naturally as if advising a farmer. "
                f"Start with 'When comparing these crops...' or similar.\n\n"
                f"{lang_instruction}"
            )
        
        elif intent == "SUITABILITY" or intent == "soil_suitability":
            instruction = (
                f"You are an agricultural expert. Answer this question: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Provide a helpful answer in 3-4 sentences that includes:\n"
                f"1. List the crops that are suitable\n"
                f"2. Explain WHY they match the soil/location requirements\n"
                f"3. Mention specific conditions (pH, climate, season)\n"
                f"4. Give one practical tip for farmers\n\n"
                f"Write naturally and conversationally. If data is limited, acknowledge it but provide helpful guidance.\n\n"
                f"{lang_instruction}"
            )
        
        elif intent == "RISK_ASSESSMENT" or intent == "disease_management":
            instruction = (
                f"You are a crop disease specialist. Answer this question: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Explain the disease in 3-4 sentences covering:\n"
                f"1. What is the disease and its cause (fungal/bacterial)\n"
                f"2. Key symptoms farmers should watch for\n"
                f"3. Which crops are most affected\n"
                f"4. Treatment or control methods if available in data\n\n"
                f"Use specific details from the data. Write clearly for farmers to understand and act upon.\n\n"
                f"{lang_instruction}"
            )
        
        elif intent == "TREATMENT" or intent == "pest_management":
            instruction = (
                f"You are a pest control expert. Answer this farmer's question: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Provide treatment advice in 3-4 sentences:\n"
                f"1. Identify the pest/disease mentioned in the question\n"
                f"2. Confirm which crops are affected\n"
                f"3. List specific treatments available (chemical, organic, biological)\n"
                f"4. Give application timing or preventive tips\n\n"
                f"Focus on answering the SPECIFIC question asked. Use treatment data if available, "
                f"otherwise suggest consulting local agricultural extension services.\n\n"
                f"{lang_instruction}"
            )
        
        elif intent == "SEASONAL" or intent == "seasonal_recommendation":
            instruction = (
                f"You are an agricultural advisor. Answer this question: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Recommend crops in 3-4 sentences that include:\n"
                f"1. List 3-5 crops ideal for the season/location mentioned\n"
                f"2. Explain why they suit the climate (temperature, rainfall patterns)\n"
                f"3. Mention economic benefits (market demand, MSP)\n"
                f"4. Note the best planting time if available\n\n"
                f"Write practically for farmers planning their seasonal cultivation.\n\n"
                f"{lang_instruction}"
            )
        
        elif intent == "PREDICTION" or intent == "yield_prediction":
            instruction = (
                f"You are a yield forecasting expert. Answer this question: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Provide yield information in 3-4 sentences:\n"
                f"1. State the expected yield (kg/hectare) for the crop\n"
                f"2. List factors affecting yield (soil, weather, inputs)\n"
                f"3. Compare with other crops if relevant\n"
                f"4. Suggest practices to maximize yield\n\n"
                f"Use specific numbers from the data. Be realistic and practical.\n\n"
                f"{lang_instruction}"
            )
        
        elif intent == "WEATHER" or intent == "weather_advisory":
            instruction = (
                f"You are a weather-based agricultural advisor. Answer: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Give weather-based advice in 3-4 sentences:\n"
                f"1. Recommend crops suitable for current/predicted weather\n"
                f"2. Explain climate requirements (temperature range, rainfall)\n"
                f"3. Suggest precautions for extreme weather\n"
                f"4. Optimal planting/harvesting windows\n\n"
                f"Write actionable advice farmers can implement immediately.\n\n"
                f"{lang_instruction}"
            )
        
        elif intent == "SCHEME" or intent == "scheme_info" or intent == "SCHEME_LOOKUP":
            instruction = (
                f"You are a government schemes expert. Answer this question: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Explain the scheme in 3-4 sentences:\n"
                f"1. Scheme name and main objective\n"
                f"2. Who is eligible (farmer categories, crops)\n"
                f"3. Key benefits (subsidies, insurance, support)\n"
                f"4. How and where to apply\n\n"
                f"Be clear about eligibility and application process. Use data provided.\n\n"
                f"{lang_instruction}"
            )
        
        elif intent == "YIELD_QUERY":
            instruction = (
                f"You are a yield forecasting expert. Answer this question: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Provide yield information in 3-4 sentences:\n"
                f"1. State the expected yield (kg/hectare) for the crop\n"
                f"2. List top producing locations if available\n"
                f"3. Compare with market price (MSP) if relevant\n"
                f"4. Suggest practices to maximize yield\n\n"
                f"Use specific numbers from the data. Be realistic and practical.\n\n"
                f"{lang_instruction}"
            )
        
        elif intent == "DIAGNOSIS":
            instruction = (
                f"You are a crop disease specialist. Answer this question: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Explain disease threats in 3-4 sentences covering:\n"
                f"1. Main diseases or pests identified from the data\n"
                f"2. Key symptoms farmers should watch for\n"
                f"3. Risk levels (high, medium, low) and severity\n"
                f"4. Suggest next steps (treatment query, preventive measures)\n\n"
                f"Use specific details from the data. Write clearly for farmers to understand and act upon.\n\n"
                f"{lang_instruction}"
            )
        
        elif intent == "CROP_CONFLICT":
            instruction = (
                f"You are a crop rotation expert. Answer this question: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Explain crop rotation conflicts in 3-4 sentences:\n"
                f"1. Identify which crops have rotation conflicts\n"
                f"2. Explain the type of conflict (nutrient depletion, disease carryover, etc.)\n"
                f"3. Describe severity and potential impact on yield\n"
                f"4. Suggest alternative crops or rotation strategies\n\n"
                f"Use conflict data if available, otherwise explain general rotation principles.\n\n"
                f"{lang_instruction}"
            )
        
        elif intent in ["COUNTERFACTUAL", "WHAT_IF"]:
            instruction = (
                f"You are a scenario planning expert. Answer this what-if question: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Analyze the scenario in 3-4 sentences:\n"
                f"1. Assess feasibility based on climate, soil, and season requirements\n"
                f"2. Identify potential challenges or advantages\n"
                f"3. Compare with current practices in the region if data available\n"
                f"4. Provide practical recommendation (proceed, adjust, or avoid)\n\n"
                f"Be realistic using data from knowledge graph. Help farmers make informed decisions.\n\n"
                f"{lang_instruction}"
            )
        
        else:  # generic_info, OUT_OF_SCOPE, or unknown
            instruction = (
                f"You are a knowledgeable agricultural advisor. Answer this question: {query}\n\n"
                f"Available Data:\n{data_summary}\n\n"
                f"Task: Provide a helpful answer in 3-4 sentences based on the data available.\n"
                f"Include specific facts, numbers, and practical recommendations.\n"
                f"If the data is insufficient, acknowledge it and provide general guidance.\n\n"
                f"Write naturally and conversationally, as if speaking to a farmer.\n\n"
                f"{lang_instruction}"
            )
        
        return instruction
    
    def _format_kg_data(self, kg_data: Dict[str, Any], intent: str) -> str:
        """
        Format KG data into clean, readable text for the prompt.
        Handles agent_results structure from multi-agent system.
        """
        if not kg_data:
            return "Limited data available in knowledge base. Provide general guidance based on agricultural best practices."
        
        lines = []
        
        # Handle agent_results structure from multi-agent system
        if "agent_results" in kg_data and kg_data["agent_results"]:
            lines.append("KNOWLEDGE GRAPH DATA (from Multi-Agent Analysis):")
            
            for agent_name, agent_data in kg_data["agent_results"].items():
                if not isinstance(agent_data, dict):
                    continue
                    
                data = agent_data.get("data", {})
                
                # Extract crops data
                if "crops" in data and data["crops"]:
                    lines.append("\nCROP INFORMATION:")
                    for crop in data["crops"][:3]:  # Top 3 crops
                        if isinstance(crop, dict):
                            name = crop.get("name", crop.get("crop_name", "Unknown"))
                            parts = [f"Name: {name}"]
                            if "yield_kg_per_hectare" in crop and crop["yield_kg_per_hectare"]:
                                parts.append(f"Yield: {crop['yield_kg_per_hectare']} kg/ha")
                            if "msp_rs_per_quintal" in crop and crop["msp_rs_per_quintal"]:
                                parts.append(f"MSP: ₹{crop['msp_rs_per_quintal']}/quintal")
                            if "duration_days" in crop and crop["duration_days"]:
                                parts.append(f"Duration: {crop['duration_days']} days")
                            lines.append(f"  • {', '.join(parts)}")
                
                # Extract diseases data
                if "diseases" in data and data["diseases"]:
                    lines.append("\nDISEASE THREATS:")
                    for disease in data["diseases"][:5]:  # Top 5 diseases
                        if isinstance(disease, dict):
                            name = disease.get("name", "Unknown")
                            severity = disease.get("severity", "")
                            incidence = disease.get("incidence", 0)
                            parts = [f"Name: {name}"]
                            if severity:
                                parts.append(f"Severity: {severity}")
                            if incidence:
                                parts.append(f"Risk: {int(incidence * 100)}%")
                            lines.append(f"  • {', '.join(parts)}")
                
                # Extract pests data
                if "pests" in data and data["pests"]:
                    lines.append("\nPEST THREATS:")
                    for pest in data["pests"][:5]:  # Top 5 pests
                        if isinstance(pest, dict):
                            name = pest.get("name", "Unknown")
                            damage = pest.get("damage_type", "")
                            prob = pest.get("probability", 0)
                            parts = [f"Name: {name}"]
                            if damage:
                                parts.append(f"Affects: {damage}")
                            if prob:
                                parts.append(f"Risk: {int(prob * 100)}%")
                            lines.append(f"  • {', '.join(parts)}")
                
                # Extract treatment data
                if "treatments" in data and data["treatments"]:
                    lines.append("\nTREATMENT OPTIONS:")
                    for treatment in data["treatments"][:5]:  # Top 5 treatments
                        if isinstance(treatment, dict):
                            name = treatment.get("name", "Unknown")
                            efficacy = treatment.get("efficacy", 0)
                            parts = [f"Name: {name}"]
                            if efficacy:
                                parts.append(f"Efficacy: {int(efficacy * 100)}%")
                            lines.append(f"  • {', '.join(parts)}")
                
                # Extract scheme data
                if "schemes" in data and data["schemes"]:
                    lines.append("\nGOVERNMENT SCHEMES:")
                    for scheme in data["schemes"][:3]:  # Top 3 schemes
                        if isinstance(scheme, dict):
                            name = scheme.get("name", "Unknown")
                            subsidy = scheme.get("subsidy", 0)
                            parts = [f"Scheme: {name}"]
                            if subsidy:
                                parts.append(f"Subsidy: {int(subsidy * 100)}%")
                            lines.append(f"  • {', '.join(parts)}")
        
        # Fallback to summary data
        elif "summary" in kg_data and kg_data["summary"]:
            lines.append("KNOWLEDGE GRAPH DATA:")
            for summary_key, summary_value in kg_data["summary"].items():
                if isinstance(summary_value, dict):
                    for category, items in summary_value.items():
                        if items and isinstance(items, list):
                            lines.append(f"\n{category.upper()}:")
                            for item in items[:5]:
                                if isinstance(item, dict):
                                    item_parts = [f"{k}: {v}" for k, v in list(item.items())[:4] if v is not None]
                                    lines.append(f"  • {', '.join(item_parts)}")
                elif isinstance(summary_value, list):
                    lines.append(f"\n{summary_key.replace('_', ' ').upper()}:")
                    for item in summary_value[:5]:
                        if isinstance(item, dict):
                            item_parts = [f"{k}: {v}" for k, v in list(item.items())[:4] if v is not None]
                            lines.append(f"  • {', '.join(item_parts)}")
                        else:
                            lines.append(f"  • {item}")
        
        # Priority fields for different entity types
        priority_fields = {
            "Crop": ["name", "yield_kg_per_hectare", "msp_rs_per_quintal", "temp_min_c", "temp_max_c", 
                     "ph_min", "ph_max", "duration_days", "input_cost_level"],
            "Disease": ["name", "pathogen_type", "severity", "symptoms", "temp_min_c", "temp_max_c"],
            "Pest": ["name", "type", "damage_level", "affected_crop_parts"],
            "Treatment": ["name", "type", "application_method", "dosage", "effectiveness"],
            "Location": ["name", "climate_type", "rainfall_mm_avg", "temp_avg_c"],
            "Soil": ["type", "ph", "organic_matter_percent", "drainage"],
            "Season": ["name", "start_month", "end_month", "suitable_crops"]
        }
        
        # Add node-based data
        if "nodes" in kg_data and kg_data["nodes"]:
            if not lines:  # Only add header if summary wasn't present
                lines.append("ENTITY PROPERTIES:")
            for idx, node in enumerate(kg_data["nodes"][:5], 1):  # Limit to 5 nodes
                node_type = node.get("labels", ["Unknown"])[0] if "labels" in node else "Entity"
                props = node.get("properties", {})
                
                # Get priority fields for this node type
                fields = priority_fields.get(node_type, list(props.keys()))
                
                # Build clean property string with only relevant fields
                prop_parts = []
                name = props.get("name", f"{node_type} {idx}")
                
                for field in fields:
                    if field != "name" and field in props and props[field] is not None:
                        value = props[field]
                        # Clean up field names
                        clean_field = field.replace("_", " ").title()
                        prop_parts.append(f"{clean_field}: {value}")
                
                if prop_parts:
                    lines.append(f"\n{node_type}: {name}")
                    lines.append("  " + ", ".join(prop_parts[:6]))  # Limit to 6 fields
        
        # Add relationship data (less detailed now since summary covers most)
        if "relationships" in kg_data and kg_data["relationships"] and len(lines) < 10:
            lines.append("\n\nKEY RELATIONSHIPS:")
            for rel in kg_data["relationships"][:5]:  # Limit to 5 relationships
                rel_type = rel.get("type", "RELATED_TO")
                source = rel.get("source", {})
                target = rel.get("target", {})
                
                source_name = source.get("properties", {}).get("name", "Unknown")
                target_name = target.get("properties", {}).get("name", "Unknown")
                
                # Human-readable relationship
                rel_readable = rel_type.replace("_", " ").lower()
                lines.append(f"  • {source_name} {rel_readable} {target_name}")
        
        result = "\n".join(lines) if lines else "Minimal data available. Provide general agricultural guidance."
        
        # Truncate if too long (keep under 1500 chars for context window)
        if len(result) > 1500:
            result = result[:1500] + "\n...(additional data truncated)"
        
        return result
    
    def _fallback_response(self, kg_data: Dict[str, Any]) -> str:
        """
        Fallback response if verbalization fails - clean format without JSON dump
        """
        if not kg_data:
            return "I apologize, but I couldn't find relevant information in the knowledge base to answer your question."
        
        # Extract key information without dumping raw JSON
        response_parts = []
        
        if "agent_results" in kg_data:
            for agent_name, agent_data in kg_data.get("agent_results", {}).items():
                if isinstance(agent_data, dict) and "summary" in agent_data:
                    response_parts.append(f"{agent_name.replace('_', ' ').title()}: {agent_data['summary']}")
        
        if response_parts:
            return "Based on the knowledge graph analysis:\n" + "\n".join(response_parts)
        
        return "I apologize, but I'm having difficulty generating a detailed response. The agricultural knowledge graph has been queried, but data formatting encountered an issue. Please try rephrasing your question."


# Singleton instance for reuse (model loading is expensive)
_verbalizer_instance: Optional[FlanVerbalizer] = None


def get_verbalizer(model_name: str = "google/flan-t5-base") -> FlanVerbalizer:
    """
    Get or create singleton verbalizer instance
    
    Args:
        model_name: HuggingFace model name
        
    Returns:
        FlanVerbalizer instance
    """
    global _verbalizer_instance
    
    if _verbalizer_instance is None:
        _verbalizer_instance = FlanVerbalizer(model_name)
    
    return _verbalizer_instance
