"""
DiseaseRiskAgent: Handles disease identification and risk assessment.
- Disease identification for crops
- Risk severity analysis
- Disease-crop relationships
- Disease properties and symptoms
"""
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent, AgentType, AgentResult


class DiseaseRiskAgent(BaseAgent):
    """Agent specialized in disease risk assessment."""
    
    def __init__(self):
        super().__init__(AgentType.DISEASE_RISK)
    
    def execute(
        self,
        entities: Dict[str, List[Dict[str, Any]]],
        intent: str,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """Execute disease risk assessment based on intent."""
        
        crops = entities.get("crops", [])
        diseases = entities.get("diseases", [])
        query_text = context.get("query", "") if context else ""
        
        try:
            if intent in ["DIAGNOSIS", "RISK_ASSESSMENT"]:
                # Extract symptoms from query
                symptoms = self._extract_symptoms_from_query(query_text)
                
                if symptoms:
                    # Use symptom-based diagnosis
                    result_data = self._diagnose_by_symptoms(symptoms, crops)
                    disease_count = len(result_data.get("diseases", []))
                    summary = f"Found {disease_count} diseases matching symptoms: {', '.join(symptoms)}"
                elif crops:
                    # Fallback to crop-based diagnosis
                    result_data = self._get_diseases_for_crops([c["node_id"] for c in crops])
                    disease_count = len(result_data.get("diseases", []))
                    summary = f"Identified {disease_count} disease threats for {crops[0]['node_name']}"
                else:
                    return AgentResult(
                        agent_type=self.agent_type,
                        success=False,
                        data={"diseases": []},
                        summary="No symptoms or crop provided. Please describe symptoms or specify a crop.",
                        confidence=0.0
                    )
            
            elif diseases:
                # Get disease details
                result_data = self._get_disease_details([d["node_id"] for d in diseases])
                summary = f"Retrieved details for {len(diseases)} disease(s)"
            
            else:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data={"diseases": []},
                    summary="No crop entities provided. Please specify a crop name for disease diagnosis.",
                    confidence=0.0
                )
            
            # Validate results
            if not result_data.get("diseases") or len(result_data.get("diseases", [])) == 0:
                return AgentResult(
                    agent_type=self.agent_type,
                    success=False,
                    data=result_data,
                    summary="No disease data found in knowledge graph for the specified crop.",
                    confidence=0.0
                )
            
            # Send message to TreatmentAgent if diseases found
            if result_data.get("diseases"):
                self.send_message(
                    receiver="treatment",
                    intent="GET_TREATMENTS",
                    data={"disease_ids": [d["disease_id"] for d in result_data["diseases"]]}
                )
            
            return AgentResult(
                agent_type=self.agent_type,
                success=True,
                data=result_data,
                summary=summary,
                confidence=0.9
            )
        
        except Exception as e:
            self.logger.error(f"DiseaseRiskAgent execution failed: {str(e)}")
            return AgentResult(
                agent_type=self.agent_type,
                success=False,
                data={},
                summary=f"Error: {str(e)}",
                confidence=0.0
            )
    
    def _get_diseases_for_crops(self, crop_ids: List[int]) -> Dict[str, Any]:
        """Get diseases attacking given crops."""
        query = """
        MATCH (c:Crop)-[r:ATTACKED_BY]->(d:Disease)
        WHERE c.crop_id IN $crop_ids
        RETURN d.disease_id AS disease_id, d.name AS name,
               d.type AS type, d.severity AS severity,
               r.severity_on_crop AS severity_on_crop,
               r.incidence_score AS incidence
        ORDER BY r.incidence_score DESC
        LIMIT 15
        """
        diseases = self.query_kg(query, {"crop_ids": crop_ids})
        
        return {
            "diseases": diseases,
            "crop_ids": crop_ids,
            "total_count": len(diseases)
        }
    
    def _get_disease_details(self, disease_ids: List[int]) -> Dict[str, Any]:
        """Get detailed disease information."""
        query = """
        MATCH (d:Disease)
        WHERE d.disease_id IN $disease_ids
        RETURN properties(d) AS props
        """
        diseases = self.query_kg(query, {"disease_ids": disease_ids})
        return {"diseases": [d["props"] for d in diseases]}
    
    def _extract_symptoms_from_query(self, query: str) -> List[str]:
        """Extract symptom keywords from query text."""
        query_lower = query.lower()
        symptom_keywords = [
            "brown spots", "yellowing", "wilting", "leaf curl", "stunted growth",
            "root rot", "powdery mildew", "rust", "blight", "mosaic",
            "necrosis", "chlorosis", "lesions", "canker", "galls",
            "dieback", "damping off", "fruit rot", "stem rot", "leaf spots",
            "discoloration", "defoliation", "premature drop", "abnormal growth",
            "webbing", "holes", "chewed leaves", "sticky residue", "sooty mold", "honeydew"
        ]
        
        found = [s for s in symptom_keywords if s in query_lower]
        return found
    
    def _diagnose_by_symptoms(self, symptoms: List[str], crops: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Diagnose diseases based on symptoms using Symptom nodes."""
        # Query Symptom nodes and their disease relationships
        query = """
        MATCH (s:Symptom)-[r:INDICATES_DISEASE]->(d:Disease)
        WHERE toLower(s.name) IN $symptoms
        RETURN DISTINCT d.disease_id AS disease_id, d.name AS name,
               d.type AS type, d.severity AS severity,
               r.confidence AS confidence,
               d.favorable_temp_min_c AS temp_min,
               d.favorable_temp_max_c AS temp_max,
               d.favorable_humidity_min AS humidity_min,
               d.favorable_humidity_max AS humidity_max,
               collect(s.name) AS matching_symptoms
        ORDER BY r.confidence DESC, d.severity DESC
        LIMIT 15
        """
        
        diseases = self.query_kg(query, {"symptoms": symptoms})
        
        # If crops provided, filter diseases that attack those crops
        if crops and diseases:
            crop_ids = [c["node_id"] for c in crops]
            filter_query = """
            MATCH (c:Crop)-[r:ATTACKED_BY]->(d:Disease)
            WHERE c.crop_id IN $crop_ids AND d.disease_id IN $disease_ids
            RETURN d.disease_id AS disease_id, r.severity_on_crop AS severity_on_crop,
                   r.incidence_score AS incidence
            """
            crop_diseases = self.query_kg(filter_query, {
                "crop_ids": crop_ids,
                "disease_ids": [d["disease_id"] for d in diseases]
            })
            
            # Merge crop-specific data
            crop_disease_map = {cd["disease_id"]: cd for cd in crop_diseases}
            for d in diseases:
                if d["disease_id"] in crop_disease_map:
                    d.update(crop_disease_map[d["disease_id"]])
        
        return {
            "diseases": diseases,
            "symptoms_matched": symptoms,
            "total_count": len(diseases)
        }


# Singleton instance
_disease_risk_agent = None

def get_disease_risk_agent() -> DiseaseRiskAgent:
    """Get singleton DiseaseRiskAgent instance."""
    global _disease_risk_agent
    if _disease_risk_agent is None:
        _disease_risk_agent = DiseaseRiskAgent()
    return _disease_risk_agent
