#!/bin/bash
# Setup script for SonicCert Coach

set -e

echo "🚀 Setting up SonicCert Coach..."
echo ""

# Make all scripts executable
echo "🔧 Making scripts executable..."
chmod +x scripts/*.sh

# Install dependencies with uv (system-wide or in mise-managed environment)
echo "📥 Installing dependencies with uv..."
uv pip install --system -r requirements.txt

echo ""
echo "✅ Setup complete!"
echo ""
echo "📝 Next steps:"
echo "1. Configure AWS: ./scripts/aws-setup.sh"
echo "2. Test application: python src/main.py"
echo "3. Run tests: python -m pytest tests/"
