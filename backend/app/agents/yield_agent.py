"""
YieldAgent: Handles yield and production analysis.
- Yield predictions and comparisons
- Production data by location
- Cost-benefit analysis
- Economic viability assessment
"""
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent, AgentType, AgentResult


class YieldAgent(BaseAgent):
    """Agent specialized in yield and production analysis."""
    
    def __init__(self):
        super().__init__(AgentType.YIELD)
    
    def execute(
        self,
        entities: Dict[str, List[Dict[str, Any]]],
        intent: str,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """Execute yield analysis based on intent."""
        
        crops = entities.get("crops", [])
        locations = entities.get("locations", [])
        
        try:
            if intent == "YIELD_QUERY" and crops:
                # Get yield data for crops
                result_data = self._get_yield_data([c["node_id"] for c in crops])
                summary = f"Retrieved yield data for {len(crops)} crop(s)"
            
            elif intent == "YIELD_QUERY" and locations:
                # Get top yielding crops for location
                result_data = self._get_top_crops_by_location(
                    [l["node_id"] for l in locations]
                )
                summary = f"Found top yielding crops for location"
            
            elif crops:
                # Default: get basic yield info
                result_data = self._get_yield_data([c["node_id"] for c in crops])
                summary = f"Retrieved yield information for {len(crops)} crop(s)"
            
            else:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data={"crops": []},
                    summary="No crop or location entities provided. Please specify a crop or location.",
                    confidence=0.0
                )
            
            # Validate results
            if not result_data.get("crops") or len(result_data.get("crops", [])) == 0:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data=result_data,
                    summary="No yield data found in knowledge graph.",
                    confidence=0.0
                )
            
            return AgentResult(
                agent_type=self.agent_type,
                success=True,
                data=result_data,
                summary=summary,
                confidence=0.93
            )
        
        except Exception as e:
            self.logger.error(f"YieldAgent execution failed: {str(e)}")
            return AgentResult(
                agent_type=self.agent_type,
                success=False,
                data={},
                summary=f"Error: {str(e)}",
                confidence=0.0
            )
    
    def _get_yield_data(self, crop_ids: List[int]) -> Dict[str, Any]:
        """Get detailed yield and economic data for crops."""
        query = """
        MATCH (c:Crop)
        WHERE c.crop_id IN $crop_ids
        RETURN c.crop_id AS crop_id, c.name AS name,
               c.yield_kg_per_hectare AS average_yield,
               c.msp_rs_per_quintal AS msp,
               c.duration_days AS duration,
               c.water_requirement AS water_req,
               c.input_cost_level AS input_cost_level
        ORDER BY c.yield_kg_per_hectare DESC
        """
        crops = self.query_kg(query, {"crop_ids": crop_ids})
        return {
            "crops": crops,
            "total_count": len(crops)
        }
    
    def _get_top_crops_by_location(self, location_ids: List[int]) -> Dict[str, Any]:
        """Get top yielding crops for given locations."""
        query = """
        MATCH (c:Crop)-[r:IN_GROWN]->(l:Location)
        WHERE l.location_id IN $location_ids
        RETURN c.crop_id AS crop_id, c.name AS name,
               c.yield_kg_per_hectare AS average_yield,
               c.msp_rs_per_quintal AS msp,
               coalesce(l.name, l.location_name) AS location_name,
               l.climate_zone AS climate_zone,
               l.rainfall_pattern AS rainfall_pattern,
               r.suitability_score AS suitability_score,
               r.suitability_level AS suitability_level
        ORDER BY c.yield_kg_per_hectare DESC
        LIMIT 20
        """
        crops = self.query_kg(query, {"location_ids": location_ids})
        return {
            "crops": crops,
            "location_ids": location_ids
        }


# Singleton instance
_yield_agent = None

def get_yield_agent() -> YieldAgent:
    """Get singleton YieldAgent instance."""
    global _yield_agent
    if _yield_agent is None:
        _yield_agent = YieldAgent()
    return _yield_agent
