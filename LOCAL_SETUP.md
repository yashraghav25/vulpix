# Genuity Data Copilot - Local Development Setup

This guide helps you run the entire platform on your local machine without needing MinIO/S3 or PostgreSQL.

## Quick Start

### 1. Install Requirements

```bash
# Install genuity library (you need the license key)
pip install genuity

# Install common lib
cd libs/common
pip install -e .
cd ../..

# Install service dependencies (example for ingestion)
cd services/ingestion
pip install -r requirements.txt
cd ../..
```

### 2. Configure Environment

```bash
# Copy example env file
cp .env.example .env

# Edit .env and set:
# - GENUITY_LICENSE_KEY=your_actual_license_key
# - OPENAI_API_KEY=sk-your-key (for future LLM services)
# - STORAGE_TYPE=local  (this is KEY for local development!)
```

**Important**: Make sure `STORAGE_TYPE=local` in your `.env` file!

### 3. Run a Service

```bash
# Example: Run Ingestion Service
cd services/ingestion
python -m src.app.main

# Or use uvicorn directly
uvicorn src.app.main:app --host 0.0.0.0 --port 8001 --reload
```

The service will:
- Activate your genuity license
- Create `./data/` directory for local storage
- Run on http://localhost:8001

### 4. Test the Service

Open http://localhost:8001/docs to see the interactive API documentation (Swagger UI).

## Local Storage Structure

When running locally, all data is stored in `./data/`:

```
./data/
├── datasets/
│   └── {dataset_id}/
│       ├── data.parquet           # Dataset
│       └── preprocessor.joblib    # Fitted preprocessor
├── generators/
│   └── {generator_id}/
│       ├── model.pth              # Trained model
│       └── metadata.json          # Training config
├── models/
│   └── {model_id}/
│       ├── model.pkl              # Sklearn model
│       └── metadata.json          # Metrics
└── visualizations/
    └── {viz_id}/
        └── chart.png              # Generated chart
```

## Running Multiple Services

Open separate terminal windows:

```bash
# Terminal 1: Ingestion
cd services/ingestion
uvicorn src.app.main:app --port 8001 --reload

# Terminal 2: Profile
cd services/profile-service
uvicorn src.app.main:app --port 8002 --reload

# Terminal 3: Generator
cd services/generator
uvicorn src.app.main:app --port 8003 --reload
```

## Example Workflow (Local)

### 1. Upload Dataset

```bash
curl -X POST "http://localhost:8001/v1/upload" \
  -F "file=@your_data.csv" \
  -F "name=My Dataset"
```

Response:
```json
{
  "dataset_id": "abc123...",
  "name": "My Dataset",
  "row_count": 1000,
  "columns": [...]
}
```

### 2. Profile Dataset

```bash
curl -X POST "http://localhost:8002/v1/profile" \
  -H "Content-Type: application/json" \
  -d '{"dataset_id": "abc123..."}'
```

### 3. Train Generator

```bash
curl -X POST "http://localhost:8003/v1/train" \
  -H "Content-Type: application/json" \
  -d '{
    "dataset_id": "abc123...",
    "model_type": "ctgan",
    "config": {
      "epochs": 100
    }
  }'
```

### 4. Generate Synthetic Data

```bash
curl -X POST "http://localhost:8003/v1/generate" \
  -H "Content-Type: application/json" \
  -d '{
    "generator_id": "gen_...",
    "n_samples": 1000
  }'
```

## Service Ports

| Service | Port | Endpoint |
|---------|------|----------|
| Ingestion | 8001 | http://localhost:8001/docs |
| Profile | 8002 | http://localhost:8002/docs |
| Generator | 8003 | http://localhost:8003/docs |
| Privacy | 8004 | http://localhost:8004/docs |
| Imputer | 8005 | http://localhost:8005/docs |
| Outlier | 8006 | http://localhost:8006/docs |
| Balancing | 8007 | http://localhost:8007/docs |
| Row Extension | 8008 | http://localhost:8008/docs |
| Modeling | 8009 | http://localhost:8009/docs |
| Visualization | 8010 | http://localhost:8010/docs |

## Troubleshooting

### License Activation Failed
- Check your `.env` file has correct `GENUITY_LICENSE_KEY`
- Make sure genuity library is installed: `pip list | grep genuity`

### Module Not Found: common.storage
- Install common lib: `cd libs/common && pip install -e . && cd ../..`

### Permission Denied on ./data/
- Create directory manually: `mkdir -p data/datasets data/generators data/models data/visualizations`

### Service Won't Start
- Check if port is already in use: `netstat -ano | findstr :8001`
- Use different port: `uvicorn src.app.main:app --port 8011`

## Switching to S3 Later

When you're ready to use S3/MinIO:

1. Update `.env`:
```bash
STORAGE_TYPE=s3
S3_ENDPOINT_URL=http://localhost:9000
S3_BUCKET=genuity-data
```

2.  Start MinIO:
```bash
docker run -p 9000:9000 -p 9001:9001 \
  minio/minio server /data --console-address ":9001"
```

3. Restart services - they'll automatically use S3!

## Development Tips

### Auto-reload
Use `--reload` flag for automatic code reloading during development:
```bash
uvicorn src.app.main:app --port 8001 --reload
```

### Debug Mode
Set in `.env`:
```bash
DEBUG=true
LOG_LEVEL=DEBUG
```

### Test with Sample Data
Create a `test_data.csv`:
```csv
age,income,category
25,50000,A
30,60000,B
35,55000,A
```

Upload it via the API docs at http://localhost:8001/docs

## Next Steps

1. ✅ Run individual services locally
2. ✅ Test the complete pipeline
3. 🔨 Add FastAPI routes for remaining services
4. 🔨 Create simple Web UI
5. 🔨 Build Orchestrator for multi-step workflows
6. 🔨 Add Catalog service for metadata management

---

**Note**: The platform is designed to work with local storage out of the box. No database or object storage required for development!
