"""
CropAgent: Handles crop-related queries and analysis.
- Crop properties and characteristics
- Crop suitability for locations/soils
- Crop comparison
- Crop recommendations
"""
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent, AgentType, AgentResult


class CropAgent(BaseAgent):
    """Agent specialized in crop information and analysis."""
    
    def __init__(self):
        super().__init__(AgentType.CROP)
    
    def execute(
        self,
        entities: Dict[str, List[Dict[str, Any]]],
        intent: str,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """Execute crop analysis based on intent."""
        
        crops = entities.get("crops", [])
        locations = entities.get("locations", [])
        soils = entities.get("soils", [])
        
        try:
            if intent == "CONTRASTIVE" and len(crops) >= 2:
                # Compare multiple crops
                result_data = self._compare_crops([c["node_id"] for c in crops])
                summary = f"Compared {len(crops)} crops: {', '.join([c['node_name'] for c in crops])}"
            
            elif intent == "SUITABILITY" and (locations or soils):
                # Find suitable crops for location/soil
                if locations:
                    result_data = self._find_crops_by_location([l["node_id"] for l in locations])
                    summary = f"Found {len(result_data.get('crops', []))} crops suitable for {locations[0]['node_name']}"
                elif soils:
                    result_data = self._find_crops_by_soil([s["node_id"] for s in soils])
                    summary = f"Found {len(result_data.get('crops', []))} crops suitable for soil type"
            
            elif crops:
                # Get detailed crop information
                result_data = self._get_crop_details([c["node_id"] for c in crops])
                summary = f"Retrieved details for {len(crops)} crop(s)"
            
            else:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data={},
                    summary="No crop entities provided. Please specify a crop name.",
                    confidence=0.0
                )
            
            # Validate results
            if not result_data or (isinstance(result_data.get('crops'), list) and len(result_data.get('crops', [])) == 0):
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data=result_data,
                    summary="No data found in knowledge graph for the specified criteria.",
                    confidence=0.0
                )
            
            return AgentResult(
                agent_type=self.agent_type,
                success=True,
                data=result_data,
                summary=summary,
                confidence=0.95
            )
        
        except Exception as e:
            self.logger.error(f"CropAgent execution failed: {str(e)}")
            return AgentResult(
                agent_type=self.agent_type,
                success=False,
                data={},
                summary=f"Error: {str(e)}",
                confidence=0.0
            )
    
    def _compare_crops(self, crop_ids: List[int]) -> Dict[str, Any]:
        """Compare multiple crops."""
        query = """
        MATCH (c:Crop)
        WHERE c.crop_id IN $crop_ids
        RETURN c.crop_id AS crop_id, c.name AS name,
               c.yield_kg_per_hectare AS yield,
               c.msp_rs_per_quintal AS msp,
               c.temp_min_c AS temp_min, c.temp_max_c AS temp_max,
               c.ph_min AS ph_min, c.ph_max AS ph_max,
               c.duration_days AS duration,
               c.water_requirement AS water,
               c.input_cost_level AS cost
        """
        crops = self.query_kg(query, {"crop_ids": crop_ids})
        
        # Get threat counts for each crop
        for crop in crops:
            threat_query = """
            MATCH (c:Crop {crop_id: $crop_id})-[:ATTACKED_BY]->(threat)
            RETURN count(threat) AS threat_count
            """
            threat_result = self.query_kg(threat_query, {"crop_id": crop["crop_id"]})
            crop["threat_count"] = threat_result[0]["threat_count"] if threat_result else 0
        
        return {"crops": crops, "comparison_type": "properties"}
    
    def _find_crops_by_location(self, location_ids: List[int]) -> Dict[str, Any]:
        """Find crops suitable for given locations."""
        query = """
        MATCH (c:Crop)-[r:IN_GROWN]->(l:Location)
        WHERE l.location_id IN $location_ids
        RETURN DISTINCT c.crop_id AS crop_id, c.name AS name,
               c.yield_kg_per_hectare AS yield,
               r.suitability_score AS suitability_score,
               r.suitability_level AS suitability_level,
               r.climate_zone AS climate_zone,
               r.soil_id AS soil_id,
               coalesce(l.name, l.location_name) AS location_name,
               l.location_type AS location_type,
               l.climate_zone AS location_climate_zone,
               l.rainfall_pattern AS rainfall_pattern
        ORDER BY r.suitability_score DESC, c.yield_kg_per_hectare DESC
        LIMIT 20
        """
        crops = self.query_kg(query, {"location_ids": location_ids})
        return {"crops": crops, "source": "location_based"}
    
    def _find_crops_by_soil(self, soil_ids: List[int]) -> Dict[str, Any]:
        """Find crops suitable for given soil types."""
        # Soil nodes in this KG use ph_min/ph_max (not a single ph value)
        soil_props = self.get_node_properties("Soil", soil_ids[0])
        soil_ph_min = soil_props.get("ph_min")
        soil_ph_max = soil_props.get("ph_max")
        soil_name = soil_props.get("soil_name") or soil_props.get("name") or soil_props.get("type")

        # Use midpoint pH if range exists
        soil_ph_mid = None
        if isinstance(soil_ph_min, (int, float)) and isinstance(soil_ph_max, (int, float)):
            soil_ph_mid = (soil_ph_min + soil_ph_max) / 2.0

        crops: List[Dict[str, Any]]
        if soil_ph_mid is not None:
            query = """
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
            crops = self.query_kg(query, {"ph": soil_ph_mid})
        else:
            crops = []

        return {
            "crops": crops,
            "source": "soil_based_ph_range",
            "soil": {"soil_id": soil_ids[0], "soil_name": soil_name, "ph_min": soil_ph_min, "ph_max": soil_ph_max},
        }
    
    def _get_crop_details(self, crop_ids: List[int]) -> Dict[str, Any]:
        """Get detailed information for crops."""
        query = """
        MATCH (c:Crop)
        WHERE c.crop_id IN $crop_ids
        RETURN properties(c) AS props
        """
        crops = self.query_kg(query, {"crop_ids": crop_ids})
        return {"crops": [c["props"] for c in crops]}


# Singleton instance
_crop_agent = None

def get_crop_agent() -> CropAgent:
    """Get singleton CropAgent instance."""
    global _crop_agent
    if _crop_agent is None:
        _crop_agent = CropAgent()
    return _crop_agent
