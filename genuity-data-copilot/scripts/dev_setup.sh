#!/bin/bash
# Setup development environment

echo "Setting up development environment..."

# Check for Python
if ! command -v python3 &> /dev/null; then
    echo "Python 3 could not be found"
    exit 1
fi

# Check for Docker
if ! command -v docker &> /dev/null; then
    echo "Docker could not be found"
    exit 1
fi

# Install poetry
if ! command -v poetry &> /dev/null; then
    echo "Installing Poetry..."
    curl -sSL https://install.python-poetry.org | python3 -
fi

# Install dependencies
echo "Installing dependencies..."
poetry install

# Setup pre-commit hooks
# pre-commit install

echo "Setup complete!"
