# Loading Extended KG Edges (AFFECTS, CONFLICTS_WITH)

After loading the base graph from CSVs (crops, diseases, locations, etc.), run the following in Neo4j Browser or Cypher Shell.

**Assumptions:** Nodes `Crop` and `Disease` already exist with `crop_id` and `disease_id`. CSV files are in Neo4j import directory (e.g. `import/` or as configured).

## 1. Create AFFECTS (Disease → Crop)

Ensure `disease_crop_edges.csv` has columns: `edge_id`, `disease_id`, `crop_id`, `severity_on_crop`, `incidence_score`.

```cypher
LOAD CSV WITH HEADERS FROM 'file:///disease_crop_edges.csv' AS row
MATCH (d:Disease), (c:Crop)
WHERE d.disease_id = toInteger(row.disease_id) AND c.crop_id = toInteger(row.crop_id)
CREATE (d)-[:AFFECTS {
  severity_on_crop: row.severity_on_crop,
  incidence_score: toFloat(row.incidence_score)
}]->(c);
```

## 2. Create CONFLICTS_WITH (Crop ↔ Crop)

Ensure `crop_conflict_edges.csv` has columns: `edge_id`, `crop_id_1`, `crop_id_2`, `reason`, `season_id`.

```cypher
LOAD CSV WITH HEADERS FROM 'file:///crop_conflict_edges.csv' AS row
MATCH (c1:Crop), (c2:Crop)
WHERE c1.crop_id = toInteger(row.crop_id_1) AND c2.crop_id = toInteger(row.crop_id_2)
CREATE (c1)-[:CONFLICTS_WITH {
  reason: row.reason,
  season_id: toIntegerOrNull(row.season_id)
}]->(c2);
```

## 3. Optional: Enriched schemes

To use eligibility/benefits/conflict_resolution on Scheme nodes, use `schemes_enriched.csv` (with columns eligibility, benefits, conflict_resolution) when creating or updating Scheme nodes, or run a separate update after base import.

## 4. Using 10,000 crops

- Replace `crops.csv` with `crops_extended_10k.csv` in your import (same schema).
- Merge `crop_location_edges_extended.csv` and `scheme_crop_edges_extended.csv` with existing edge CSVs (or append and re-import) so new crop IDs get location and scheme links.
