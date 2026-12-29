#!/usr/bin/env python3
"""
Debug script to test search functionality
"""
import os
import sys
import django

# Add the project root to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from apps.chat_app.services.graph_engine import run_query

def test_search():
    """Test the search functionality with the problematic query"""
    print("Testing search functionality...")
    
    # Test queries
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
            result = run_query(query)
            print(f"Result: {result}")
            
            if result and result.strip():
                print("✓ Search returned results")
            else:
                print("✗ Search returned empty results")
                
        except Exception as e:
            print(f"✗ Error during search: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    test_search()
