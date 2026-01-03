FROM python:3.9-slim

WORKDIR /app

# Install system dependencies for matplotlib
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1-mesa-glx \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy local libs if needed (assuming genuity is installed or mocked)
# In this environment, we assume 'genuity' is available or installed via pip/wheel
# For now, we'll assume it's in the python path or requirements handles it. 
# If 'genuity' is a local lib, we might need to copy it. 
# For this task, we assume standard pip installable or pre-installed in base if custom.

COPY src/ src/

CMD ["uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8010"]
