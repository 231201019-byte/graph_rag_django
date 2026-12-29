# Authentication System for Graph RAG Django

## Overview
The `auth_app` provides complete user authentication with email-based OTP verification for the Graph RAG Django project.

## Features
- User registration with email verification
- OTP (One-Time Password) verification
- User login with token generation
- Token-based authentication for API endpoints
- Beautiful, responsive auth UI with sign-in/sign-up panels

## Setup

### 1. Install Dependencies
Make sure you have `djangorestframework` installed:
```bash
pip install djangorestframework
```

### 2. Run Migrations
```bash
python manage.py makemigrations
python manage.py migrate
```

### 3. Email Configuration (Optional)
To enable email sending, add to your `settings.py`:
```python
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'your-email@gmail.com'
EMAIL_HOST_PASSWORD = 'your-app-password'
EMAIL_FROM = 'noreply@lawrag.com'
```

**Note:** For development, OTP codes are returned in the API response for testing.

## API Endpoints

### 1. Authentication Page
```
GET /auth/
```
Serves the login/signup page.

### 2. Register
```
POST /auth/register
Content-Type: application/json

{
  "username": "john_doe",
  "email": "john@example.com",
  "password": "SecurePass123"
}
```

**Response:**
```json
{
  "detail": "Registration successful. Check your email for OTP.",
  "otp_code": "123456"  // Only in dev mode
}
```

### 3. Verify OTP
```
POST /auth/verify-otp
Content-Type: application/json

{
  "email": "john@example.com",
  "code": "123456"
}
```

**Response:**
```json
{
  "detail": "Email verified successfully!",
  "user_id": 1,
  "username": "john_doe",
  "access_token": "abc123token..."
}
```

### 4. Resend OTP
```
POST /auth/resend-otp
Content-Type: application/json

{
  "email": "john@example.com"
}
```

### 5. Login
```
POST /auth/login
Content-Type: application/json

{
  "username": "john_doe",
  "password": "SecurePass123"
}
```

**Response:**
```json
{
  "access_token": "abc123token...",
  "user_id": 1,
  "username": "john_doe",
  "email": "john@example.com"
}
```

### 6. Get Current User
```
GET /auth/current-role
Authorization: Bearer abc123token...
```

**Response:**
```json
{
  "user_id": 1,
  "username": "john_doe",
  "email": "john@example.com",
  "is_staff": false,
  "is_active": true
}
```

## Using Tokens in Other Endpoints

Add the token to your API requests:
```javascript
const token = localStorage.getItem('law_token');
fetch('/api/endpoint', {
  headers: {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json'
  }
})
```

## Frontend Integration

The auth page automatically redirects to Streamlit after login:
```
${PROTOCOL}//${HOSTNAME}:8501/?token=${token}
```

## Security Notes
- OTP expires after 15 minutes
- Passwords must be at least 6 characters
- Token-based authentication using Django REST Framework
- CSRF protection enabled for form submissions

## Admin Interface
Access the Django admin at `/admin/` to manage:
- Users
- OTP verification records
- Authentication tokens

---
Created for Graph RAG Django Authentication System
