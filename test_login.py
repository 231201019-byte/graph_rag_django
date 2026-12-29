import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from django.test import Client
from django.contrib.auth.models import User
from rest_framework.authtoken.models import Token

def test_login():
    client = Client()
    
    # Create test user
    user, created = User.objects.get_or_create(username='testuser', defaults={'email': 'test@example.com'})
    if created:
        user.set_password('testpass123')
        user.save()
        print("✅ Test user created")
    else:
        print("✅ Test user exists")
    
    # Test login endpoint
    print("Testing login endpoint...")
    response = client.post('/auth/login', 
        {'username': 'testuser', 'password': 'testpass123'},
        content_type='application/json'
    )
    
    print(f"Status code: {response.status_code}")
    print(f"Response content: {response.content.decode()}")
    
    if response.status_code == 200:
        data = response.json()
        if 'access_token' in data:
            print("✅ Login successful!")
            print(f"Token: {data['access_token']}")
        else:
            print("❌ Login failed - no token in response")
    else:
        print("❌ Login failed")

if __name__ == "__main__":
    test_login()
