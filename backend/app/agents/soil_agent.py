"""
SoilAgent: Handles soil-related queries and analysis.
- Soil properties and characteristics
- Crop suitability for soils
- Soil recommendations
"""
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent, AgentType, AgentResult


class SoilAgent(BaseAgent):
    """Agent specialized in soil information and analysis."""
    
    def __init__(self):
        super().__init__(AgentType.SOIL)
    
    def execute(
        self,
        entities: Dict[str, List[Dict[str, Any]]],
        intent: str,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """Execute soil analysis based on intent."""
        
        soils = entities.get("soils", [])
        crops = entities.get("crops", [])
        
        try:
            if intent == "SUITABILITY" and soils:
                # Find suitable crops for soil type
                result_data = self._find_crops_by_soil([s["node_id"] for s in soils])
                summary = f"Found {len(result_data.get('crops', []))} crops suitable for {soils[0]['node_name']}"
            
            elif soils:
                # Get detailed soil information
                result_data = self._get_soil_details([s["node_id"] for s in soils])
                summary = f"Retrieved details for {len(soils)} soil(s)"
            
            else:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data={},
                    summary="No soil entities provided. Please specify a soil type.",
                    confidence=0.0
                )
            
            # Validate results
            if not result_data or (isinstance(result_data.get('crops'), list) and len(result_data.get('crops', [])) == 0):
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data=result_data,
                    summary="No crop data found for the specified soil type.",
                    confidence=0.0
                )
            
            return AgentResult(
                agent_type=self.agent_type,
                success=True,
                data=result_data,
                summary=summary,
                confidence=0.90
            )
        
        except Exception as e:
            self.logger.error(f"SoilAgent execution failed: {str(e)}")
            return AgentResult(
                agent_type=self.agent_type,
                success=False,
                data={},
                summary=f"Error: {str(e)}",
                confidence=0.0
            )
    
    def _find_crops_by_soil(self, soil_ids: List[int]) -> Dict[str, Any]:
        """Find crops suitable for given soil types."""
        # This KG does not guarantee a direct (Soil)-[:SUITABLE_FOR]->(Crop) edge.
        # Instead, use the Crop->Location IN_GROWN edge's soil_id property when available,
        # and fall back to pH-range compatibility.

        soil_id = soil_ids[0]
        soil_props = self.get_node_properties("Soil", soil_id)

        soil_name = soil_props.get("soil_name") or soil_props.get("name") or soil_props.get("type")
        soil_ph_min = soil_props.get("ph_min")
        soil_ph_max = soil_props.get("ph_max")

        # 1) Primary: crops observed in KG with IN_GROWN edges tagged with this soil_id
        query_in_grown = """
        MATCH (c:Crop)-[r:IN_GROWN]->(l:Location)
        WHERE r.soil_id = $soil_id
        RETURN DISTINCT c.crop_id AS crop_id, c.name AS name,
               c.yield_kg_per_hectare AS yield,
               c.ph_min AS ph_min, c.ph_max AS ph_max,
               c.water_requirement AS water_requirement,
               c.input_cost_level AS input_cost_level,
               r.suitability_score AS suitability_score,
               r.suitability_level AS suitability_level,
               coalesce(l.name, l.location_name) AS location_name,
               l.climate_zone AS climate_zone
        ORDER BY r.suitability_score DESC, c.yield_kg_per_hectare DESC
        LIMIT 20
        """
        crops = self.query_kg(query_in_grown, {"soil_id": soil_id})

        # 2) Fallback: pH midpoint match if no edge-tagged crops exist
        if not crops:
            soil_ph_mid = None
            if isinstance(soil_ph_min, (int, float)) and isinstance(soil_ph_max, (int, float)):
                soil_ph_mid = (soil_ph_min + soil_ph_max) / 2.0

            if soil_ph_mid is not None:
                query_ph = """
                MATCH (c:Crop)
                WHERE c.ph_min <= $ph AND c.ph_max >= $ph
                RETURN c.crop_id AS crop_id, c.name AS name,
                       c.yield_kg_per_hectare AS yield,
                       c.ph_min AS ph_min, c.ph_max AS ph_max,
                       c.water_requirement AS water_requirement,
                       c.input_cost_level AS input_cost_level
                ORDER BY c.yield_kg_per_hectare DESC
                LIMIT 20
                """
                crops = self.query_kg(query_ph, {"ph": soil_ph_mid})

        return {
            "crops": crops,
            "soil": {
                "soil_id": soil_id,
                "soil_name": soil_name,
                "ph_min": soil_ph_min,
                "ph_max": soil_ph_max,
            },
        }
    
    def _get_soil_details(self, soil_ids: List[int]) -> Dict[str, Any]:
        """Get detailed information about soils."""
        query = """
        MATCH (s:Soil)
        WHERE s.soil_id IN $soil_ids
        RETURN properties(s) AS props
        """
        soils = self.query_kg(query, {"soil_ids": soil_ids})
        return {"soils": [s["props"] for s in soils]}


# Singleton instance
_soil_agent = None

def get_soil_agent() -> SoilAgent:
    """Get singleton SoilAgent instance."""
    global _soil_agent
    if _soil_agent is None:
        _soil_agent = SoilAgent()
    return _soil_agent
