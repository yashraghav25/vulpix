FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY src/ /app/src/

# Set Python path
ENV PYTHONPATH=/app

EXPOSE 8008

CMD ["uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8008"]
CMD ["uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8008"]
