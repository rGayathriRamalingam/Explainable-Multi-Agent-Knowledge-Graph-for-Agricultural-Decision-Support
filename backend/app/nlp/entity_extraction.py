"""
Entity extraction: semantic similarity-based approach with FAISS optimization.
Uses sentence embeddings to find relevant entities instead of keyword matching.
"""
import re
import pickle
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np
from app.utils.logger import get_logger
from app.services.hf_embedding_service import get_hf_embedding_service

logger = get_logger(__name__)

_LOCATION_PATTERNS = [
    r"\b(Tamil Nadu|Kerala|Karnataka|Andhra Pradesh|Maharashtra|Punjab|Uttar Pradesh|Rajasthan|Gujarat|West Bengal|Bihar|Odisha|Assam|Madhya Pradesh)\b",
    r"\b(Delhi|Mumbai|Chennai|Kolkata|Bangalore|Hyderabad|Ahmedabad|Pune)\b",
]

_faiss_extraction_indices = {}  # Cache FAISS indices for extraction
_extraction_items = {}  # Cache item lists
EXTRACTION_INDEX_DIR = Path(__file__).parent.parent.parent / "data" / "extraction_indices"


def _embed_texts(texts: List[str]) -> np.ndarray:
    return get_hf_embedding_service().embed_texts(texts)

def _build_extraction_index(entity_type: str, items: List[str]):
    """Build FAISS index for entity extraction."""
    import faiss
    
    if not items:
        return None, []
    
    logger.info(f"Building extraction index for {entity_type}: {len(items)} items")

    # Normalize all names: strip auto-generated _Var_ID or _ID suffixes
    # e.g. "Cotton_Var_3" -> "Cotton", "Black Cotton_21" -> "Black Cotton"
    # Deduplicate by normalized base name so each base crop appears once.
    _VAR_STRIP = re.compile(r'(?:_Var)?_\d+$', re.IGNORECASE)
    seen_bases: set = set()
    norm_names: List[str] = []   # normalized names for embedding
    orig_items: List[str] = []   # original names for entity linking
    for item in items:
        s = str(item)
        base = _VAR_STRIP.sub('', s).strip()
        base_lower = base.lower()
        if base_lower not in seen_bases:
            seen_bases.add(base_lower)
            norm_names.append(base)
            orig_items.append(s)

    logger.info(f"Deduplicated to {len(orig_items)} unique names (from {len(items)} items)")

    # Sample if more than 2000
    sampled_norm = norm_names
    sampled_orig = orig_items
    if len(orig_items) > 2000:
        step = len(orig_items) // 2000
        sampled_norm = norm_names[::step]
        sampled_orig = orig_items[::step]

    # Embed NORMALIZED names so "cotton" query matches "Cotton" reliably
    embeddings = _embed_texts(sampled_norm)
    embeddings = np.array(embeddings).astype('float32')

    # Normalize for cosine similarity
    faiss.normalize_L2(embeddings)

    # Build index
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)

    logger.info(f"Extraction index built for {entity_type}: {len(sampled_orig)} items")

    return index, sampled_orig  # Return original names for linking

def _save_extraction_index(entity_type: str, index, items: List[str]):
    """Save extraction index to disk."""
    import faiss
    
    EXTRACTION_INDEX_DIR.mkdir(parents=True, exist_ok=True)
    
    index_path = EXTRACTION_INDEX_DIR / f"{entity_type}.index"
    items_path = EXTRACTION_INDEX_DIR / f"{entity_type}.pkl"
    
    faiss.write_index(index, str(index_path))
    with open(items_path, 'wb') as f:
        pickle.dump(items, f)
    
    logger.info(f"Saved extraction index: {index_path}")

def _load_extraction_index(entity_type: str):
    """Load extraction index from disk."""
    import faiss
    
    index_path = EXTRACTION_INDEX_DIR / f"{entity_type}.index"
    items_path = EXTRACTION_INDEX_DIR / f"{entity_type}.pkl"
    
    if not index_path.exists() or not items_path.exists():
        return None, None
    
    index = faiss.read_index(str(index_path))
    with open(items_path, 'rb') as f:
        items = pickle.load(f)
    
    logger.info(f"Loaded extraction index: {entity_type} ({len(items)} items)")
    
    return index, items

def _get_or_build_extraction_index(entity_type: str, kg_items: List[str]):
    """Get cached extraction index or build new one."""
    # Check memory cache
    if entity_type in _faiss_extraction_indices:
        return _faiss_extraction_indices[entity_type], _extraction_items[entity_type]
    
    # Try loading from disk
    index, items = _load_extraction_index(entity_type)
    if index is not None:
        _faiss_extraction_indices[entity_type] = index
        _extraction_items[entity_type] = items
        return index, items
    
    # Build new index
    index, items = _build_extraction_index(entity_type, kg_items)
    if index is None:
        return None, []
    
    # Cache in memory
    _faiss_extraction_indices[entity_type] = index
    _extraction_items[entity_type] = items
    
    # Save to disk
    _save_extraction_index(entity_type, index, items)
    
    return index, items

def _deduplicate_entities(entities: List[str]) -> List[str]:
    """Remove duplicates like 'Wheat_1', 'Wheat_2' -> keep only 'Wheat'."""
    seen = set()
    result = []
    for e in entities:
        # Remove _ID suffix
        base = re.sub(r'_\d+$', '', e)
        if base not in seen:
            seen.add(base)
            result.append(e)
    return result


def extract_entities(text: str, kg_dict: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Extracts entities from text.
    Strategy: NER model (./ner) first, then FAISS semantic search fills any gaps.
    kg_dict: {"crops": [...], "diseases": [...], ...} from Neo4j
    """
    logger.info(f"Extracting entities from text: {text}")

    # Step 1: NER model extraction
    try:
        from app.nlp.ner_model_extractor import extract_entities_with_ner_model, merge_entity_candidates
        ner_results = extract_entities_with_ner_model(text)
    except Exception as e:
        logger.warning(f"NER model extraction failed: {e}")
        ner_results = {}

    # Step 2: FAISS semantic search as fallback / supplement
    semantic_results: Dict[str, List[str]] = {}
    if kg_dict:
        import faiss
        try:
            query_emb = _embed_texts([text])
            query_emb = np.array(query_emb).astype('float32')
            faiss.normalize_L2(query_emb)
        except Exception as e:
            logger.warning(f"Embedding API unavailable; skipping semantic extraction fallback: {e}")
            query_emb = None

        if query_emb is not None:
            for entity_type, items in kg_dict.items():
                if not items:
                    continue
                # Skip if NER already found entities for this type
                if ner_results.get(entity_type):
                    continue
                try:
                    index, indexed_items = _get_or_build_extraction_index(entity_type, items)
                    if index is None or not indexed_items:
                        continue

                    k = min(3, len(indexed_items))
                    distances, indices = index.search(query_emb, k)

                    matched = []
                    for dist, idx in zip(distances[0], indices[0]):
                        if dist >= 0.55 and idx < len(indexed_items):
                            matched.append(indexed_items[idx])

                    if matched:
                        semantic_results[entity_type] = _deduplicate_entities(matched)
                except Exception as e:
                    logger.warning(f"FAISS extraction failed for {entity_type}: {e}")

    # Step 3: Merge NER + FAISS results
    try:
        from app.nlp.ner_model_extractor import merge_entity_candidates
        merged = merge_entity_candidates(ner_results, semantic_results)
    except Exception:
        merged = {**semantic_results, **{k: v for k, v in ner_results.items() if v}}

    logger.info(f"Entities extracted (NER+FAISS): { {k: v for k, v in merged.items()} }")
    return merged
