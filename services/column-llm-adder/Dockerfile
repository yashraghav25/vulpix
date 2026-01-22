FROM vulpix/python-genuity-runtime:latest

WORKDIR /app

COPY services/column-llm-adder/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY libs/common /libs/common
RUN pip install /libs/common

COPY services/column-llm-adder/src /app

ENV PYTHONPATH=/app

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8006"]
