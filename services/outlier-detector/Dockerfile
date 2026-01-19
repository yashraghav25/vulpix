FROM python:3.9-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY libs /app/libs
COPY services/outlier-detector /app/service

WORKDIR /app/service
RUN echo "fastapi\nuvicorn\npandas\npyarrow\npydantic\nscikit-learn\nnumpy" > requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install -e /app/libs/common

ENV PYTHONPATH=/app

CMD ["uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8008"]
