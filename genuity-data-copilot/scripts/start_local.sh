#!/bin/bash
# Start local development environment

echo "Starting local environment..."

# Start infrastructure
docker-compose up -d postgres minio redis

# Start services (optional, or rely on docker-compose for everything)
# docker-compose up -d orchestrator ingestion ...

echo "Local environment started."
