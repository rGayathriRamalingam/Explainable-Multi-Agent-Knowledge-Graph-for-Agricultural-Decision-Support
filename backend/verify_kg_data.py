"""
Verify Knowledge Graph Data Coverage
Connects to Neo4j and checks if at least 80% of expected data is loaded.
"""

from app.kg.neo4j_client import get_neo4j_client
from typing import Dict, Any
import sys


def get_kg_statistics(client) -> Dict[str, Any]:
    """Query Neo4j for comprehensive statistics."""
    
    stats = {}
    
    # Total nodes and relationships
    result = client.run_query("MATCH (n) RETURN count(n) as total_nodes")
    stats['total_nodes'] = result[0]['total_nodes'] if result else 0
    
    result = client.run_query("MATCH ()-[r]->() RETURN count(r) as total_relationships")
    stats['total_relationships'] = result[0]['total_relationships'] if result else 0
    
    # Node counts by label
    labels = ['Crop', 'Disease', 'Pest', 'Treatment', 'Scheme', 'Location', 'Soil', 'Season']
    for label in labels:
        result = client.run_query(f"MATCH (n:{label}) RETURN count(n) as count")
        stats[f'{label.lower()}_nodes'] = result[0]['count'] if result else 0
    
    # Relationship counts by type
    rel_types = [
        'IN_GROWN', 'ATTACKED_BY', 'TREATED_BY', 'CONTROLLED_BY', 
        'BENEFITS', 'CONFLICTS_WITH', 'PLANTED_IN', 'SUITABLE_FOR', 'HAS_DOMINANT_SOIL'
    ]
    for rel_type in rel_types:
        result = client.run_query(f"MATCH ()-[r:{rel_type}]->() RETURN count(r) as count")
        stats[f'{rel_type.lower()}_relationships'] = result[0]['count'] if result else 0
    
    # Data density ratio
    if stats['total_nodes'] > 0:
        stats['density_ratio'] = round(stats['total_relationships'] / stats['total_nodes'], 2)
    else:
        stats['density_ratio'] = 0.0
    
    # Average crops per location
    result = client.run_query("""
        MATCH (c:Crop)-[:IN_GROWN]->(l:Location)
        WITH l, count(c) as crop_count
        RETURN avg(crop_count) as avg_crops_per_location
    """)
    stats['avg_crops_per_location'] = round(result[0]['avg_crops_per_location'], 2) if result and result[0]['avg_crops_per_location'] else 0.0
    
    return stats


def verify_data_coverage(stats: Dict[str, Any]) -> Dict[str, Any]:
    """
    Verify if data meets minimum thresholds.
    Expected values based on your implementation:
    - Total Nodes: ~186,045
    - Total Relationships: ~400,000
    """
    
    expected = {
        'total_nodes': 186045,
        'total_relationships': 400000,
        'crop_nodes': 10000,  # Extended crops
        'disease_nodes': 50,
        'pest_nodes': 50,
        'treatment_nodes': 50,
        'scheme_nodes': 20,
        'location_nodes': 100,
        'soil_nodes': 10,
        'season_nodes': 4,
    }
    
    verification = {
        'passed': True,
        'overall_coverage': 0.0,
        'details': []
    }
    
    total_expected = 0
    total_actual = 0
    
    for key, expected_val in expected.items():
        actual_val = stats.get(key, 0)
        coverage = (actual_val / expected_val * 100) if expected_val > 0 else 0
        
        status = '[PASS]' if coverage >= 80 else '[FAIL]'
        if coverage < 80:
            verification['passed'] = False
        
        verification['details'].append({
            'metric': key,
            'expected': expected_val,
            'actual': actual_val,
            'coverage': round(coverage, 2),
            'status': status
        })
        
        total_expected += expected_val
        total_actual += actual_val
    
    verification['overall_coverage'] = round((total_actual / total_expected * 100), 2) if total_expected > 0 else 0
    
    return verification


def print_report(stats: Dict[str, Any], verification: Dict[str, Any]):
    """Print formatted verification report."""
    
    print("\n" + "="*80)
    print("KNOWLEDGE GRAPH DATA VERIFICATION REPORT")
    print("="*80)
    
    print("\n[CURRENT STATISTICS]")
    print(f"  Total Nodes:          {stats['total_nodes']:,}")
    print(f"  Total Relationships:  {stats['total_relationships']:,}")
    print(f"  Data Density Ratio:   {stats['density_ratio']}")
    print(f"  Avg Crops/Location:   {stats['avg_crops_per_location']}")
    
    print("\n[NODE COUNTS BY TYPE]")
    node_labels = ['crop', 'disease', 'pest', 'treatment', 'scheme', 'location', 'soil', 'season']
    for label in node_labels:
        count = stats.get(f'{label}_nodes', 0)
        print(f"  {label.capitalize():12} : {count:,}")
    
    print("\n[RELATIONSHIP COUNTS BY TYPE]")
    rel_types = [
        'in_grown', 'attacked_by', 'treated_by', 'controlled_by',
        'benefits', 'conflicts_with', 'planted_in', 'suitable_for', 'has_dominant_soil'
    ]
    for rel_type in rel_types:
        count = stats.get(f'{rel_type}_relationships', 0)
        print(f"  {rel_type.upper():20} : {count:,}")
    
    print("\n" + "="*80)
    print("DATA COVERAGE VERIFICATION (80% THRESHOLD)")
    print("="*80)
    
    print(f"\n{'Metric':<25} {'Expected':>12} {'Actual':>12} {'Coverage':>10} {'Status':>8}")
    print("-" * 80)
    
    for detail in verification['details']:
        print(f"{detail['metric']:<25} {detail['expected']:>12,} {detail['actual']:>12,} "
              f"{detail['coverage']:>9.1f}% {detail['status']:>8}")
    
    print("-" * 80)
    print(f"{'OVERALL COVERAGE':<25} {'':<12} {'':<12} {verification['overall_coverage']:>9.1f}%")
    
    print("\n" + "="*80)
    if verification['passed']:
        print("[PASS] VERIFICATION PASSED: Data coverage meets 80% threshold")
    else:
        print("[FAIL] VERIFICATION FAILED: Data coverage below 80% threshold")
    print("="*80 + "\n")
    
    return verification['passed']


def main():
    """Main verification routine."""
    try:
        print("\n[CONNECTING] Connecting to Neo4j Knowledge Graph...")
        client = get_neo4j_client()
        
        print("[GATHERING] Gathering statistics...")
        stats = get_kg_statistics(client)
        
        print("[VERIFYING] Verifying data coverage...")
        verification = verify_data_coverage(stats)
        
        passed = print_report(stats, verification)
        
        sys.exit(0 if passed else 1)
        
    except Exception as e:
        print(f"\n[ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
