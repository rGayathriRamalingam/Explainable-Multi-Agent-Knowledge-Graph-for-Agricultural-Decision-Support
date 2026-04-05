# Extended Graph Schema (AGRI KG)

This document describes extensions to the base graph model for richer queries, crop conflict handling, and disease–crop linking.

## New Relationship Types

### 1. AFFECTS (Disease → Crop)
- **Type:** `AFFECTS`
- **From:** Disease  
- **To:** Crop  
- **CSV:** `disease_crop_edges.csv`  
- **Purpose:** Enables diagnosis and risk assessment to include diseases (not only pests).

| Column           | Type   | Description                    |
|------------------|--------|--------------------------------|
| edge_id          | int    | Unique edge id                 |
| disease_id       | int    | Disease node id                |
| crop_id          | int    | Crop node id                   |
| severity_on_crop  | string | Low / Medium / High            |
| incidence_score  | float  | 0–1                            |

**Cypher after loading diseases and crops:**
```cypher
LOAD CSV WITH HEADERS FROM 'file:///disease_crop_edges.csv' AS row
MATCH (d:Disease {disease_id: toInteger(row.disease_id)}), (c:Crop {crop_id: toInteger(row.crop_id)})
CREATE (d)-[:AFFECTS {severity_on_crop: row.severity_on_crop, incidence_score: toFloat(row.incidence_score)}]->(c);
```

### 2. CONFLICTS_WITH (Crop → Crop)
- **Type:** `CONFLICTS_WITH`
- **From:** Crop  
- **To:** Crop  
- **CSV:** `crop_conflict_edges.csv`  
- **Purpose:** Model competition (same season, same nutrients, allelopathy) for conflict queries and scheme suggestions.

| Column     | Type   | Description                          |
|------------|--------|--------------------------------------|
| edge_id    | int    | Unique edge id                       |
| crop_id_1   | int    | First crop (lower id for consistency)|
| crop_id_2   | int    | Second crop                          |
| reason     | string | same_season / same_nutrients / allelopathy / land_use |
| season_id  | int    | Optional; season where conflict applies |

**Cypher:**
```cypher
LOAD CSV WITH HEADERS FROM 'file:///crop_conflict_edges.csv' AS row
MATCH (c1:Crop {crop_id: toInteger(row.crop_id_1)}), (c2:Crop {crop_id: toInteger(row.crop_id_2)})
CREATE (c1)-[:CONFLICTS_WITH {reason: row.reason, season_id: toIntegerOrNull(row.season_id)}]->(c2);
```

## Scheme Node Enrichment (optional)

For richer scheme answers and conflict handling, add optional properties to Scheme (if your importer supports extra columns):

| Property              | Type   | Description |
|-----------------------|--------|-------------|
| eligibility           | string | Who can apply |
| benefits              | string | Key benefits summary |
| application_process   | string | How to apply |
| conflict_resolution   | string | true/false – whether scheme helps with crop conflict / diversification |

Use the same `schemes.csv` with additional columns; Neo4j will store them as properties.

## File Checklist

- `crops.csv` – extended to 10,000 rows (see `scripts/extend_kg_to_10k_crops.py`)
- `disease_crop_edges.csv` – Disease AFFECTS Crop
- `crop_conflict_edges.csv` – Crop CONFLICTS_WITH Crop
- `schemes.csv` – add columns: eligibility, benefits, application_process, conflict_resolution (optional)
