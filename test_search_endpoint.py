#!/usr/bin/env python3
"""
Test the search API endpoint directly
"""
import sys
import os
import json

# Add the project path to Python path
sys.path.append(os.path.dirname(__file__))

def test_search_endpoint():
    """Test the search endpoint that the web interface uses"""
    try:
        # Import the view function directly
        from apps.chat_app.views import ask_graph_rag
        
        # Create a mock request
        class MockRequest:
            def __init__(self, method='POST', data=None):
                self.method = method
                self.POST = data or {}
                self.body = json.dumps(data).encode() if data else b''
        
        print("🔍 Testing search API endpoint...")
        print("=" * 50)
        
        # Test the exact query from the web interface
        query = "кто был репрессирован в 1938-году"
        print(f"Query: {query}")
        print("-" * 50)
        
        request = MockRequest('POST', {'query': query})
        
        try:
            response = ask_graph_rag(request)
            
            # Parse the JSON response
            response_data = json.loads(response.content.decode())
            
            print(f"Status: {response_data.get('status')}")
            print(f"Answer: {response_data.get('answer', '')}")
            
            if response_data.get('status') == 'success':
                answer = response_data.get('answer', '')
                if 'Найденные архивные связи' in answer:
                    print("✅ SUCCESS: Search endpoint returned results!")
                    print("The web interface should now show archival data")
                else:
                    print("⚠️  Search endpoint returned success but no archival data")
            else:
                print(f"❌ FAILED: Search endpoint returned error: {response_data.get('message')}")
                
        except Exception as e:
            print(f"❌ Error calling search endpoint: {e}")
            import traceback
            traceback.print_exc()
            
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Testing the search function directly instead...")
        
        # Fallback to direct function test
        services_path = os.path.join(os.path.dirname(__file__), 'apps', 'chat_app', 'services')
        sys.path.insert(0, services_path)
        
        try:
            from graph_engine import run_query
            
            query = "кто был репрессирован в 1938-году"
            result = run_query(query)
            
            print(f"Direct search result: {result}")
            
            if 'Найденные архивные связи' in result:
                print("✅ SUCCESS: Direct search works!")
            else:
                print("❌ FAILED: Direct search also failed")
                
        except Exception as e2:
            print(f"❌ Direct search also failed: {e2}")

if __name__ == "__main__":
    test_search_endpoint()
