"""
PestAgent: Handles pest identification and control.
- Pest identification for crops
- Pest damage assessment
- Pest-crop relationships
- Pest control methods
"""
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent, AgentType, AgentResult


class PestAgent(BaseAgent):
    """Agent specialized in pest management."""
    
    def __init__(self):
        super().__init__(AgentType.PEST)
    
    def execute(
        self,
        entities: Dict[str, List[Dict[str, Any]]],
        intent: str,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """Execute pest assessment based on intent."""
        
        crops = entities.get("crops", [])
        pests = entities.get("pests", [])
        
        try:
            if intent in ["DIAGNOSIS", "RISK_ASSESSMENT"] and crops:
                # Find pests attacking crops
                result_data = self._get_pests_for_crops([c["node_id"] for c in crops])
                pest_count = len(result_data.get("pests", []))
                summary = f"Identified {pest_count} pest threats for {crops[0]['node_name']}"
            
            elif pests:
                # Get pest details
                result_data = self._get_pest_details([p["node_id"] for p in pests])
                summary = f"Retrieved details for {len(pests)} pest(s)"
            
            else:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data={"pests": []},
                    summary="No crop entities provided. Please specify a crop name for pest identification.",
                    confidence=0.0
                )
            
            # Validate results
            if not result_data.get("pests") or len(result_data.get("pests", [])) == 0:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data=result_data,
                    summary="No pest data found in knowledge graph for the specified crop.",
                    confidence=0.0
                )
            
            # Send message to TreatmentAgent if pests found
            if result_data.get("pests"):
                self.send_message(
                    receiver="treatment",
                    intent="GET_PEST_CONTROL",
                    data={"pest_ids": [p["pest_id"] for p in result_data["pests"]]}
                )
            
            return AgentResult(
                agent_type=self.agent_type,
                success=True,
                data=result_data,
                summary=summary,
                confidence=0.9
            )
        
        except Exception as e:
            self.logger.error(f"PestAgent execution failed: {str(e)}")
            return AgentResult(
                agent_type=self.agent_type,
                success=False,
                data={},
                summary=f"Error: {str(e)}",
                confidence=0.0
            )
    
    def _get_pests_for_crops(self, crop_ids: List[int]) -> Dict[str, Any]:
        """Get pests attacking given crops."""
        query = """
        MATCH (c:Crop)-[r:ATTACKED_BY]->(p:Pest)
        WHERE c.crop_id IN $crop_ids
        RETURN p.pest_id AS pest_id, p.name AS name,
               p.damage_type AS damage_type,
               p.peak_season AS peak_season,
               p.control_method AS control_method,
               r.damage_type AS edge_damage_type,
               r.infestation_probability AS probability
        ORDER BY r.infestation_probability DESC
        LIMIT 15
        """
        pests = self.query_kg(query, {"crop_ids": crop_ids})
        
        return {
            "pests": pests,
            "crop_ids": crop_ids,
            "total_count": len(pests)
        }
    
    def _get_pest_details(self, pest_ids: List[int]) -> Dict[str, Any]:
        """Get detailed pest information."""
        query = """
        MATCH (p:Pest)
        WHERE p.pest_id IN $pest_ids
        RETURN properties(p) AS props
        """
        pests = self.query_kg(query, {"pest_ids": pest_ids})
        return {"pests": [p["props"] for p in pests]}


# Singleton instance
_pest_agent = None

def get_pest_agent() -> PestAgent:
    """Get singleton PestAgent instance."""
    global _pest_agent
    if _pest_agent is None:
        _pest_agent = PestAgent()
    return _pest_agent
