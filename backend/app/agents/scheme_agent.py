"""
SchemeAgent: Handles government schemes and benefits.
- Scheme identification for crops
- Eligibility analysis
- Benefits calculation
"""
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent, AgentType, AgentResult


class SchemeAgent(BaseAgent):
    """Agent specialized in government schemes."""
    
    def __init__(self):
        super().__init__(AgentType.SCHEME)
    
    def execute(
        self,
        entities: Dict[str, List[Dict[str, Any]]],
        intent: str,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """Execute scheme lookup based on intent."""
        
        crops = entities.get("crops", [])
        schemes = entities.get("schemes", [])
        
        try:
            if intent == "SCHEME_LOOKUP" and crops:
                # Find schemes for crops
                result_data = self._get_schemes_for_crops([c["node_id"] for c in crops])
                scheme_count = len(result_data.get("schemes", []))
                summary = f"Found {scheme_count} schemes for {crops[0]['node_name']}"
            
            elif schemes:
                # Get scheme details
                result_data = self._get_scheme_details([s["node_id"] for s in schemes])
                summary = f"Retrieved details for {len(schemes)} scheme(s)"
            
            else:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data={"schemes": []},
                    summary="No crop entities provided. Please specify a crop to find applicable schemes.",
                    confidence=0.0
                )
            
            # Validate results
            if not result_data.get("schemes") or len(result_data.get("schemes", [])) == 0:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data=result_data,
                    summary="No government schemes found for the specified crop.",
                    confidence=0.0
                )
            
            return AgentResult(
                agent_type=self.agent_type,
                success=True,
                data=result_data,
                summary=summary,
                confidence=0.9
            )
        
        except Exception as e:
            self.logger.error(f"SchemeAgent execution failed: {str(e)}")
            return AgentResult(
                agent_type=self.agent_type,
                success=False,
                data={},
                summary=f"Error: {str(e)}",
                confidence=0.0
            )
    
    def _get_schemes_for_crops(self, crop_ids: List[int]) -> Dict[str, Any]:
        """Get schemes benefiting given crops."""
        query = """
        MATCH (s:Scheme)-[r:BENEFITS]->(c:Crop)
        WHERE c.crop_id IN $crop_ids
        RETURN s.scheme_id AS scheme_id,
               coalesce(s.name, s.scheme_name) AS name,
               coalesce(s.type, s.scheme_type) AS type,
               s.focus_area AS focus_area,
               s.description AS description,
               r.benefit_type AS benefit_type,
               r.priority_level AS priority_level
        ORDER BY
          CASE r.priority_level
            WHEN 'Primary' THEN 0
            WHEN 'Secondary' THEN 1
            ELSE 2
          END ASC,
          name ASC
        LIMIT 20
        """
        schemes = self.query_kg(query, {"crop_ids": crop_ids})
        
        return {"schemes": schemes, "crop_ids": crop_ids}
    
    def _get_scheme_details(self, scheme_ids: List[int]) -> Dict[str, Any]:
        """Get detailed scheme information."""
        query = """
        MATCH (s:Scheme)
        WHERE s.scheme_id IN $scheme_ids
        RETURN properties(s) AS props
        """
        schemes = self.query_kg(query, {"scheme_ids": scheme_ids})
        return {"schemes": [s["props"] for s in schemes]}


# Singleton instance
_scheme_agent = None

def get_scheme_agent() -> SchemeAgent:
    """Get singleton SchemeAgent instance."""
    global _scheme_agent
    if _scheme_agent is None:
        _scheme_agent = SchemeAgent()
    return _scheme_agent
