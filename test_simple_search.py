#!/usr/bin/env python3
"""
Simple test to check if the search service is working
"""
import sys
import os

# Add the project path to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

try:
    from apps.chat_app.services.searchers.search import ArchiveGPTSearch
    
    def test_search():
        print("Testing ArchiveGPTSearch...")
        
        searcher = ArchiveGPTSearch()
        
        test_queries = [
            "кто был репрессирован в 1938-году",
            "репрессии 1938", 
            "арест 1938",
            "1938 год"
        ]
        
        for query in test_queries:
            print(f"\nTesting query: {query}")
            try:
                # Test direct search method
                results = searcher._search_graph_results_direct(query, lang='ru')
                print(f"Direct search results count: {len(results)}")
                
                if results:
                    print("Sample result:")
                    print(results[0])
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
    print("Trying to check what's available...")
    
    # Check what's in the services directory
    services_path = os.path.join(os.path.dirname(__file__), 'apps', 'chat_app', 'services')
    if os.path.exists(services_path):
        print(f"Services directory exists: {services_path}")
        for item in os.listdir(services_path):
            print(f"  - {item}")
    else:
        print(f"Services directory not found: {services_path}")
