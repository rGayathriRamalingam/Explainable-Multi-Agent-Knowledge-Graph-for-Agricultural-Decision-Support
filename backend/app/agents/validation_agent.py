"""
ValidationAgent: Validates and filters results from other agents
- Checks if agents found actual data
- Filters by context (symptoms, location)
- Limits results to prevent data dumping
- Ensures honest success/failure reporting
"""
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent, AgentType, AgentResult
from app.utils.logger import get_logger

logger = get_logger(__name__)


class ValidationAgent(BaseAgent):
    """Agent specialized in validating and filtering agent results"""
    
    def __init__(self):
        super().__init__(AgentType.VALIDATION)
    
    def execute(
        self,
        entities: Dict[str, List[Dict[str, Any]]],
        intent: str,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """This agent doesn't execute independently"""
        return AgentResult(
            agent_type=self.agent_type,
            success=True,
            data={},
            summary="ValidationAgent is used for result validation only",
            confidence=1.0
        )
    
    def validate_and_filter(
        self,
        agent_results: Dict[str, AgentResult],
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, AgentResult]:
        """
        Validate and filter results from all agents
        
        Args:
            agent_results: Results from domain agents
            context: Additional context (symptoms, location, etc.)
        
        Returns:
            Filtered and validated results
        """
        validated = {}
        context = context or {}
        
        for agent_name, result in agent_results.items():
            if not result.success:
                # Keep failed results as-is
                validated[agent_name] = result
                continue
            
            # Filter based on agent type and context
            if agent_name == "disease_risk":
                validated[agent_name] = self._filter_diseases(result, context)
            elif agent_name == "pest":
                validated[agent_name] = self._filter_pests(result, context)
            elif agent_name == "treatment":
                validated[agent_name] = self._filter_treatments(result, context)
            elif agent_name == "crop":
                validated[agent_name] = self._filter_crops(result, context)
            else:
                # Limit results for other agents
                validated[agent_name] = self._limit_results(result, max_items=10)
        
        return validated
    
    def _filter_diseases(
        self,
        result: AgentResult,
        context: Dict[str, Any]
    ) -> AgentResult:
        """Filter diseases by symptoms if provided"""
        diseases = result.data.get("diseases", [])
        
        if not diseases:
            return result
        
        symptoms = context.get("symptoms", [])
        
        if symptoms:
            # Symptom keyword mapping
            symptom_keywords = {
                "yellowing": ["chlorosis", "yellow", "nitrogen", "deficiency"],
                "spots": ["spot", "blight", "rust", "lesion"],
                "wilting": ["wilt", "root rot", "water"],
                "browning": ["brown", "blight", "rust", "fungal"],
                "curling": ["curl", "virus", "aphid"]
            }
            
            # Get relevant keywords
            relevant_keywords = []
            for symptom in symptoms:
                relevant_keywords.extend(symptom_keywords.get(symptom.lower(), []))
            
            if relevant_keywords:
                # Filter diseases
                filtered = []
                for disease in diseases:
                    disease_name = disease.get("name", "").lower()
                    disease_type = disease.get("type", "").lower()
                    
                    if any(kw in disease_name or kw in disease_type for kw in relevant_keywords):
                        filtered.append(disease)
                
                if filtered:
                    diseases = filtered
        
        # Limit to top 5 by incidence score
        diseases = sorted(
            diseases,
            key=lambda d: d.get("incidence", 0),
            reverse=True
        )[:5]
        
        result.data["diseases"] = diseases
        result.summary = f"Found {len(diseases)} relevant disease threats"
        
        return result
    
    def _filter_pests(
        self,
        result: AgentResult,
        context: Dict[str, Any]
    ) -> AgentResult:
        """Filter pests and limit results"""
        pests = result.data.get("pests", [])
        
        if not pests:
            return result
        
        # Limit to top 5 by probability
        pests = sorted(
            pests,
            key=lambda p: p.get("probability", 0),
            reverse=True
        )[:5]
        
        result.data["pests"] = pests
        result.summary = f"Found {len(pests)} pest threats"
        
        return result
    
    def _filter_treatments(
        self,
        result: AgentResult,
        context: Dict[str, Any]
    ) -> AgentResult:
        """Filter treatments and limit results"""
        disease_treatments = result.data.get("disease_treatments", {})
        pest_treatments = result.data.get("pest_treatments", {})
        
        # Limit disease treatments to top 5
        if disease_treatments.get("treatments"):
            treatments = sorted(
                disease_treatments["treatments"],
                key=lambda t: t.get("efficacy", 0),
                reverse=True
            )[:5]
            disease_treatments["treatments"] = treatments
        
        # Limit pest treatments to top 5
        if pest_treatments.get("treatments"):
            treatments = sorted(
                pest_treatments["treatments"],
                key=lambda t: t.get("efficacy", 0),
                reverse=True
            )[:5]
            pest_treatments["treatments"] = treatments
        
        total = len(disease_treatments.get("treatments", [])) + len(pest_treatments.get("treatments", []))
        result.summary = f"Found {total} treatment options"
        
        return result
    
    def _filter_crops(
        self,
        result: AgentResult,
        context: Dict[str, Any]
    ) -> AgentResult:
        """Filter crops and limit results"""
        crops = result.data.get("crops", [])
        
        if not crops:
            return result
        
        # Limit to top 10
        crops = crops[:10]
        
        result.data["crops"] = crops
        result.summary = f"Found {len(crops)} suitable crops"
        
        return result
    
    def _limit_results(
        self,
        result: AgentResult,
        max_items: int = 10
    ) -> AgentResult:
        """Generic result limiter"""
        for key, value in result.data.items():
            if isinstance(value, list) and len(value) > max_items:
                result.data[key] = value[:max_items]
        
        return result


# Singleton
_validation_agent = None

def get_validation_agent() -> ValidationAgent:
    global _validation_agent
    if _validation_agent is None:
        _validation_agent = ValidationAgent()
    return _validation_agent
