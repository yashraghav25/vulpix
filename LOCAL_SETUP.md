# Genuity Data Copilot - Local Development Setup

This guide helps you run the entire platform on your local machine.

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
# - GEMINI_API_KEY=your_gemini_key (for LLM planner)
# - STORAGE_TYPE=local  (this is KEY for local development!)
# - POSTGRES_URL=postgresql://user:password@localhost:5432/genuity_metadata
```

**Important**:
- Make sure `STORAGE_TYPE=local` in your `.env` file!
- Set up Postgres for conversation history (or use in-memory for testing)

### 3. Setup Postgres (for Conversation History)

```bash
# Using Docker
docker run -d \
  --name genuity-postgres \
  -e POSTGRES_USER=user \
  -e POSTGRES_PASSWORD=password \
  -e POSTGRES_DB=genuity_metadata \
  -p 5432:5432 \
  postgres:14

# Create tables (run migrations)
# See services/orchestrator/src/app/core/database.py for schema
```

### 4. Run a Service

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

### 5. Test the Service

Open http://localhost:8001/docs to see the interactive API documentation (Swagger UI).

## New Architecture: Tool-Level Agents

### How It Works

1. **User sends request** with `user_specification`:
   ```json
   {
     "input": "Generate synthetic data using best model",
     "uploaded_dataset_ids": ["ds-123"],
     "thread_id": "thread-abc"
   }
   ```

2. **Planner creates simplified plan**:
   ```json
   {
     "steps": [{
       "tool_name": "train_generator",
       "tool_args": {
         "dataset_id": "ds-123",
         "user_specification": "Generate synthetic data using best model"
       }
     }]
   }
   ```

3. **Tool agent analyzes dataset** and decides:
   - Model type (CTGAN, TVAE, etc.)
   - Epochs (based on dataset size)
   - Batch size (based on column count)
   - Other hyperparameters

4. **ML service executes** with optimized parameters

## Frontend Storage

### Uploaded Dataset IDs

**Storage Location**: Frontend state (React component state or localStorage)

```typescript
// React component
const [uploadedDatasetIds, setUploadedDatasetIds] = useState<string[]>([]);

// When user uploads:
const handleUpload = async (file: File) => {
  const response = await fetch('/ingestion/v1/upload', {
    method: 'POST',
    body: formData
  });
  const data = await response.json();
  setUploadedDatasetIds(prev => [...prev, data.dataset_id]);

  // Optional: Persist to localStorage
  localStorage.setItem('uploadedDatasets', JSON.stringify([...uploadedDatasetIds, data.dataset_id]));
};

// When sending chat:
const sendMessage = async (message: string) => {
  await fetch('/orchestrator/v1/chat', {
    method: 'POST',
    body: JSON.stringify({
      input: message,
      uploaded_dataset_ids: uploadedDatasetIds,  // Can be []
      thread_id: threadId
    })
  });
};
```

**Important**:
- Dataset IDs are **NOT stored in database**
- They're passed in each API request
- Empty array `[]` is valid if no datasets uploaded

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
# Terminal 1: Postgres
docker start genuity-postgres

# Terminal 2: Ingestion
cd services/ingestion
uvicorn src.app.main:app --port 8001 --reload

# Terminal 3: Profile
cd services/profile-service
uvicorn src.app.main:app --port 8002 --reload

# Terminal 4: Generator
cd services/generator
uvicorn src.app.main:app --port 8003 --reload

# Terminal 5: Orchestrator
cd services/orchestrator
uvicorn src.app.main:app --port 8000 --reload
```

## Example Workflow (New Architecture)

### 1. Upload Dataset

```bash
curl -X POST "http://localhost:8001/v1/upload" \
  -F "file=@your_data.csv" \
  -F "name=My Dataset"
```

Response:
```json
{
  "dataset_id": "ds-abc123",
  "name": "My Dataset",
  "row_count": 1000,
  "columns": [...]
}
```

**Frontend stores**: `uploadedDatasetIds = ["ds-abc123"]`

### 2. Send Chat Request

```bash
curl -X POST "http://localhost:8000/orchestrator/v1/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "input": "Generate 10k synthetic rows using best model",
    "uploaded_dataset_ids": ["ds-abc123"],
    "thread_id": "thread-xyz"
  }'
```

### 3. Tool Agent Automatically Decides

The generator tool agent:
- Loads dataset `ds-abc123`
- Analyzes: 1000 rows, 10 columns, mixed types
- Decides: CTGAN, 150 epochs, batch_size=200
- Executes training

### 4. Response

```json
{
  "response": "I've generated 10,000 synthetic rows using CTGAN...",
  "thread_id": "thread-xyz",
  "plan": [...]
}
```

## Service Ports

| Service | Port | Endpoint |
|---------|------|----------|
| Orchestrator | 8000 | http://localhost:8000/docs |
| Ingestion | 8001 | http://localhost:8001/docs |
| Profile | 8002 | http://localhost:8002/docs |
| Generator | 8003 | http://localhost:8003/docs |
| Balancing | 8005 | http://localhost:8005/docs |
| Imputer | 8007 | http://localhost:8007/docs |
| Outlier | 8009 | http://localhost:8009/docs |
| Composer | 8004 | http://localhost:8004/docs |
| Column LLM | 8006 | http://localhost:8006/docs |
| Visualization | 8010 | http://localhost:8010/docs |
| Modeling | 8011 | http://localhost:8011/docs |
| Row Extension | 8012 | http://localhost:8012/docs |
| Privacy Evaluator | 8013 | http://localhost:8013/docs |

## Database Schema

### Conversations Table

```sql
CREATE TABLE conversations (
    thread_id VARCHAR PRIMARY KEY,
    user_id VARCHAR,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    chat_messages JSONB,      -- Array of {role, content, timestamp}
    state_snapshot JSONB,     -- Full AgentState
    dataset_map JSONB,        -- Logical name -> dataset ID
    preferences JSONB         -- User preferences
);
```

### Datasets Table (from Catalog service)

```sql
CREATE TABLE datasets (
    id VARCHAR PRIMARY KEY,
    name VARCHAR,
    modality VARCHAR,
    row_count INTEGER,
    column_count INTEGER,
    provenance JSONB,
    created_at TIMESTAMP
);
```

## Troubleshooting

### License Activation Failed
- Check your `.env` file has correct `GENUITY_LICENSE_KEY`
- Make sure genuity library is installed: `pip list | grep genuity`

### Module Not Found: common.storage
- Install common lib: `cd libs/common && pip install -e . && cd ../..`

### Permission Denied on ./data/
- Create directory manually: `mkdir -p data/datasets data/generators data/models data/visualizations`

### Postgres Connection Failed
- Check Postgres is running: `docker ps | grep postgres`
- Verify connection string in `.env`: `POSTGRES_URL=postgresql://user:password@localhost:5432/genuity_metadata`

### Conversation History Not Loading
- Check Postgres connection
- Verify `thread_id` is being passed correctly
- Check `conversations` table exists and has data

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

2. Start MinIO:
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
3. ✅ Implement tool-level agents
4. 🔨 Create Web UI with file upload
5. 🔨 Add conversation history persistence
6. 🔨 Implement discovery agent with Serp API

---

**Note**: The platform is designed to work with local storage out of the box. Postgres is required for conversation history, but you can use in-memory storage for testing.
