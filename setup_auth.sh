#!/bin/bash
# Quick setup script for Graph RAG Django authentication

echo "🔐 Setting up Graph RAG Django Authentication System..."

# Make migrations
echo "📝 Creating database migrations..."
python3 manage.py makemigrations auth_app

# Apply migrations
echo "💾 Applying migrations to database..."
python3 manage.py migrate

# Create superuser (optional)
echo ""
echo "✅ Setup complete!"
echo ""
echo "📌 Next steps:"
echo "1. Start your Django development server:"
echo "   python3 manage.py runserver"
echo ""
echo "2. Access the auth page at:"
echo "   http://localhost:8000/auth/"
echo ""
echo "3. Create admin user (optional):"
echo "   python manage.py createsuperuser"
echo ""
echo "4. Access Django admin at:"
echo "   http://localhost:8000/admin/"
echo ""
echo "📚 For more information, see apps/auth_app/README.md"
