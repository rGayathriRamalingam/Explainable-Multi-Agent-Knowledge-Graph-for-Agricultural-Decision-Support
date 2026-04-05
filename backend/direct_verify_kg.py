"""
Direct Neo4j AuraDB Verification
Connects directly to Neo4j and verifies actual data presence.
"""

from neo4j import GraphDatabase
import sys


# Direct credentials from .env
NEO4J_URI = "neo4j+s://0477a136.databases.neo4j.io"
NEO4J_USERNAME = "neo4j"
NEO4J_PASSWORD = "LOLU94iR6AMQAswsMNBZu2C5-AILA5T7gN55smvX4LA"
NEO4J_DATABASE = "neo4j"


def verify_connection():
    """Verify direct connection to Neo4j AuraDB."""
    
    print("\n" + "="*80)
    print("DIRECT NEO4J AURADB VERIFICATION")
    print("="*80)
    
    print(f"\n[CONNECTION INFO]")
    print(f"  URI:      {NEO4J_URI}")
    print(f"  Username: {NEO4J_USERNAME}")
    print(f"  Database: {NEO4J_DATABASE}")
    
    try:
        print("\n[CONNECTING] Attempting connection to AuraDB...")
        driver = GraphDatabase.driver(
            NEO4J_URI,
            auth=(NEO4J_USERNAME, NEO4J_PASSWORD)
        )
        
        # Verify connection
        driver.verify_connectivity()
        print("[SUCCESS] Connection established!")
        
        with driver.session(database=NEO4J_DATABASE) as session:
            
            # Check total nodes
            print("\n[QUERY 1] Counting total nodes...")
            result = session.run("MATCH (n) RETURN count(n) as total")
            total_nodes = result.single()["total"]
            print(f"  Total Nodes: {total_nodes:,}")
            
            # Check total relationships
            print("\n[QUERY 2] Counting total relationships...")
            result = session.run("MATCH ()-[r]->() RETURN count(r) as total")
            total_rels = result.single()["total"]
            print(f"  Total Relationships: {total_rels:,}")
            
            # Check node labels
            print("\n[QUERY 3] Checking node labels...")
            result = session.run("CALL db.labels()")
            labels = [record["label"] for record in result]
            print(f"  Labels found: {labels}")
            
            # Count by label
            print("\n[QUERY 4] Counting nodes by label...")
            for label in labels:
                result = session.run(f"MATCH (n:{label}) RETURN count(n) as count")
                count = result.single()["count"]
                print(f"  {label:15} : {count:,}")
            
            # Check relationship types
            print("\n[QUERY 5] Checking relationship types...")
            result = session.run("CALL db.relationshipTypes()")
            rel_types = [record["relationshipType"] for record in result]
            print(f"  Relationship types found: {rel_types}")
            
            # Count by relationship type
            print("\n[QUERY 6] Counting relationships by type...")
            for rel_type in rel_types:
                result = session.run(f"MATCH ()-[r:{rel_type}]->() RETURN count(r) as count")
                count = result.single()["count"]
                print(f"  {rel_type:20} : {count:,}")
            
            # Sample queries
            print("\n[QUERY 7] Sample data check...")
            
            # Check if Crop nodes exist
            result = session.run("MATCH (c:Crop) RETURN c.name as name LIMIT 5")
            crops = [record["name"] for record in result]
            print(f"  Sample Crops: {crops}")
            
            # Check if relationships exist
            result = session.run("MATCH (c:Crop)-[r:IN_GROWN]->(l:Location) RETURN c.name, l.location_name LIMIT 3")
            rels = [(record["c.name"], record["l.location_name"]) for record in result]
            print(f"  Sample Crop->Location relationships: {rels}")
            
            print("\n" + "="*80)
            
            if total_nodes == 0:
                print("[CRITICAL] DATABASE IS EMPTY!")
                print("The database has 0 nodes. You need to run the ingestion script:")
                print("  python backend/kg_generate_and_ingest.py")
                print("="*80 + "\n")
                return False
            elif total_nodes < 100000:
                print(f"[WARNING] Database has only {total_nodes:,} nodes (expected ~186,045)")
                print("Data may be partially loaded or using a different dataset.")
                print("="*80 + "\n")
                return False
            else:
                print(f"[SUCCESS] Database is properly loaded with {total_nodes:,} nodes!")
                print("="*80 + "\n")
                return True
        
        driver.close()
        
    except Exception as e:
        print(f"\n[ERROR] Connection or query failed!")
        print(f"  Error: {str(e)}")
        print("\n" + "="*80 + "\n")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = verify_connection()
    sys.exit(0 if success else 1)
