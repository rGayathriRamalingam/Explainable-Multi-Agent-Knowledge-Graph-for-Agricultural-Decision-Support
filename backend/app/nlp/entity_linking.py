"""
Entity linking: map entity text → nearest KG node → node ID.
Uses HF embedding API for similarity (no local model inference).
Optimized with FAISS for 100x faster entity linking.
"""
import pickle
from pathlib import Path
from typing import Any, Dict, List
import numpy as np

from app.config import settings
from app.services.hf_embedding_service import get_hf_embedding_service
from app.utils.logger import get_logger

logger = get_logger(__name__)

_faiss_indices = {}  # Cache FAISS indices per entity type
_node_mappings = {}  # Cache node data per entity type

INDEX_DIR = Path(__file__).parent.parent.parent / "data" / "faiss_indices"


def _embed_texts(texts: List[str]) -> np.ndarray:
    return get_hf_embedding_service().embed_texts(texts)


def _build_faiss_index(label: str, nodes: List[Dict[str, Any]]):
    """Build FAISS index for a specific entity type."""
    import faiss
    
    logger.info(f"Building FAISS index for {label}...")
    
    # Filter valid nodes
    valid_nodes = [n for n in nodes if n.get("id") is not None and n.get("name")]
    if not valid_nodes:
        return None, None
    
    # Get embeddings
    node_names = [n.get("name", n.get("id", "")) for n in valid_nodes]
    embeddings = _embed_texts(node_names)
    embeddings = np.array(embeddings).astype('float32')
    
    # Normalize for cosine similarity
    faiss.normalize_L2(embeddings)
    
    # Build index
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatIP(dimension)  # Inner product = cosine similarity after normalization
    index.add(embeddings)
    
    logger.info(f"FAISS index built for {label}: {len(valid_nodes)} nodes")
    
    return index, valid_nodes


def _save_index(label: str, index, nodes: List[Dict[str, Any]]):
    """Save FAISS index and node mappings to disk."""
    import faiss
    
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    
    # Save FAISS index
    index_path = INDEX_DIR / f"{label.lower()}.index"
    faiss.write_index(index, str(index_path))
    
    # Save node mappings
    mapping_path = INDEX_DIR / f"{label.lower()}.pkl"
    with open(mapping_path, 'wb') as f:
        pickle.dump(nodes, f)
    
    logger.info(f"Saved FAISS index: {index_path}")


def _load_index(label: str):
    """Load FAISS index and node mappings from disk."""
    import faiss
    
    index_path = INDEX_DIR / f"{label.lower()}.index"
    mapping_path = INDEX_DIR / f"{label.lower()}.pkl"
    
    if not index_path.exists() or not mapping_path.exists():
        return None, None
    
    # Load FAISS index
    index = faiss.read_index(str(index_path))
    
    # Load node mappings
    with open(mapping_path, 'rb') as f:
        nodes = pickle.load(f)
    
    logger.info(f"Loaded FAISS index: {index_path} ({len(nodes)} nodes)")
    
    return index, nodes


def _get_or_build_index(label: str, nodes: List[Dict[str, Any]]):
    """Get cached FAISS index or build new one."""
    # Check memory cache
    if label in _faiss_indices:
        return _faiss_indices[label], _node_mappings[label]
    
    # Try loading from disk
    index, cached_nodes = _load_index(label)
    if index is not None:
        _faiss_indices[label] = index
        _node_mappings[label] = cached_nodes
        return index, cached_nodes
    
    # Build new index
    index, valid_nodes = _build_faiss_index(label, nodes)
    if index is None:
        return None, None
    
    # Cache in memory
    _faiss_indices[label] = index
    _node_mappings[label] = valid_nodes
    
    # Save to disk
    _save_index(label, index, valid_nodes)
    
    return index, valid_nodes


def link_entities_to_kg(
    entities: Dict[str, List[str]],
    kg_nodes_by_type: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Link extracted entity strings to KG nodes using FAISS for fast similarity search.
    kg_nodes_by_type: e.g. {"Crop": [{"id": "c1", "name": "Rice"}, ...], "Location": [...]}
    Returns entities with linked node IDs.
    """
    logger.info("Entity linking started (FAISS-optimized)", entities=entities)
    logger.info("KG nodes sample", sample={k: len(v) for k, v in kg_nodes_by_type.items()})
    
    linked: Dict[str, List[Dict[str, Any]]] = {}

    for entity_type, values in entities.items():
        if not values:
            continue
        
        # Map entity_type to KG label
        label_map = {
            "locations": "Location",
            "crops": "Crop",
            "pests": "Pest",
            "diseases": "Disease",
            "schemes": "Scheme",
            "soils": "Soil",
            "seasons": "Season",
            "treatments": "Treatment",
        }
        label = label_map.get(entity_type)
        if not label or label not in kg_nodes_by_type:
            logger.warning(f"No KG label for entity_type: {entity_type}")
            linked[entity_type] = [{"text": v, "node_id": None} for v in values]
            continue

        nodes = kg_nodes_by_type[label]
        if not nodes:
            logger.warning(f"No nodes found for label: {label}")
            linked[entity_type] = [{"text": v, "node_id": None} for v in values]
            continue

        # Get or build FAISS index
        index, valid_nodes = _get_or_build_index(label, nodes)
        if index is None or not valid_nodes:
            logger.warning(f"No valid FAISS index for label: {label}")
            linked[entity_type] = [{"text": v, "node_id": None} for v in values]
            continue

        logger.info(f"Using FAISS index for {label}: {len(valid_nodes)} nodes")

        # Encode query entities
        entity_emb = _embed_texts(values)
        entity_emb = np.array(entity_emb).astype('float32')
        
        # Normalize for cosine similarity
        import faiss
        faiss.normalize_L2(entity_emb)
        
        # Search FAISS index (k=1 for nearest neighbor)
        distances, indices = index.search(entity_emb, 1)
        
        # Build results
        result = []
        for i, val in enumerate(values):
            best_idx = indices[i][0]
            node = valid_nodes[best_idx]
            node_id = node.get("id")
            node_name = node.get("name", node.get("id", ""))
            similarity = distances[i][0]  # Cosine similarity (0-1)

            # Skip low-confidence links to avoid wrong node associations
            if similarity < float(settings.ENTITY_LINK_MIN_SIMILARITY):
                logger.warning(
                    f"Low similarity linking '{val}' -> '{node_name}' ({similarity:.3f}), skipping"
                )
                continue
            
            logger.info(f"Linking {val} -> {node_name} (ID: {node_id}, similarity: {similarity:.3f})")
            result.append({
                "text": val,
                "node_id": node_id,
                "node_name": node_name,
            })
        linked[entity_type] = result

    logger.info("Entity linking completed (FAISS)", linked=linked)
    return linked
