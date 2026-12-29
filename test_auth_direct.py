import os
import sys

# Setup Django
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

import django
django.setup()

# Test URL resolution
try:
    from django.urls import reverse
    url = reverse('auth_page')
    print(f"✅ Auth page URL resolved to: {url}")
except Exception as e:
    print(f"❌ Error resolving auth_page URL: {e}")

# Test view import
try:
    from apps.auth_app.views import auth_page
    print("✅ Auth page view imported successfully")
except Exception as e:
    print(f"❌ Error importing auth_page view: {e}")

# Test URL patterns
try:
    from django.urls import get_resolver
    resolver = get_resolver()
    print("✅ URL patterns loaded")
    
    # Find auth page pattern
    def find_auth_pattern(patterns, path=''):
        for pattern in patterns:
            if hasattr(pattern, 'url_patterns'):
                result = find_auth_pattern(pattern.url_patterns, path + str(pattern.pattern))
                if result:
                    return result
            elif hasattr(pattern, 'callback') and 'auth_page' in str(pattern.callback):
                return path + str(pattern.pattern)
        return None
    
    auth_pattern = find_auth_pattern(resolver.url_patterns)
    if auth_pattern:
        print(f"✅ Auth page pattern found: {auth_pattern}")
    else:
        print("❌ Auth page pattern not found")
    
except Exception as e:
    print(f"❌ Error getting URL patterns: {e}")

# Test direct view call
try:
    from django.test import RequestFactory
    from apps.auth_app.views import auth_page
    factory = RequestFactory()
    request = factory.get('/auth/')
    response = auth_page(request)
    print(f"✅ Direct view call successful, status: {response.status_code}")
    if hasattr(response, 'content'):
        content = response.content.decode()[:200] if response.content else "No content"
        print(f"✅ Response content preview: {content}")
except Exception as e:
    print(f"❌ Error calling view directly: {e}")
