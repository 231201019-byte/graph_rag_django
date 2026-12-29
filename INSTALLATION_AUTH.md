# Installation Guide - Graph RAG Django Authentication

## Quick Start (Recommended)

### Step 1: Run the Setup Script

**On Linux/Mac (WSL):**
```bash
chmod +x setup_auth.sh
./setup_auth.sh
```

**On Windows:**
```cmd
setup_auth.bat
```

### Step 2: Start the Server
```bash
python3 manage.py runserver
```

### Step 3: Access the Auth Page
Open your browser and go to: **http://localhost:8000/auth/**

---

## Manual Setup

If you prefer to set up manually, follow these steps:

### 1. Install Required Dependencies
```bash
pip install djangorestframework
```

These should already be installed:
- Django 6.0.4+
- djangorestframework (for token authentication)

### 2. Create Database Migrations
```bash
python3 manage.py makemigrations auth_app
```

### 3. Apply Migrations
```bash
python3 manage.py migrate
```

### 4. Create Admin User (Optional but Recommended)
```bash
python3 manage.py createsuperuser
```
Follow the prompts to create an admin account.

### 5. Start Development Server
```bash
python3 manage.py runserver
```

---

## What Was Added

### New Files Created:
```
apps/auth_app/
├── __init__.py
├── admin.py              # Django admin configuration
├── apps.py               # App configuration
├── models.py             # OTPVerification model
├── views.py              # Authentication views
├── urls.py               # URL routing
├── tests.py              # Test cases
├── README.md             # API documentation
├── migrations/
│   ├── __init__.py
│   └── 0001_initial.py   # Initial database migration
└── templates/
    └── auth_page.html    # Beautiful login/signup page
```

### Modified Files:
- `core/settings.py` - Added auth_app and rest_framework to INSTALLED_APPS
- `core/urls.py` - Added auth URL routing

---

## Testing the Authentication

### 1. Sign Up Flow
1. Go to http://localhost:8000/auth/
2. Click "SIGN UP"
3. Enter: username, email, password
4. Click "Send code"
5. OTP will be displayed on screen (dev mode)
6. Enter the 6-digit code
7. Click "Verify code"
8. You'll see the success message

### 2. Sign In Flow
1. Go to http://localhost:8000/auth/
2. Stay on "Sign In" tab
3. Enter your username and password
4. Click "Sign In"
5. You'll be redirected to Streamlit (or get an error if port 8501 is not running)

### 3. Test API Endpoints with cURL

**Register:**
```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"testuser","email":"test@example.com","password":"TestPass123"}'
```

**Verify OTP:**
```bash
curl -X POST http://localhost:8000/auth/verify-otp \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","code":"123456"}'
```

**Login:**
```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"testuser","password":"TestPass123"}'
```

**Check Current User:**
```bash
curl -X GET http://localhost:8000/auth/current-role \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"
```

---

## Email Configuration

### For Development (Default)
OTP codes are returned in API responses for testing. No email setup needed.

### For Production (Gmail)
Add to `core/settings.py`:

```python
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'your-email@gmail.com'
EMAIL_HOST_PASSWORD = 'your-16-char-app-password'  # Use app password, not regular password
EMAIL_FROM = 'noreply@lawrag.com'
```

**Note:** For Gmail, use an [App Password](https://support.google.com/accounts/answer/185833), not your regular password.

---

## Admin Dashboard

Access the Django admin panel:
- URL: **http://localhost:8000/admin/**
- Username: (use the superuser you created)
- Password: (your superuser password)

### In the Admin Panel:
- View and manage users
- View OTP verification records
- Manage authentication tokens
- Create additional users

---

## Troubleshooting

### Seeing `{"detail":"Not Found"}` at `/auth/`
- Бул көбүнчө **Django эмес, FastAPI** же башка API сервер `localhost:8000` портунда иштеп жатканын билдирет.
- Чечим: Django’ни `python3 manage.py runserver 8000` менен 8000’де иштетип, ал эми FastAPI’ни `python3 apps/chat_app/services/run_api.py --port 8001` кылып башка портко чыгарыңыз.

### Error: "auth_app not found"
- Make sure `apps.auth_app` is in `INSTALLED_APPS` in settings.py
- Run `python manage.py makemigrations auth_app`

### Error: "No migrations found"
- Run: `python manage.py makemigrations auth_app`
- Then: `python manage.py migrate`

### Error: "OTP expired"
- OTP codes expire after 15 minutes
- Click "Resend code" to get a new code

### Email not sending
- For development: OTP is shown in the API response (dev mode)
- For production: Configure SMTP settings (see Email Configuration above)

### Reset Database
```bash
rm db.sqlite3
python manage.py migrate
python manage.py createsuperuser
```

---

## Next Steps

1. **Integrate with Frontend:**
   - Use the token from `/auth/login` in your Streamlit app
   - Pass token as query parameter: `?token=YOUR_TOKEN`

2. **Protect Your APIs:**
   - Use `@require_http_methods` decorator
   - Validate tokens in your views

3. **Customize:**
   - Edit `auth_page.html` to change branding
   - Modify email templates
   - Adjust OTP expiry time in `models.py`

---

For more details, see `apps/auth_app/README.md`
