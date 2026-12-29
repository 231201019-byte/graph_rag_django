#!/usr/bin/env python3
"""
Test Neo4j connection and check if database has data
"""
import sys
import os

# Add the services path to Python path
services_path = os.path.join(os.path.dirname(__file__), 'apps', 'chat_app', 'services')
sys.path.insert(0, services_path)

try:
    from databases.graph_db import ArchiveGraphSearcher
    
    def test_neo4j():
        print("Testing Neo4j connection...")
        
        searcher = ArchiveGraphSearcher()
        
        # Check if we're using in-memory fallback or real Neo4j
        if searcher._driver is None:
            print("❌ Neo4j connection failed - using in-memory fallback")
            print("This means no archival data is available for search")
            return
        
        print("✅ Neo4j connection successful")
        
        # Try to get some data
        try:
            templates = searcher.get_abstract_relation_templates(limit=10)
            print(f"Found {len(templates)} abstract relation templates")
            
            if templates:
                print("Sample templates:")
                for i, template in enumerate(templates[:3]):
                    print(f"  {i+1}. {template}")
            else:
                print("❌ No abstract relation templates found - database appears empty")
                
        except Exception as e:
            print(f"❌ Error querying database: {e}")
        
        # Test a simple search
        try:
            results = searcher.search_similar_records(["репрессии"], top_k=3, lang='ru')
            print(f"Search results count: {len(results)}")
            
            if results:
                print("Sample search result:")
                print(f"  {results[0]}")
            else:
                print("❌ No search results found")
                
        except Exception as e:
            print(f"❌ Error during search: {e}")
    
    if __name__ == "__main__":
        test_neo4j()
        
except ImportError as e:
    print(f"Import error: {e}")
    print("This suggests dependencies are still missing")
