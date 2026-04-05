"""
Base interface for domain agents in Multi-Agent System.
Agents are specialized modules that query KG and communicate with each other.

Agent Types:
- CropAgent: Crop selection, properties, suitability
- DiseaseRiskAgent: Disease identification, risk assessment
- PestAgent: Pest identification, control methods
- TreatmentAgent: Treatment recommendations
- SoilAgent: Soil analysis, crop-soil matching
- LocationAgent: Location-based recommendations
- SchemeAgent: Government schemes and benefits
- YieldAgent: Yield predictions and production data
- SeasonAgent: Seasonal recommendations
- ConflictAgent: Crop rotation conflicts
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum

from app.kg.neo4j_client import get_neo4j_client
from app.utils.logger import get_logger


class AgentType(Enum):
    """Agent type enumeration."""
    CROP = "crop"
    DISEASE_RISK = "disease_risk"
    PEST = "pest"
    TREATMENT = "treatment"
    SOIL = "soil"
    LOCATION = "location"
    SCHEME = "scheme"
    YIELD = "yield"
    SEASON = "season"
    CONFLICT = "conflict"
    WEATHER = "weather"
    VALIDATION = "validation"


@dataclass
class AgentMessage:
    """Message passed between agents."""
    sender: str
    receiver: str
    intent: str
    data: Dict[str, Any]
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResult:
    """Result returned by an agent."""
    agent_type: AgentType
    success: bool
    data: Dict[str, Any]
    summary: str
    confidence: float = 1.0
    messages: List[str] = field(default_factory=list)


class BaseAgent(ABC):
    """Base class for all agents in the multi-agent system."""
    
    def __init__(self, agent_type: AgentType):
        self.agent_type = agent_type
        self.logger = get_logger(f"Agent.{agent_type.value}")
        self.kg_client = get_neo4j_client()
        self.message_queue: List[AgentMessage] = []
    
    @abstractmethod
    def execute(
        self,
        entities: Dict[str, List[Dict[str, Any]]],
        intent: str,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """
        Execute agent's task based on entities and intent.
        
        Args:
            entities: Linked entities from entity linker
            intent: User's intent (DIAGNOSIS, TREATMENT, etc.)
            context: Additional context from other agents
        
        Returns:
            AgentResult with data and summary
        """
        pass
    
    def send_message(self, receiver: str, intent: str, data: Dict[str, Any]):
        """Send message to another agent."""
        message = AgentMessage(
            sender=self.agent_type.value,
            receiver=receiver,
            intent=intent,
            data=data
        )
        self.message_queue.append(message)
        self.logger.debug(f"Message sent to {receiver}", data=data)
    
    def receive_messages(self) -> List[AgentMessage]:
        """Receive messages from other agents."""
        messages = self.message_queue.copy()
        self.message_queue.clear()
        return messages
    
    def query_kg(self, query: str, parameters: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Execute Cypher query on knowledge graph."""
        try:
            return self.kg_client.run_query(query, parameters)
        except Exception as e:
            self.logger.error(f"KG query failed: {str(e)}")
            return []
    
    def get_node_properties(self, node_type: str, node_id: int) -> Dict[str, Any]:
        """Get all properties for a node."""
        query = f"""
        MATCH (n:{node_type})
        WHERE n.{node_type.lower()}_id = $node_id
        RETURN properties(n) AS props
        """
        result = self.query_kg(query, {"node_id": node_id})
        return result[0]["props"] if result else {}
    
    def log_result(self, result: AgentResult):
        """Log agent execution result."""
        self.logger.info(
            f"Agent executed",
            agent=self.agent_type.value,
            success=result.success,
            confidence=result.confidence,
            summary=result.summary[:100]
        )
