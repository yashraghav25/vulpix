FROM python:3.11-slim

ENV PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential gcc g++ \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/genuity

COPY requirements-runtime.txt .

RUN pip install \
    --no-cache-dir \
    --timeout 300 \
    --retries 10 \
    -r requirements-runtime.txt

RUN pip install --no-cache-dir --no-deps genuity==1.0.0

RUN python - <<EOF
import torch, numpy, pandas, genuity
print("OK → torch:", torch.__version__, "numpy:", numpy.__version__)
EOF
