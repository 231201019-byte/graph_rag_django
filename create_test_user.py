import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from django.contrib.auth.models import User

def create_test_user():
    try:
        # Create or get test user
        user, created = User.objects.get_or_create(
            username='testuser',
            defaults={
                'email': 'test@example.com',
                'password': 'testpass123'
            }
        )
        
        if created:
            user.set_password('testpass123')
            user.save()
            print("✅ Test user created successfully")
            print("Username: testuser")
            print("Password: testpass123")
        else:
            print("✅ Test user already exists")
            print("Username: testuser")
            print("Password: testpass123")
            
        # Test authentication
        from django.contrib.auth import authenticate
        auth_user = authenticate(username='testuser', password='testpass123')
        if auth_user:
            print("✅ Authentication test passed")
        else:
            print("❌ Authentication test failed")
            
    except Exception as e:
        print(f"❌ Error creating test user: {e}")

if __name__ == "__main__":
    create_test_user()
