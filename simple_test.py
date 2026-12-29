import os
import sys

# Add apps to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps'))

# Set Django settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

import django
django.setup()

# Test URL resolution
try:
    from django.urls import reverse
    url = reverse('auth_page')
    print(f"✅ auth_page URL resolved to: {url}")
except Exception as e:
    print(f"❌ Error resolving auth_page URL: {e}")

# Test view import
try:
    from apps.auth_app.views import auth_page
    print("✅ auth_page view imported successfully")
except Exception as e:
    print(f"❌ Error importing auth_page view: {e}")

# Test URL patterns
try:
    from django.urls import get_resolver
    resolver = get_resolver()
    print("✅ URL patterns loaded")
    
    # Print all URL patterns
    def print_patterns(patterns, prefix=''):
        for pattern in patterns:
            if hasattr(pattern, 'url_patterns'):
                print_patterns(pattern.url_patterns, prefix + str(pattern.pattern))
            else:
                print(f"{prefix}{pattern.pattern} -> {pattern.callback}")
    
    print("All URL patterns:")
    print_patterns(resolver.url_patterns)
    
except Exception as e:
    print(f"❌ Error getting URL patterns: {e}")
