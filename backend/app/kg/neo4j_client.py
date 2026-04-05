"""
Neo4j AuraDB client. KG is the single source of truth for reasoning and explanation.
Node types: Crop, Location, Pest, Disease, Treatment, Scheme
Relationships: IN_GROWN, ATTACKED_BY, TREATED_BY, BENEFITS
"""
from typing import Any, Dict, List, Optional

from neo4j import GraphDatabase
from neo4j.exceptions import ServiceUnavailable, TransientError

from app.config import settings
from app.utils.exceptions import KGConnectionError
from app.utils.logger import get_logger

logger = get_logger(__name__)


class Neo4jClient:
    """Thread-safe Neo4j driver wrapper."""

    def __init__(
        self,
        uri: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        database: Optional[str] = None,
    ):
        self._uri = uri or settings.NEO4J_URI
        self._user = user or settings.NEO4J_USERNAME
        self._password = password or settings.NEO4J_PASSWORD
        self._database = database or settings.NEO4J_DATABASE
        self._driver = None
        
        # CACHE: Avoid re-querying Neo4j for dictionary on every request
        self._kg_dictionary_cache: Optional[Dict[str, List[str]]] = None
        self._kg_nodes_cache: Optional[Dict[str, List[Dict[str, Any]]]] = None

    def connect(self):
        if self._driver is None:
            try:
                self._driver = GraphDatabase.driver(
                    self._uri,
                    auth=(self._user, self._password),
                )
                # Verify connection
                self._driver.verify_connectivity()
                logger.info("Neo4j connection established", uri=self._uri)
            except (ServiceUnavailable, TransientError) as e:
                logger.error("Neo4j connection failed", error=str(e))
                raise KGConnectionError(f"Neo4j connection error: {str(e)}")
            except Exception as e:
                logger.error("Neo4j driver creation failed", error=str(e))
                raise KGConnectionError(f"Neo4j driver error: {str(e)}")

    def close(self):
        if self._driver:
            self._driver.close()
            self._driver = None

    def run_query(self, query: str, parameters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Execute Cypher and return list of records as dicts."""
        self.connect()
        try:
            with self._driver.session(database=self._database) as session:
                result = session.run(query, parameters or {})
                return [dict(r) for r in result]
        except (ServiceUnavailable, TransientError) as e:
            logger.error("Neo4j query failed", error=str(e), query=query[:100])
            raise KGConnectionError(f"Neo4j query error: {str(e)}")
        except Exception as e:
            logger.error("Neo4j query exception", error=str(e), query=query[:100])
            raise

    def get_nodes_by_label(self, label: str) -> List[Dict[str, Any]]:
        """Fetch all nodes of a given label for entity dictionary / linking."""
        # Map label to correct ID and name fields
        id_field = f"{label.lower()}_id"
        name_field_map = {
            "Location": "location_name",
            "Scheme": "scheme_name",
            "Soil": "soil_name",
            "Season": "season_name",
        }
        name_field = name_field_map.get(label, "name")
        
        q = f"MATCH (n:{label}) RETURN n.{id_field} AS id, n.{name_field} AS name"
        rows = self.run_query(q)
        return [{"id": r["id"], "name": r.get("name") or str(r["id"])} for r in rows if r.get("id") is not None]

    def get_kg_dictionary(self) -> Dict[str, List[str]]:
        """Build entity dictionary from KG node names for entity extraction. NOW INCLUDES ALL 8 TYPES."""
        labels = ["Crop", "Location", "Pest", "Disease", "Scheme", "Soil", "Season", "Treatment"]
        out = {}
        for label in labels:
            nodes = self.get_nodes_by_label(label)
            key = label.lower() + "s"  # Crop -> crops
            out[key] = [n.get("name") or n["id"] for n in nodes if n.get("name") or n.get("id")]
        return out

    def get_kg_nodes_by_type(self) -> Dict[str, List[Dict[str, Any]]]:
        """Return nodes grouped by label for entity linking. NOW INCLUDES ALL 8 TYPES."""
        labels = ["Crop", "Location", "Pest", "Disease", "Treatment", "Scheme", "Soil", "Season"]
        out = {}
        for label in labels:
            out[label] = self.get_nodes_by_label(label)
        return out


# Singleton for app use
_neo4j_client: Optional[Neo4jClient] = None


def get_neo4j_client() -> Neo4jClient:
    global _neo4j_client
    if _neo4j_client is None:
        _neo4j_client = Neo4jClient()
    return _neo4j_client
