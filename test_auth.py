#!/usr/bin/env python
import os
import sys
import django

# Setup Django
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE_DIR, 'apps'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

# Test URL resolution
from django.urls import reverse
from django.test import Client

try:
    # Test reverse URL lookup
    url = reverse('auth_page')
    print(f"✅ auth_page URL resolved to: {url}")
    
    # Test client request
    client = Client()
    response = client.get('/auth/')
    print(f"✅ Response status: {response.status_code}")
    print(f"✅ Response content type: {response.get('Content-Type', 'Unknown')}")
    
    if response.status_code == 200:
        print("✅ Authentication page is working!")
    else:
        print(f"❌ Authentication page failed with status: {response.status_code}")
        print(f"Response content: {response.content[:200]}")
        
except Exception as e:
    print(f"❌ Error testing auth_page: {e}")
    import traceback
    traceback.print_exc()
