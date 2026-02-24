FROM vulpix/python-genuity-runtime:latest

WORKDIR /app

# Install docker-cli so we can use docker commands if needed
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    docker.io \
    && rm -rf /var/lib/apt/lists/*

COPY libs /app/libs

COPY services/codebox/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

RUN pip install -e /app/libs/common

COPY services/codebox/src /app/src

ENV PYTHONPATH=/app

CMD ["python", "-m", "uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8019"]
