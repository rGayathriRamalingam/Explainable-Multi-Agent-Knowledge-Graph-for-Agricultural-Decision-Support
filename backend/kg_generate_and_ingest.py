"""
Generate synthetic/derived datasets and ingest everything into Neo4j.

This script makes the KG more self-sufficient by:
- Ingesting base CSVs in References/datasets/
- Ingesting extended CSVs (10k crops + extended edges) if present
- Deriving new relationships that improve query coverage:
  - (Soil)-[:SUITABLE_FOR]->(Crop) derived from IN_GROWN.soil_id evidence
  - (Crop)-[:PLANTED_IN]->(Season) derived from Season.major_crops lists
  - (Location)-[:HAS_DOMINANT_SOIL]->(Soil) derived from Location.dominant_soil_id

Run from repo root or backend/:
  python backend/kg_generate_and_ingest.py
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from app.kg.neo4j_client import get_neo4j_client


REPO_ROOT = Path(__file__).resolve().parent.parent
DATASETS = REPO_ROOT / "References" / "datasets"


def _read_csv(path: Path) -> List[Dict[str, str]]:
    with open(path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader)


def _to_int(x: Any) -> Optional[int]:
    if x is None:
        return None
    s = str(x).strip()
    if s == "":
        return None
    return int(float(s))


def _to_float(x: Any) -> Optional[float]:
    if x is None:
        return None
    s = str(x).strip()
    if s == "":
        return None
    return float(s)


def _batched(items: List[Dict[str, Any]], batch_size: int) -> Iterable[List[Dict[str, Any]]]:
    for i in range(0, len(items), batch_size):
        yield items[i : i + batch_size]


def _ensure_constraints(client) -> None:
    # Idempotent constraints for faster MERGE
    constraints = [
        ("Crop", "crop_id"),
        ("Disease", "disease_id"),
        ("Pest", "pest_id"),
        ("Treatment", "treatment_id"),
        ("Scheme", "scheme_id"),
        ("Location", "location_id"),
        ("Soil", "soil_id"),
        ("Season", "season_id"),
    ]
    for label, key in constraints:
        q = f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n.{key} IS UNIQUE"
        try:
            client.run_query(q)
        except Exception:
            # Aura/permissions vary; continue even if constraints aren't allowed.
            pass


def _ingest_nodes(client) -> None:
    # Prefer extended crops if present, else base crops
    crops_path = DATASETS / "crops_extended_10k.csv"
    if not crops_path.exists():
        crops_path = DATASETS / "crops.csv"
    crops = _read_csv(crops_path)
    crop_rows: List[Dict[str, Any]] = []
    for r in crops:
        crop_rows.append(
            {
                "crop_id": _to_int(r.get("crop_id")),
                "name": r.get("name"),
                "category": r.get("category"),
                "duration_days": _to_int(r.get("duration_days")),
                "temp_min_c": _to_float(r.get("temp_min_c")),
                "temp_max_c": _to_float(r.get("temp_max_c")),
                "water_requirement": r.get("water_requirement"),
                "ph_min": _to_float(r.get("ph_min")),
                "ph_max": _to_float(r.get("ph_max")),
                "yield_kg_per_hectare": _to_int(r.get("yield_kg_per_hectare")),
                "msp_rs_per_quintal": _to_int(r.get("msp_rs_per_quintal")),
                "input_cost_level": r.get("input_cost_level"),
            }
        )

    diseases = _read_csv(DATASETS / "diseases.csv")
    disease_rows = [
        {
            "disease_id": _to_int(r.get("disease_id")),
            "name": r.get("name"),
            "type": r.get("type"),
            "severity": r.get("severity"),
            "favorable_temp_min_c": _to_float(r.get("favorable_temp_min_c")),
            "favorable_temp_max_c": _to_float(r.get("favorable_temp_max_c")),
            "favorable_humidity_min": _to_float(r.get("favorable_humidity_min")),
            "favorable_humidity_max": _to_float(r.get("favorable_humidity_max")),
        }
        for r in diseases
    ]

    pests = _read_csv(DATASETS / "pests.csv")
    pest_rows = [
        {
            "pest_id": _to_int(r.get("pest_id")),
            "name": r.get("name"),
            "damage_type": r.get("damage_type"),
            "peak_season": r.get("peak_season"),
            "control_method": r.get("control_method"),
        }
        for r in pests
    ]

    treatments = _read_csv(DATASETS / "treatments.csv")
    treatment_rows = [
        {
            "treatment_id": _to_int(r.get("treatment_id")),
            "name": r.get("name"),
            "type": r.get("type"),
            "cost_level": r.get("cost_level"),
        }
        for r in treatments
    ]

    # Prefer enriched schemes if present
    schemes_path = DATASETS / "schemes_enriched.csv"
    if not schemes_path.exists():
        schemes_path = DATASETS / "schemes.csv"
    schemes = _read_csv(schemes_path)
    scheme_rows = []
    for r in schemes:
        scheme_rows.append(
            {
                "scheme_id": _to_int(r.get("scheme_id")),
                "scheme_name": r.get("scheme_name") or r.get("name"),
                "scheme_type": r.get("scheme_type") or r.get("type"),
                "focus_area": r.get("focus_area"),
                "applicable_crop_categories": r.get("applicable_crop_categories"),
                "applicable_locations": r.get("applicable_locations"),
                "applicable_seasons": r.get("applicable_seasons"),
                "description": r.get("description"),
                "eligibility": r.get("eligibility"),
                "benefits": r.get("benefits"),
                "conflict_resolution": r.get("conflict_resolution"),
            }
        )

    locations = _read_csv(DATASETS / "locations.csv")
    location_rows = []
    for r in locations:
        location_rows.append(
            {
                "location_id": _to_int(r.get("location_id")),
                "location_name": r.get("location_name") or r.get("name"),
                "location_type": r.get("location_type"),
                "climate_zone": r.get("climate_zone"),
                "rainfall_pattern": r.get("rainfall_pattern"),
                "dominant_soil_id": _to_int(r.get("dominant_soil_id")),
                "major_crops": r.get("major_crops"),
            }
        )

    soils = _read_csv(DATASETS / "soils.csv")
    soil_rows = []
    for r in soils:
        soil_rows.append(
            {
                "soil_id": _to_int(r.get("soil_id")),
                "soil_name": r.get("soil_name") or r.get("name"),
                "texture": r.get("texture"),
                "ph_min": _to_float(r.get("ph_min")),
                "ph_max": _to_float(r.get("ph_max")),
                "water_retention": r.get("water_retention"),
                "drainage": r.get("drainage"),
                "fertility": r.get("fertility"),
                "found_in_regions": r.get("found_in_regions"),
                "suitable_for_crops": r.get("suitable_for_crops"),
            }
        )

    seasons = _read_csv(DATASETS / "seasons.csv")
    season_rows = []
    for r in seasons:
        season_rows.append(
            {
                "season_id": _to_int(r.get("season_id")),
                "season_name": r.get("season_name") or r.get("name"),
                "start_month": r.get("start_month"),
                "end_month": r.get("end_month"),
                "avg_rainfall_mm": r.get("avg_rainfall_mm"),
                "temp_range_c": r.get("temp_range_c"),
                "humidity_level": r.get("humidity_level"),
                "duration_days": _to_int(r.get("duration_days")),
                "description": r.get("description"),
                "major_crops": r.get("major_crops"),
            }
        )

    # --- write nodes ---
    client.run_query(
        """
        UNWIND $rows AS row
        MERGE (c:Crop {crop_id: row.crop_id})
        SET c += row
        """,
        {"rows": crop_rows},
    )
    client.run_query(
        """
        UNWIND $rows AS row
        MERGE (d:Disease {disease_id: row.disease_id})
        SET d += row
        """,
        {"rows": disease_rows},
    )
    client.run_query(
        """
        UNWIND $rows AS row
        MERGE (p:Pest {pest_id: row.pest_id})
        SET p += row
        """,
        {"rows": pest_rows},
    )
    client.run_query(
        """
        UNWIND $rows AS row
        MERGE (t:Treatment {treatment_id: row.treatment_id})
        SET t += row
        """,
        {"rows": treatment_rows},
    )
    client.run_query(
        """
        UNWIND $rows AS row
        MERGE (s:Scheme {scheme_id: row.scheme_id})
        SET s += row
        """,
        {"rows": scheme_rows},
    )
    client.run_query(
        """
        UNWIND $rows AS row
        MERGE (l:Location {location_id: row.location_id})
        SET l += row
        """,
        {"rows": location_rows},
    )
    client.run_query(
        """
        UNWIND $rows AS row
        MERGE (s:Soil {soil_id: row.soil_id})
        SET s += row
        """,
        {"rows": soil_rows},
    )
    client.run_query(
        """
        UNWIND $rows AS row
        MERGE (s:Season {season_id: row.season_id})
        SET s += row
        """,
        {"rows": season_rows},
    )


def _ingest_edges(client) -> None:
    # Crop -> Location (IN_GROWN)
    crop_loc_path = DATASETS / "crop_location_edges_extended.csv"
    if not crop_loc_path.exists():
        crop_loc_path = DATASETS / "crop_location_edges.csv"
    crop_loc = _read_csv(crop_loc_path)
    crop_loc_rows = [
        {
            "crop_id": _to_int(r.get("crop_id")),
            "location_id": _to_int(r.get("location_id")),
            "suitability_level": r.get("suitability_level"),
            "suitability_score": _to_float(r.get("suitability_score")),
            "climate_zone": r.get("climate_zone"),
            "soil_id": _to_int(r.get("soil_id")),
        }
        for r in crop_loc
    ]
    for batch in _batched(crop_loc_rows, 2000):
        client.run_query(
            """
            UNWIND $rows AS row
            MATCH (c:Crop {crop_id: row.crop_id})
            MATCH (l:Location {location_id: row.location_id})
            MERGE (c)-[r:IN_GROWN]->(l)
            SET r.suitability_level = row.suitability_level,
                r.suitability_score = row.suitability_score,
                r.climate_zone = row.climate_zone,
                r.soil_id = row.soil_id
            """,
            {"rows": batch},
        )

    # Crop -> Pest (ATTACKED_BY)
    crop_pest = _read_csv(DATASETS / "crop_pest_edges.csv")
    crop_pest_rows = [
        {
            "crop_id": _to_int(r.get("crop_id")),
            "pest_id": _to_int(r.get("pest_id")),
            "damage_type": r.get("damage_type"),
            "peak_season_id": _to_int(r.get("peak_season_id")),
            "control_method": r.get("control_method"),
            "infestation_probability": _to_float(r.get("infestation_probability")),
        }
        for r in crop_pest
    ]
    client.run_query(
        """
        UNWIND $rows AS row
        MATCH (c:Crop {crop_id: row.crop_id})
        MATCH (p:Pest {pest_id: row.pest_id})
        MERGE (c)-[r:ATTACKED_BY]->(p)
        SET r.damage_type = row.damage_type,
            r.peak_season_id = row.peak_season_id,
            r.control_method = row.control_method,
            r.infestation_probability = row.infestation_probability,
            r.threat_type = 'pest'
        """,
        {"rows": crop_pest_rows},
    )

    # Crop -> Disease (ATTACKED_BY) from disease_crop_edges.csv
    disease_crop = _read_csv(DATASETS / "disease_crop_edges.csv")
    disease_crop_rows = [
        {
            "crop_id": _to_int(r.get("crop_id")),
            "disease_id": _to_int(r.get("disease_id")),
            "severity_on_crop": r.get("severity_on_crop"),
            "incidence_score": _to_float(r.get("incidence_score")),
        }
        for r in disease_crop
    ]
    client.run_query(
        """
        UNWIND $rows AS row
        MATCH (c:Crop {crop_id: row.crop_id})
        MATCH (d:Disease {disease_id: row.disease_id})
        MERGE (c)-[r:ATTACKED_BY]->(d)
        SET r.severity_on_crop = row.severity_on_crop,
            r.incidence_score = row.incidence_score,
            r.threat_type = 'disease'
        """,
        {"rows": disease_crop_rows},
    )

    # Disease -> Treatment (TREATED_BY)
    disease_treatment = _read_csv(DATASETS / "disease_treatment_edges.csv")
    disease_treatment_rows = [
        {
            "disease_id": _to_int(r.get("disease_id")),
            "treatment_id": _to_int(r.get("treatment_id")),
            "treatment_type": r.get("treatment_type"),
            "efficacy_score": _to_float(r.get("efficacy_score")),
            "recommendation_level": r.get("recommendation_level"),
        }
        for r in disease_treatment
    ]
    for batch in _batched(disease_treatment_rows, 2000):
        client.run_query(
            """
            UNWIND $rows AS row
            MATCH (d:Disease {disease_id: row.disease_id})
            MATCH (t:Treatment {treatment_id: row.treatment_id})
            MERGE (d)-[r:TREATED_BY]->(t)
            SET r.treatment_type = row.treatment_type,
                r.efficacy_score = row.efficacy_score,
                r.recommendation_level = row.recommendation_level
            """,
            {"rows": batch},
        )

    # Pest -> Treatment (CONTROLLED_BY) (generated from pest_treatment_edges.csv)
    pest_treatment_path = DATASETS / "pest_treatment_edges.csv"
    if pest_treatment_path.exists():
        pest_treatment = _read_csv(pest_treatment_path)
        pest_treatment_rows = [
            {
                "pest_id": _to_int(r.get("pest_id")),
                "treatment_id": _to_int(r.get("treatment_id")),
                "damage_type_targeted": r.get("damage_type_targeted"),
                "efficacy_score": _to_float(r.get("efficacy_score")),
                "application_priority": r.get("application_priority"),
            }
            for r in pest_treatment
        ]
        for batch in _batched(pest_treatment_rows, 2000):
            client.run_query(
                """
                UNWIND $rows AS row
                MATCH (p:Pest {pest_id: row.pest_id})
                MATCH (t:Treatment {treatment_id: row.treatment_id})
                MERGE (p)-[r:CONTROLLED_BY]->(t)
                SET r.damage_type_targeted = row.damage_type_targeted,
                    r.efficacy_score = row.efficacy_score,
                    r.application_priority = row.application_priority
                """,
                {"rows": batch},
            )

    # Scheme -> Crop (BENEFITS)
    scheme_crop_path = DATASETS / "scheme_crop_edges_extended.csv"
    if not scheme_crop_path.exists():
        scheme_crop_path = DATASETS / "scheme_crop_edges.csv"
    scheme_crop = _read_csv(scheme_crop_path)
    scheme_crop_rows = [
        {
            "scheme_id": _to_int(r.get("scheme_id")),
            "crop_id": _to_int(r.get("crop_id")),
            "benefit_type": r.get("benefit_type"),
            "priority_level": r.get("priority_level"),
        }
        for r in scheme_crop
    ]
    for batch in _batched(scheme_crop_rows, 2000):
        client.run_query(
            """
            UNWIND $rows AS row
            MATCH (s:Scheme {scheme_id: row.scheme_id})
            MATCH (c:Crop {crop_id: row.crop_id})
            MERGE (s)-[r:BENEFITS]->(c)
            SET r.benefit_type = row.benefit_type,
                r.priority_level = row.priority_level
            """,
            {"rows": batch},
        )

    # Crop -> Crop conflicts (CONFLICTS_WITH)
    conflict_path = DATASETS / "crop_conflict_edges.csv"
    if conflict_path.exists():
        conflicts = _read_csv(conflict_path)
        conflict_rows = [
            {
                "crop_id_1": _to_int(r.get("crop_id_1")),
                "crop_id_2": _to_int(r.get("crop_id_2")),
                "reason": r.get("reason"),
                "season_id": _to_int(r.get("season_id")),
            }
            for r in conflicts
        ]
        for batch in _batched(conflict_rows, 2000):
            client.run_query(
                """
                UNWIND $rows AS row
                MATCH (c1:Crop {crop_id: row.crop_id_1})
                MATCH (c2:Crop {crop_id: row.crop_id_2})
                MERGE (c1)-[r:CONFLICTS_WITH]->(c2)
                SET r.reason = row.reason,
                    r.season_id = row.season_id
                """,
                {"rows": batch},
            )


def _generate_crop_season_edges() -> Path:
    crops_path = DATASETS / "crops_extended_10k.csv"
    if not crops_path.exists():
        crops_path = DATASETS / "crops.csv"
    crops = _read_csv(crops_path)
    crop_name_to_id: Dict[str, int] = {}
    for r in crops:
        cid = _to_int(r.get("crop_id"))
        name = (r.get("name") or "").strip()
        if cid is not None and name:
            crop_name_to_id[name.lower()] = cid

    seasons = _read_csv(DATASETS / "seasons.csv")
    out_rows: List[Dict[str, Any]] = []
    edge_id = 0

    def match_crop_id(raw: str) -> Optional[int]:
        key = raw.strip().lower()
        if key in crop_name_to_id:
            return crop_name_to_id[key]
        # allow matching synthetic variants like "Rice Hybrid" -> "Rice"
        for base in crop_name_to_id.keys():
            if key.startswith(base + " "):
                return crop_name_to_id[base]
        return None

    for s in seasons:
        sid = _to_int(s.get("season_id"))
        major = s.get("major_crops") or ""
        crops_list = [x.strip() for x in major.split(",") if x.strip()]
        for cname in crops_list:
            cid = match_crop_id(cname)
            if sid is None or cid is None:
                continue
            edge_id += 1
            out_rows.append({"edge_id": edge_id, "crop_id": cid, "season_id": sid, "optimal": True, "source": "season.major_crops"})

    out_path = DATASETS / "crop_season_edges_derived.csv"
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["edge_id", "crop_id", "season_id", "optimal", "source"])
        w.writeheader()
        for r in out_rows:
            w.writerow(r)
    return out_path


def _generate_soil_crop_edges() -> Path:
    # derive from crop_location edges: group by soil_id then crop_id, avg suitability_score
    edge_path = DATASETS / "crop_location_edges_extended.csv"
    if not edge_path.exists():
        edge_path = DATASETS / "crop_location_edges.csv"
    edges = _read_csv(edge_path)

    agg: Dict[Tuple[int, int], Tuple[float, int]] = {}
    for e in edges:
        soil_id = _to_int(e.get("soil_id"))
        crop_id = _to_int(e.get("crop_id"))
        score = _to_float(e.get("suitability_score"))
        if soil_id is None or crop_id is None or score is None:
            continue
        key = (soil_id, crop_id)
        if key not in agg:
            agg[key] = (score, 1)
        else:
            s, n = agg[key]
            agg[key] = (s + score, n + 1)

    # produce top crops per soil
    by_soil: Dict[int, List[Tuple[int, float, int]]] = {}
    for (soil_id, crop_id), (sum_score, n) in agg.items():
        by_soil.setdefault(soil_id, []).append((crop_id, sum_score / n, n))

    out_rows: List[Dict[str, Any]] = []
    edge_id = 0
    for soil_id, items in by_soil.items():
        items.sort(key=lambda x: x[1], reverse=True)
        for crop_id, avg_score, evidence_n in items[:50]:
            edge_id += 1
            out_rows.append(
                {
                    "edge_id": edge_id,
                    "soil_id": soil_id,
                    "crop_id": crop_id,
                    "suitability_score": round(avg_score, 4),
                    "evidence_count": evidence_n,
                    "source": "derived_from_IN_GROWN",
                }
            )

    out_path = DATASETS / "soil_crop_edges_derived.csv"
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["edge_id", "soil_id", "crop_id", "suitability_score", "evidence_count", "source"],
        )
        w.writeheader()
        for r in out_rows:
            w.writerow(r)
    return out_path


def _ingest_derived_edges(client) -> None:
    crop_season_path = _generate_crop_season_edges()
    soil_crop_path = _generate_soil_crop_edges()

    crop_season = _read_csv(crop_season_path)
    crop_season_rows = [
        {"crop_id": _to_int(r.get("crop_id")), "season_id": _to_int(r.get("season_id")), "optimal": True, "source": r.get("source")}
        for r in crop_season
        if _to_int(r.get("crop_id")) is not None and _to_int(r.get("season_id")) is not None
    ]
    client.run_query(
        """
        UNWIND $rows AS row
        MATCH (c:Crop {crop_id: row.crop_id})
        MATCH (s:Season {season_id: row.season_id})
        MERGE (c)-[r:PLANTED_IN]->(s)
        SET r.optimal = row.optimal,
            r.source = row.source
        """,
        {"rows": crop_season_rows},
    )

    soil_crop = _read_csv(soil_crop_path)
    soil_crop_rows = [
        {
            "soil_id": _to_int(r.get("soil_id")),
            "crop_id": _to_int(r.get("crop_id")),
            "suitability_score": _to_float(r.get("suitability_score")),
            "evidence_count": _to_int(r.get("evidence_count")),
            "source": r.get("source"),
        }
        for r in soil_crop
        if _to_int(r.get("soil_id")) is not None and _to_int(r.get("crop_id")) is not None
    ]
    for batch in _batched(soil_crop_rows, 2000):
        client.run_query(
            """
            UNWIND $rows AS row
            MATCH (s:Soil {soil_id: row.soil_id})
            MATCH (c:Crop {crop_id: row.crop_id})
            MERGE (s)-[r:SUITABLE_FOR]->(c)
            SET r.suitability_score = row.suitability_score,
                r.evidence_count = row.evidence_count,
                r.source = row.source
            """,
            {"rows": batch},
        )

    # Location -> Soil explicit edge from dominant_soil_id
    client.run_query(
        """
        MATCH (l:Location)
        WHERE l.dominant_soil_id IS NOT NULL
        MATCH (s:Soil {soil_id: l.dominant_soil_id})
        MERGE (l)-[:HAS_DOMINANT_SOIL]->(s)
        """
    )


def main() -> None:
    client = get_neo4j_client()
    _ensure_constraints(client)
    _ingest_nodes(client)
    _ingest_edges(client)
    _ingest_derived_edges(client)
    print("KG generation + ingestion complete.")


if __name__ == "__main__":
    main()

