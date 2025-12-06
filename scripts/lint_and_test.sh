#!/bin/bash
# Run linting and tests

echo "Running linting..."
poetry run black .
poetry run isort .
poetry run mypy .

echo "Running tests..."
poetry run pytest
