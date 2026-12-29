#!/usr/bin/env python3
"""
Final test of the search functionality
"""
import sys
import os

# Add the services path to Python path
services_path = os.path.join(os.path.dirname(__file__), 'apps', 'chat_app', 'services')
sys.path.insert(0, services_path)

def test_search():
    """Test the fixed search functionality"""
    try:
        from graph_engine import run_query
        
        print("🔍 Testing fixed search functionality...")
        print("=" * 50)
        
        # Test the exact query from the web interface
        query = "кто был репрессирован в 1938-году"
        print(f"Query: {query}")
        print("-" * 50)
        
        result = run_query(query)
        print("Result:")
        print(result)
        print("-" * 50)
        
        # Check if we got results
        if "Найденные архивные связи" in result:
            print("✅ SUCCESS: Search returned results!")
            print("The web interface should now show archival data instead of 'Ничего не найдено'")
        elif "Ничего не найдено" in result:
            print("❌ FAILED: Search still returns 'Ничего не найдено'")
        else:
            print("⚠️  UNCLEAR: Search returned unexpected result")
            
        # Test a few more queries
        test_queries = [
            "репрессии 1938",
            "арест 1938",
            "петров сергей"
        ]
        
        print("\n" + "=" * 50)
        print("Testing additional queries...")
        
        for test_query in test_queries:
            print(f"\nQuery: {test_query}")
            test_result = run_query(test_query)
            
            if "Найденные архивные связи" in test_result:
                print("✅ Found results")
            else:
                print("❌ No results")
                
    except Exception as e:
        print(f"❌ Error testing search: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_search()
