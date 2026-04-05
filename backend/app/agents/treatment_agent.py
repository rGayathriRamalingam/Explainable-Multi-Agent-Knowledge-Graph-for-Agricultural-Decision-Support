"""
TreatmentAgent: Handles treatment recommendations.
- Treatment identification for diseases/pests
- Treatment efficacy analysis
- Treatment-disease/pest relationships
- Cost and application methods
"""
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent, AgentType, AgentResult


class TreatmentAgent(BaseAgent):
    """Agent specialized in treatment recommendations."""
    
    def __init__(self):
        super().__init__(AgentType.TREATMENT)
    
    def execute(
        self,
        entities: Dict[str, List[Dict[str, Any]]],
        intent: str,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """Execute treatment recommendation based on intent."""
        
        diseases = entities.get("diseases", [])
        pests = entities.get("pests", [])
        treatments = entities.get("treatments", [])
        
        try:
            if intent == "TREATMENT":
                result_data = {}
                
                # Get treatments for diseases
                if diseases:
                    disease_treatments = self._get_treatments_for_diseases(
                        [d["node_id"] for d in diseases]
                    )
                    result_data["disease_treatments"] = disease_treatments
                
                # Get treatments for pests
                if pests:
                    pest_treatments = self._get_treatments_for_pests(
                        [p["node_id"] for p in pests]
                    )
                    result_data["pest_treatments"] = pest_treatments
                
                total_treatments = len(result_data.get("disease_treatments", {}).get("treatments", [])) + \
                                 len(result_data.get("pest_treatments", {}).get("treatments", []))
                summary = f"Found {total_treatments} treatment options"
            
            elif treatments:
                # Get treatment details
                result_data = self._get_treatment_details([t["node_id"] for t in treatments])
                summary = f"Retrieved details for {len(treatments)} treatment(s)"
            
            else:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data={"treatments": []},
                    summary="No disease or pest entities provided. Please specify what you want to treat.",
                    confidence=0.0
                )
            
            # Validate results
            total_treatments = len(result_data.get("disease_treatments", {}).get("treatments", [])) + \
                             len(result_data.get("pest_treatments", {}).get("treatments", []))
            
            if total_treatments == 0:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data=result_data,
                    summary="No treatment data found in knowledge graph.",
                    confidence=0.0
                )
            
            return AgentResult(
                agent_type=self.agent_type,
                success=True,
                data=result_data,
                summary=summary,
                confidence=0.92
            )
        
        except Exception as e:
            self.logger.error(f"TreatmentAgent execution failed: {str(e)}")
            return AgentResult(
                agent_type=self.agent_type,
                success=False,
                data={},
                summary=f"Error: {str(e)}",
                confidence=0.0
            )
    
    def _get_treatments_for_diseases(self, disease_ids: List[int]) -> Dict[str, Any]:
        """Get treatments for given diseases."""
        query = """
        MATCH (d:Disease)-[r:TREATED_BY]->(t:Treatment)
        WHERE d.disease_id IN $disease_ids
        RETURN t.treatment_id AS treatment_id, t.name AS name,
               t.type AS type, t.cost_level AS cost_level,
               r.treatment_type AS treatment_type,
               r.efficacy_score AS efficacy,
               r.recommendation_level AS recommendation
        ORDER BY r.efficacy_score DESC
        LIMIT 10
        """
        treatments = self.query_kg(query, {"disease_ids": disease_ids})
        
        return {
            "treatments": treatments,
            "disease_ids": disease_ids,
            "total_count": len(treatments)
        }
    
    def _get_treatments_for_pests(self, pest_ids: List[int]) -> Dict[str, Any]:
        """Get treatments for given pests."""
        query = """
        MATCH (p:Pest)-[r:CONTROLLED_BY]->(t:Treatment)
        WHERE p.pest_id IN $pest_ids
        RETURN t.treatment_id AS treatment_id, t.name AS name,
               t.type AS type, t.cost_level AS cost_level,
               r.damage_type_targeted AS damage_type_targeted,
               r.application_priority AS application_priority,
               r.efficacy_score AS efficacy
        ORDER BY r.efficacy_score DESC
        LIMIT 10
        """
        treatments = self.query_kg(query, {"pest_ids": pest_ids})
        
        return {
            "treatments": treatments,
            "pest_ids": pest_ids,
            "total_count": len(treatments)
        }
    
    def _get_treatment_details(self, treatment_ids: List[int]) -> Dict[str, Any]:
        """Get detailed treatment information."""
        query = """
        MATCH (t:Treatment)
        WHERE t.treatment_id IN $treatment_ids
        RETURN properties(t) AS props
        """
        treatments = self.query_kg(query, {"treatment_ids": treatment_ids})
        return {"treatments": [t["props"] for t in treatments]}


# Singleton instance
_treatment_agent = None

def get_treatment_agent() -> TreatmentAgent:
    """Get singleton TreatmentAgent instance."""
    global _treatment_agent
    if _treatment_agent is None:
        _treatment_agent = TreatmentAgent()
    return _treatment_agent
