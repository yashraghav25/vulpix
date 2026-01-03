FROM python:3.9-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy shared libraries
COPY libs /app/libs

# Copy service code
COPY services/profile-service /app/service

# Install dependencies
WORKDIR /app/service
RUN pip install --no-cache-dir -r requirements.txt
# Install libs
RUN pip install -e /app/libs/common

# Set python path
ENV PYTHONPATH=/app

CMD ["uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8002"]
