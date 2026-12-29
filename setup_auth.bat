@echo off
REM Quick setup script for Graph RAG Django authentication (Windows)

echo 🔐 Setting up Graph RAG Django Authentication System...

REM Make migrations
echo 📝 Creating database migrations...
python manage.py makemigrations auth_app

REM Apply migrations
echo 💾 Applying migrations to database...
python manage.py migrate

REM Create superuser (optional)
echo.
echo ✅ Setup complete!
echo.
echo 📌 Next steps:
echo 1. Start your Django development server:
echo    python manage.py runserver
echo.
echo 2. Access the auth page at:
echo    http://localhost:8000/auth/
echo.
echo 3. Create admin user (optional):
echo    python manage.py createsuperuser
echo.
echo 4. Access Django admin at:
echo    http://localhost:8000/admin/
echo.
echo 📚 For more information, see apps\auth_app\README.md
