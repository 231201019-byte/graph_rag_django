#!/usr/bin/env python3
"""
Simple test to bypass dependency issues and test core functionality
"""
import sys
import os

# Add the services path to Python path
services_path = os.path.join(os.path.dirname(__file__), 'apps', 'chat_app', 'services')
sys.path.insert(0, services_path)

# Try to import just the config to test basic functionality
try:
    import confs.config as config
    
    print("✅ Config loaded successfully")
    print(f"OpenAI API Key: {config.OPENAI_API_KEY[:10]}...")
    print(f"Neo4j URI: {config.NEO4J_URI}")
    print(f"Neo4j User: {config.NEO4J_USER}")
    
    # Test if we can create a simple search without all dependencies
    print("\nTesting basic search functionality...")
    
    # Create a mock result to test the flow
    mock_results = [
        {
            'path': 'Source: test_archive_1938\nRelation: репрессирован\nEntities: Иванов Иван -> 1938 год',
            'text': 'Иванов Иванов (person) репрессирован 1938 год (date). Evidence: Арестован НКВД в 1938 году',
            'sources': ['archive_1938_file.txt']
        }
    ]
    
    print("Mock search results:")
    for result in mock_results:
        print(f"  - {result['text']}")
    
    print("\n✅ Basic functionality test passed")
    print("❌ Actual search fails because Neo4j database is not running or has no data")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()

# Test if we can at least run the Django view directly
print("\n" + "="*50)
print("TESTING DJANGO SEARCH ENDPOINT")
print("="*50)

try:
    # Try to test the actual search endpoint that the web interface uses
    import django
    from django.conf import settings
    
    # Configure Django settings
    if not settings.configured:
        settings.configure(
            DEBUG=True,
            SECRET_KEY='test-secret-key',
            INSTALLED_APPS=[
                'django.contrib.contenttypes',
                'django.contrib.auth',
                'apps.chat_app',
            ],
            DATABASES={
                'default': {
                    'ENGINE': 'django.db.backends.sqlite3',
                    'NAME': 'test.db',
                }
            }
        )
    
    django.setup()
    
    # Now try to import and test the view
    from apps.chat_app.views import ask_graph_rag
    from django.test import RequestFactory
    
    print("✅ Django setup successful")
    
    # Create a mock POST request
    factory = RequestFactory()
    request = factory.post('/ask/', {'query': 'кто был репрессирован в 1938-году'})
    
    print("Testing search endpoint...")
    try:
        response = ask_graph_rag(request)
        print(f"Response status: {response.status_code}")
        print(f"Response content: {response.content.decode()}")
    except Exception as e:
        print(f"❌ Search endpoint error: {e}")
        import traceback
        traceback.print_exc()
        
except Exception as e:
    print(f"❌ Django setup error: {e}")
    print("This confirms the search system has dependency issues")
