"""
WeatherAgent: Handles weather-based crop recommendations.
- Climate suitability analysis from KG
- Temperature and rainfall range matching
- Season-based recommendations
- Weather pattern analysis
"""
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent, AgentType, AgentResult


class WeatherAgent(BaseAgent):
    """Agent specialized in weather-based crop analysis."""
    
    def __init__(self):
        super().__init__(AgentType.WEATHER)
    
    def execute(
        self,
        entities: Dict[str, List[Dict[str, Any]]],
        intent: str,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """Execute weather-based crop analysis."""
        
        crops = entities.get("crops", [])
        locations = entities.get("locations", [])
        seasons = entities.get("seasons", [])
        
        try:
            if intent == "SUITABILITY" and locations:
                # Get weather-suitable crops for location
                result_data = self._get_weather_suitable_crops(
                    [l["node_id"] for l in locations]
                )
                summary = f"Found {len(result_data.get('crops', []))} climate-suitable crops"
            
            elif crops:
                # Get weather requirements for crops
                result_data = self._get_crop_weather_requirements(
                    [c["node_id"] for c in crops]
                )
                summary = f"Retrieved weather requirements for {len(crops)} crop(s)"
            
            else:
                result_data = {"crops": []}
                summary = "No weather data available"
            
            return AgentResult(
                agent_type=self.agent_type,
                success=True,
                data=result_data,
                summary=summary,
                confidence=0.85
            )
        
        except Exception as e:
            self.logger.error(f"WeatherAgent execution failed: {str(e)}")
            return AgentResult(
                agent_type=self.agent_type,
                success=False,
                data={},
                summary=f"Error: {str(e)}",
                confidence=0.0
            )
    
    def _get_weather_suitable_crops(self, location_ids: List[int]) -> Dict[str, Any]:
        """Get crops suitable for location's climate."""
        query = """
        MATCH (c:Crop)-[r:IN_GROWN]->(l:Location)
        WHERE l.location_id IN $location_ids
        RETURN c.crop_id AS crop_id, c.name AS name,
               c.temp_min_c AS temp_min, c.temp_max_c AS temp_max,
               c.water_requirement AS water_req,
               r.suitability_score AS suitability_score,
               r.suitability_level AS suitability_level,
               coalesce(l.name, l.location_name) AS location_name,
               l.climate_zone AS climate_zone,
               l.rainfall_pattern AS rainfall_pattern
        ORDER BY r.suitability_score DESC, c.name
        LIMIT 20
        """
        crops = self.query_kg(query, {"location_ids": location_ids})
        return {"crops": crops, "location_ids": location_ids}
    
    def _get_crop_weather_requirements(self, crop_ids: List[int]) -> Dict[str, Any]:
        """Get weather requirements for crops."""
        query = """
        MATCH (c:Crop)
        WHERE c.crop_id IN $crop_ids
        RETURN c.crop_id AS crop_id, c.name AS name,
               c.temp_min_c AS temp_min, c.temp_max_c AS temp_max,
               c.water_requirement AS water_req
        """
        crops = self.query_kg(query, {"crop_ids": crop_ids})
        return {"crops": crops}


# Singleton instance
_weather_agent = None

def get_weather_agent() -> WeatherAgent:
    """Get singleton WeatherAgent instance."""
    global _weather_agent
    if _weather_agent is None:
        _weather_agent = WeatherAgent()
    return _weather_agent
