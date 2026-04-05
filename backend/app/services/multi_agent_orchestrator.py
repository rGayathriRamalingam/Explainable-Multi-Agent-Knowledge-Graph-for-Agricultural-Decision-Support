"""
MULTI-AGENT ORCHESTRATOR
Coordinates multiple specialized agents based on user intent.

Intent-to-Agent Mapping:
- DIAGNOSIS → CropAgent + DiseaseRiskAgent + PestAgent
- TREATMENT → DiseaseRiskAgent + PestAgent + TreatmentAgent
- RISK_ASSESSMENT → CropAgent + DiseaseRiskAgent + PestAgent
- CONTRASTIVE → CropAgent (multi-instance)
- SUITABILITY → SoilAgent + LocationAgent + CropAgent
- YIELD_QUERY → CropAgent + YieldAgent + LocationAgent
- SCHEME_LOOKUP → CropAgent + SchemeAgent
- CROP_CONFLICT → CropAgent + ConflictAgent
- COUNTERFACTUAL → Multiple agents based on scenario
- WHAT_IF → Multiple agents based on scenario
"""
from typing import Any, Dict, List, Tuple,Optional
import asyncio
from concurrent.futures import ThreadPoolExecutor

from app.agents.base import AgentResult
from app.agents.crop_agent import get_crop_agent
from app.agents.disease_risk_agent import get_disease_risk_agent
from app.agents.pest_agent import get_pest_agent
from app.agents.treatment_agent import get_treatment_agent
from app.agents.soil_agent import get_soil_agent
from app.agents.scheme_agent import get_scheme_agent
from app.agents.conflict_agent import get_conflict_agent
from app.agents.yield_agent import get_yield_agent
from app.agents.validation_agent import get_validation_agent
from app.utils.logger import get_logger

logger = get_logger(__name__)


