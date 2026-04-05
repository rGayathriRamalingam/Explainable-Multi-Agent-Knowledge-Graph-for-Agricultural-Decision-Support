"""
Pre-build FAISS indices at startup for faster query processing.
Run this once after starting the backend.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from app.kg.neo4j_client import get_neo4j_client
from app.nlp.entity_extraction import _get_or_build_extraction_index
from app.nlp.entity_linking import _get_or_build_index

print("\n" + "="*60)
print("BUILDING FAISS INDICES FOR FAST QUERY PROCESSING")
print("="*60 + "\n")

# Get KG data
print("Connecting to Neo4j...")
client = get_neo4j_client()

print("Fetching KG dictionary...")
kg_dict = client.get_kg_dictionary()

print("Fetching KG nodes...")
kg_nodes = client.get_kg_nodes_by_type()

print("\n" + "-"*60)
print("BUILDING EXTRACTION INDICES")
print("-"*60)

# Build extraction indices
for entity_type in ["crops", "pests", "diseases", "schemes", "soils", "seasons", "treatments"]:
    items = kg_dict.get(entity_type, [])
    if items:
        print(f"Building extraction index for {entity_type}...")
        _get_or_build_extraction_index(entity_type, items)

print("\n" + "-"*60)
print("BUILDING LINKING INDICES")
print("-"*60)

# Build linking indices
label_map = {
    "Crop": "crops",
    "Location": "locations",
    "Pest": "pests",
    "Disease": "diseases",
    "Scheme": "schemes",
    "Soil": "soils",
    "Season": "seasons",
    "Treatment": "treatments"
}

for label, entity_type in label_map.items():
    nodes = kg_nodes.get(label, [])
    if nodes:
        print(f"Building linking index for {label}...")
        _get_or_build_index(label, nodes)

print("\n" + "="*60)
print("✓ ALL INDICES BUILT SUCCESSFULLY")
print("="*60)
print("\nBackend is now ready for fast query processing!")
print("Subsequent queries will use cached indices.\n")
