FROM vulpix/python-genuity-runtime:latest

WORKDIR /app

COPY libs /app/libs

COPY services/orchestrator/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt


RUN pip install -e /app/libs/common

COPY services/orchestrator/src /app/src

ENV PYTHONPATH=/app

CMD ["python", "-m", "uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
