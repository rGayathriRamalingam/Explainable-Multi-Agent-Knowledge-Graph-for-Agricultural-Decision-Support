"""
ConflictAgent: Handles crop rotation conflicts.
- Conflict identification between crops
- Rotation recommendations
- Conflict severity analysis
"""
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent, AgentType, AgentResult


class ConflictAgent(BaseAgent):
    """Agent specialized in crop conflict analysis."""
    
    def __init__(self):
        super().__init__(AgentType.CONFLICT)
    
    def execute(
        self,
        entities: Dict[str, List[Dict[str, Any]]],
        intent: str,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """Execute conflict analysis based on intent."""
        
        crops = entities.get("crops", [])
        
        try:
            if intent == "CROP_CONFLICT" and len(crops) >= 2:
                # Check conflicts between crops
                result_data = self._check_crop_conflicts([c["node_id"] for c in crops])
                conflict_count = len(result_data.get("conflicts", []))
                summary = f"Found {conflict_count} conflicts between crops"
            
            else:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data={"conflicts": []},
                    summary="Need at least 2 crops to check for conflicts.",
                    confidence=0.0
                )
            
            return AgentResult(
                agent_type=self.agent_type,
                success=True if conflict_count > 0 else False,
                data=result_data,
                summary=summary if conflict_count > 0 else "No conflicts found between the specified crops.",
                confidence=0.87 if conflict_count > 0 else 0.5
            )
        
        except Exception as e:
            self.logger.error(f"ConflictAgent execution failed: {str(e)}")
            return AgentResult(
                agent_type=self.agent_type,
                success=False,
                data={},
                summary=f"Error: {str(e)}",
                confidence=0.0
            )
    
    def _check_crop_conflicts(self, crop_ids: List[int]) -> Dict[str, Any]:
        """Check conflicts between given crops."""
        conflicts = []
        
        for i, crop1_id in enumerate(crop_ids):
            for crop2_id in crop_ids[i+1:]:
                query = """
                MATCH (c1:Crop {crop_id: $crop1_id})-[r:CONFLICTS_WITH]->(c2:Crop {crop_id: $crop2_id})
                RETURN c1.name AS crop1, c2.name AS crop2,
                       r.conflict_type AS conflict_type,
                       r.reason AS reason,
                       r.severity AS severity
                """
                result = self.query_kg(query, {"crop1_id": crop1_id, "crop2_id": crop2_id})
                conflicts.extend(result)
        
        return {"conflicts": conflicts, "crop_ids": crop_ids}


# Singleton instance
_conflict_agent = None

def get_conflict_agent() -> ConflictAgent:
    """Get singleton ConflictAgent instance."""
    global _conflict_agent
    if _conflict_agent is None:
        _conflict_agent = ConflictAgent()
    return _conflict_agent
