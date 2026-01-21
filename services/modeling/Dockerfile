FROM vulpix/python-genuity-runtime:latest

WORKDIR /app

COPY services/modeling/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY services/modeling/src /app

ENV PYTHONPATH=/app

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8011"]
