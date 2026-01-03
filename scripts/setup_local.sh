#!/bin/bash
# Quick setup script for local development

echo "🚀 Genuity Data Copilot - Local Setup"
echo "======================================"

# Check if .env exists
if [ ! -f .env ]; then
    echo "📋 Creating .env file from template..."
    cp .env.example .env
    echo "⚠️  Please edit .env and add your GENUITY_LICENSE_KEY!"
    echo ""
fi

# Create data directory
echo "📁 Creating local data directory..."
mkdir -p data/datasets data/generators data/models data/visualizations
echo "✅ Created ./data/ with subdirectories"
echo ""

# Install common library
echo "📦 Installing common library..."
cd libs/common
pip install -e . > /dev/null 2>&1
cd ../..
echo "✅ Common library installed"
echo ""

# Install genuity (if not installed)
if ! python -c "import genuity" 2>/dev/null; then
    echo "⚠️  Genuity library not found!"
    echo "Please install: pip install genuity"
    echo ""
else
    echo "✅ Genuity library found"
    echo ""
fi

echo "🎉 Setup complete!"
echo ""
echo "Next steps:"
echo "1. Edit .env and set GENUITY_LICENSE_KEY"
echo "2. Choose a service to run:"
echo "   cd services/ingestion"
echo "   pip install -r requirements.txt"
echo "   uvicorn src.app.main:app --port 8001 --reload"
echo ""
echo "3. Open http://localhost:8001/docs to test!"
