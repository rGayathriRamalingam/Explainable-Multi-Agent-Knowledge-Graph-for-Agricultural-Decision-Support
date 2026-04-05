"""
Qwen 2.5-7B Service for Multilingual Response Generation
Handles Tamil, Hindi, and English translation and response generation
"""

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
import logging

logger = logging.getLogger(__name__)


class QwenService:
    def __init__(self, model_path="models/qwen_base"):
        """
        Initialize Qwen 2.5-7B model
        
        Args:
            model_path: Path to downloaded Qwen model (default: models/qwen_base)
        """
        self.model_path = model_path
        self.model = None
        self.tokenizer = None
        self._load_model()
    
    def _load_model(self):
        """Load Qwen model and tokenizer"""
        try:
            logger.info(f"Loading Qwen model from {self.model_path}...")
            
            self.tokenizer = AutoTokenizer.from_pretrained(
                self.model_path,
                trust_remote_code=True
            )
            
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_path,
                torch_dtype=torch.float32,  # Use float32 for CPU
                device_map="cpu",
                trust_remote_code=True,
            )
            
            logger.info("✅ Qwen model loaded successfully")
            
        except Exception as e:
            logger.error(f"Failed to load Qwen model: {e}")
            raise
    
    def translate_to_english(self, query: str, source_language: str) -> str:
        """
        Translate Tamil/Hindi/English query to English
        
        Args:
            query: User query in Tamil/Hindi/English
            source_language: 'tamil', 'hindi', or 'english'
        
        Returns:
            Translated English query
        """
        if source_language.lower() == "english":
            return query
        
        lang_name = source_language.capitalize()
        prompt = f"Translate {lang_name} to English. Preserve entity IDs exactly.\n\n{lang_name}: {query}"
        
        return self._generate(prompt, max_tokens=100)
    
    def generate_response(self, query: str, kg_data: dict, target_language: str) -> str:
        """
        Generate response in target language using KG data
        
        Args:
            query: Original user query
            kg_data: Knowledge graph data dictionary
            target_language: 'tamil', 'hindi', or 'english'
        
        Returns:
            Generated response in target language
        """
        # Format KG data
        kg_text = self._format_kg_data(kg_data)
        
        # Language-specific instructions
        lang_map = {
            "tamil": ("Tamil", "தகவல் கிடைக்கவில்லை"),
            "hindi": ("Hindi", "जानकारी उपलब्ध नहीं है"),
            "english": ("English", "Information not available")
        }
        
        lang_name, no_data_msg = lang_map.get(target_language.lower(), lang_map["english"])
        
        prompt = f"""Generate {lang_name} response using ONLY the provided Knowledge Graph data. Do NOT add external information. If data is missing, say '{no_data_msg}'.

Query ({lang_name}): {query}

Knowledge Graph Data:
{kg_text}"""
        
        return self._generate(prompt, max_tokens=200)
    
    def _format_kg_data(self, kg_data: dict) -> str:
        """Format KG data for prompt"""
        lines = []
        
        # Handle different intent types
        if "diseases" in kg_data:
            for disease in kg_data["diseases"]:
                lines.append(f"- {disease['name']} disease affects {kg_data.get('crop', 'crop')}")
        
        if "treatments" in kg_data:
            for treatment in kg_data["treatments"]:
                lines.append(f"- Treatment: {treatment['name']}")
        
        if "yield" in kg_data:
            lines.append(f"- Yield: {kg_data['yield']} kg/ha")
        
        if "msp" in kg_data:
            lines.append(f"- MSP: Rs.{kg_data['msp']}/quintal")
        
        if "suitability" in kg_data:
            lines.append(f"- Suitability: {kg_data['suitability']}")
        
        if "water_requirement" in kg_data:
            lines.append(f"- Water requirement: {kg_data['water_requirement']}")
        
        if "schemes" in kg_data:
            for scheme in kg_data["schemes"]:
                lines.append(f"- Scheme: {scheme['name']}")
        
        return "\n".join(lines) if lines else "No data available"
    
    def _generate(self, prompt: str, max_tokens: int = 150) -> str:
        """
        Generate text using Qwen model
        
        Args:
            prompt: Input prompt
            max_tokens: Maximum tokens to generate
        
        Returns:
            Generated text
        """
        try:
            inputs = self.tokenizer(prompt, return_tensors="pt")
            
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=max_tokens,
                    do_sample=False,  # Greedy decoding for consistency
                    pad_token_id=self.tokenizer.eos_token_id,
                )
            
            response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
            
            # Extract only the generated part (remove prompt)
            response = response.replace(prompt, "").strip()
            
            return response
            
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            return "Error generating response"


# Global instance
_qwen_service = None


def get_qwen_service(model_path="models/qwen_base") -> QwenService:
    """Get or create QwenService singleton"""
    global _qwen_service
    if _qwen_service is None:
        _qwen_service = QwenService(model_path)
    return _qwen_service
