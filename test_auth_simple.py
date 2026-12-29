import requests
import json

def test_auth_endpoints():
    base_url = "http://localhost:8000/auth/"
    
    print("Testing authentication endpoints...")
    
    # Test 1: Try to access auth page
    try:
        response = requests.get(base_url, timeout=5)
        print(f"✅ Auth page status: {response.status_code}")
        if response.status_code == 200:
            print("✅ Auth page is accessible!")
            print(f"Content type: {response.headers.get('content-type', 'Unknown')}")
        else:
            print(f"❌ Auth page failed: {response.text[:200]}")
    except Exception as e:
        print(f"❌ Auth page request failed: {e}")
    
    # Test 2: Try login endpoint
    try:
        login_data = {"username": "test", "password": "test"}
        response = requests.post(base_url + "login", json=login_data, timeout=5)
        print(f"✅ Login endpoint status: {response.status_code}")
        print(f"Login response: {response.text[:200]}")
    except Exception as e:
        print(f"❌ Login endpoint request failed: {e}")
    
    # Test 3: Try register endpoint
    try:
        register_data = {"username": "testuser", "email": "test@example.com", "password": "testpass123"}
        response = requests.post(base_url + "register", json=register_data, timeout=5)
        print(f"✅ Register endpoint status: {response.status_code}")
        print(f"Register response: {response.text[:200]}")
    except Exception as e:
        print(f"❌ Register endpoint request failed: {e}")

if __name__ == "__main__":
    test_auth_endpoints()
