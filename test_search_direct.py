#!/usr/bin/env python3
"""
Direct test of search functionality without Django
"""
import sys
import os

# Add the services path to Python path
services_path = os.path.join(os.path.dirname(__file__), 'apps', 'chat_app', 'services')
sys.path.insert(0, services_path)

try:
    from searchers.search import ArchiveGPTSearch
    
    def test_search():
        print("Testing ArchiveGPTSearch directly...")
        
        searcher = ArchiveGPTSearch()
        
        test_queries = [
            "кто был репрессирован в 1938-году",
            "репрессии 1938", 
            "арест 1938",
            "1938 год",
            "репрессированный"
        ]
        
        for query in test_queries:
            print(f"\n{'='*50}")
            print(f"Testing query: {query}")
            print(f"{'='*50}")
            
            try:
                # Test direct search method
                results = searcher._search_graph_results_direct(query, lang='ru')
                print(f"Direct search results count: {len(results)}")
                
                if results:
                    print("Sample results:")
                    for i, result in enumerate(results[:3]):
                        print(f"  {i+1}. {result.get('text', 'No text')}")
                        print(f"     Source: {result.get('path', 'No source')}")
                else:
                    print("No results found")
                    
            except Exception as e:
                print(f"Error: {e}")
                import traceback
                traceback.print_exc()
    
    if __name__ == "__main__":
        test_search()
        
except ImportError as e:
    print(f"Import error: {e}")
    
    # Try to check what modules are available
    print("\nChecking available modules...")
    searchers_path = os.path.join(services_path, 'searchers')
    if os.path.exists(searchers_path):
        print(f"Searchers directory: {searchers_path}")
        for item in os.listdir(searchers_path):
            print(f"  - {item}")
            if item.endswith('.py'):
                module_path = os.path.join(searchers_path, item)
                print(f"    Full path: {module_path}")
    
    # Check if we can import individual components
    try:
        from databases import graph_db
        print("✓ Successfully imported graph_db")
    except ImportError as e2:
        print(f"✗ Failed to import graph_db: {e2}")
    
    try:
        from aitools import llm
        print("✓ Successfully imported llm")
    except ImportError as e2:
        print(f"✗ Failed to import llm: {e2}")