class MultiAgentOrchestrator:
    """Orchestrates multiple agents based on user intent."""
    
    def __init__(self):
        self.logger = logger
        self.executor = ThreadPoolExecutor(max_workers=5)
        
        # Initialize all agents
        self.agents = {
            "crop": get_crop_agent(),
            "disease_risk": get_disease_risk_agent(),
            "pest": get_pest_agent(),
            "treatment": get_treatment_agent(),
            "soil": get_soil_agent(),
            "scheme": get_scheme_agent(),
            "conflict": get_conflict_agent(),
            "yield": get_yield_agent(),
            "validation": get_validation_agent(),
        }
        
        # Intent-to-agent mapping
        self.intent_agent_map = {
            "DIAGNOSIS": ["crop", "disease_risk", "pest"],
            "TREATMENT": ["disease_risk", "pest", "treatment"],
            "RISK_ASSESSMENT": ["crop", "disease_risk", "pest"],
            "CONTRASTIVE": ["crop", "yield"],
            "SUITABILITY": ["soil", "crop"],
            "YIELD_QUERY": ["crop", "yield"],
            "SCHEME_LOOKUP": ["crop", "scheme"],
            "CROP_CONFLICT": ["crop", "conflict"],
            "COUNTERFACTUAL": ["crop", "soil"],
            "WHAT_IF": ["crop", "soil"],
        }
    
    def coordinate(
        self,
        intent: str,
        entities: Dict[str, List[Dict[str, Any]]],
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Coordinate agents based on intent.
        
        Args:
            intent: User's classified intent
            entities: Linked entities from entity linker
            context: Additional context
        
        Returns:
            Aggregated results from all agents
        """
        self.logger.info(f"Orchestrating agents for intent: {intent}")
        
        # Get required agents for this intent
        required_agents = self.intent_agent_map.get(intent, [])
        
        if not required_agents:
            return {
                "error": f"No agents mapped for intent: {intent}",
                "intent": intent
            }
        
        # Execute agents in parallel where possible
        agent_results = self._execute_agents_parallel(
            required_agents,
            entities,
            intent,
            context
        )
        
        # Validate and filter results using ValidationAgent
        validation_agent = self.agents.get("validation")
        if validation_agent:
            agent_results = validation_agent.validate_and_filter(agent_results, context)
        
        # Handle inter-agent communication
        agent_results = self._handle_inter_agent_messages(agent_results)
        
        # Aggregate results
        aggregated = self._aggregate_results(intent, agent_results, entities)
        
        return aggregated
    
    def _execute_agents_parallel(
        self,
        agent_names: List[str],
        entities: Dict[str, List[Dict[str, Any]]],
        intent: str,
        context: Optional[Dict[str, Any]]
    ) -> Dict[str, AgentResult]:
        """Execute multiple agents in parallel."""
        results = {}
        
        # For now, execute sequentially (can be parallelized with asyncio)
        for agent_name in agent_names:
            agent = self.agents.get(agent_name)
            if agent:
                try:
                    result = agent.execute(entities, intent, context)
                    results[agent_name] = result
                    self.logger.info(f"Agent {agent_name} completed: {result.summary}")
                except Exception as e:
                    self.logger.error(f"Agent {agent_name} failed: {str(e)}")
                    results[agent_name] = AgentResult(
                        agent_type=agent.agent_type,
                        success=False,
                        data={},
                        summary=f"Error: {str(e)}",
                        confidence=0.0
                    )
        
        return results
    
    def _handle_inter_agent_messages(
        self,
        agent_results: Dict[str, AgentResult]
    ) -> Dict[str, AgentResult]:
        """Process messages between agents."""
        # Check for messages in agent queues
        for agent_name, agent in self.agents.items():
            messages = agent.receive_messages()
            if messages:
                self.logger.debug(f"Agent {agent_name} has {len(messages)} messages")
                # Messages can trigger additional agent execution
                # For now, just log them
        
        return agent_results
    
    def _aggregate_results(
        self,
        intent: str,
        agent_results: Dict[str, AgentResult],
        entities: Dict[str, List[Dict[str, Any]]]
    ) -> Dict[str, Any]:
        """Aggregate results from multiple agents into unified response."""
        
        aggregated = {
            "intent": intent,
            "agents_executed": list(agent_results.keys()),
            "agent_results": {},
            "summary": "",
            "confidence": 0.0
        }
        
        # Collect data from each agent
        all_data = {}
        summaries = []
        confidences = []
        
        for agent_name, result in agent_results.items():
            if result.success:
                all_data[agent_name] = result.data
                summaries.append(f"{agent_name}: {result.summary}")
                confidences.append(result.confidence)
                aggregated["agent_results"][agent_name] = {
                    "data": result.data,
                    "summary": result.summary,
                    "confidence": result.confidence
                }
        
        # Calculate overall confidence
        if confidences:
            aggregated["confidence"] = sum(confidences) / len(confidences)
        
        # Create unified summary
        aggregated["summary"] = " | ".join(summaries)
        
        # Intent-specific aggregation
        if intent == "DIAGNOSIS":
            aggregated["unified_data"] = self._aggregate_diagnosis(all_data, entities)
        elif intent == "TREATMENT":
            aggregated["unified_data"] = self._aggregate_treatment(all_data, entities)
        elif intent == "CONTRASTIVE":
            aggregated["unified_data"] = self._aggregate_contrastive(all_data, entities)
        elif intent == "SUITABILITY":
            aggregated["unified_data"] = self._aggregate_suitability(all_data, entities)
        elif intent == "YIELD_QUERY":
            aggregated["unified_data"] = self._aggregate_yield(all_data, entities)
        elif intent == "SCHEME_LOOKUP":
            aggregated["unified_data"] = self._aggregate_scheme(all_data, entities)
        elif intent == "CROP_CONFLICT":
            aggregated["unified_data"] = self._aggregate_conflict(all_data, entities)
        else:
            aggregated["unified_data"] = all_data
        
        return aggregated
    
    def _aggregate_diagnosis(self, all_data: Dict[str, Any], entities: Dict) -> Dict[str, Any]:
        """Aggregate diagnosis results from multiple agents."""
        crop_name = entities.get("crops", [{}])[0].get("node_name", "Unknown")
        
        diseases = all_data.get("disease_risk", {}).get("diseases", [])
        pests = all_data.get("pest", {}).get("pests", [])
        
        return {
            "crop": crop_name,
            "threats": {
                "diseases": diseases,
                "pests": pests,
                "total_count": len(diseases) + len(pests)
            }
        }
    
    def _aggregate_treatment(self, all_data: Dict[str, Any], entities: Dict) -> Dict[str, Any]:
        """Aggregate treatment results."""
        treatment_data = all_data.get("treatment", {})
        
        return {
            "disease_treatments": treatment_data.get("disease_treatments", {}),
            "pest_treatments": treatment_data.get("pest_treatments", {}),
            "total_treatments": len(treatment_data.get("disease_treatments", {}).get("treatments", [])) + \
                              len(treatment_data.get("pest_treatments", {}).get("treatments", []))
        }
    
    def _aggregate_contrastive(self, all_data: Dict[str, Any], entities: Dict) -> Dict[str, Any]:
        """Aggregate contrastive comparison results."""
        crop_data = all_data.get("crop", {})
        
        return {
            "comparison": crop_data.get("crops", []),
            "comparison_type": crop_data.get("comparison_type", "properties")
        }
    
    def _aggregate_suitability(self, all_data: Dict[str, Any], entities: Dict) -> Dict[str, Any]:
        """Aggregate suitability results."""
        soil_data = all_data.get("soil", {})
        crop_data = all_data.get("crop", {})
        
        return {
            "suitable_crops": soil_data.get("crops", []) or crop_data.get("crops", []),
            "soil_info": {
                "soil_ph": soil_data.get("soil_ph"),
                "soil_type": soil_data.get("soil_type")
            }
        }
    
    def _aggregate_yield(self, all_data: Dict[str, Any], entities: Dict) -> Dict[str, Any]:
        """Aggregate yield query results."""
        crop_data = all_data.get("crop", {})
        
        return {
            "crops": crop_data.get("crops", []),
            "top_locations": crop_data.get("top_locations", [])
        }
    
    def _aggregate_scheme(self, all_data: Dict[str, Any], entities: Dict) -> Dict[str, Any]:
        """Aggregate scheme lookup results."""
        scheme_data = all_data.get("scheme", {})
        
        return {
            "schemes": scheme_data.get("schemes", []),
            "crop_ids": scheme_data.get("crop_ids", [])
        }
    
    def _aggregate_conflict(self, all_data: Dict[str, Any], entities: Dict) -> Dict[str, Any]:
        """Aggregate crop conflict results."""
        conflict_data = all_data.get("conflict", {})
        
        return {
            "conflicts": conflict_data.get("conflicts", []),
            "crop_ids": conflict_data.get("crop_ids", [])
        }


# Singleton instance
_orchestrator = None

def get_multi_agent_orchestrator() -> MultiAgentOrchestrator:
    """Get singleton MultiAgentOrchestrator instance."""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = MultiAgentOrchestrator()
    return _orchestrator
