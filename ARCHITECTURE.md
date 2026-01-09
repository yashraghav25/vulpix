# Architecture

## System Overview

Genuity Data Copilot is designed as a modular, agentic system where an LLM Planner orchestrates independent microservices with intelligent tool-level agents that automatically optimize hyperparameters based on dataset analysis.

### Core Components

- **LLM Planner**: Converts user prompts into simplified workflows with `user_specification` parameters.
- **Orchestrator**: Executes workflows, manages state, retries, and error handling. Stores conversation history in Postgres.
- **Tool-Level Agents**: Each ML service has an intelligent agent that analyzes datasets and automatically decides optimal hyperparameters (epochs, batch_size, model_type, etc.).
- **Tool Microservices**: Independent, stateless services for specific tasks (Ingestion, Profiling, Generation, etc.).
- **Shared Infrastructure**:
    - **Postgres**: Metadata registry (datasets, jobs, artifacts) + Conversation history
    - **S3/MinIO**: Object storage for large datasets and models
    - **VectorDB**: For ACHILLES chatbot context (future)

## New Architecture: Tool-Level Intelligent Agents

### Key Design Principle

**Planner provides intent, Tools decide implementation.**

Instead of the planner specifying all hyperparameters (epochs, batch_size, model_type), it only provides:
- `user_specification`: Natural language description of what the user wants
- `dataset_id`: Which dataset to operate on

Each tool's agent then:
1. Loads and analyzes the dataset
2. Parses the user specification
3. Automatically decides optimal hyperparameters
4. Executes the ML operation

### Benefits

- **Simpler Planner**: Only needs to understand user intent, not technical details
- **Better Defaults**: Hyperparameters optimized per dataset automatically
- **User-Friendly**: Users say "best model" instead of specifying epochs
- **Maintainable**: Tool logic stays within each service

## Data Flow

1.  **User Request**: User sends a natural language prompt via the UI. Optionally uploads datasets.
2.  **Frontend Storage**: Uploaded dataset IDs stored in frontend state (React state/localStorage), NOT in database.
3.  **Request to Orchestrator**: Frontend sends request with `uploaded_dataset_ids` array (can be empty if no uploads).
4.  **Conversation History**: Orchestrator loads conversation history from Postgres using `thread_id`.
5.  **Planning**: The LLM Planner analyzes the request and generates a simplified workflow with `user_specification` parameters.
6.  **Execution**: The Orchestrator executes steps sequentially.
7.  **Tool Agent Analysis**: Each tool's agent analyzes the dataset and decides hyperparameters.
8.  **Microservices**: Each step invokes a specific microservice with optimized parameters.
9.  **Persistence**: Intermediate and final results are stored in S3, with metadata in Postgres. Conversation history saved to Postgres.
10.  **Response**: The Orchestrator returns the final result (dataset ID, report, etc.) to the UI.


**Why S3/MinIO?**
- Datasets can be very large (GBs)
- Models are binary files (MBs to GBs)
- Postgres is for metadata, not binary data
- S3 provides scalable, durable storage
- MinIO is S3-compatible for local development

**Storage Abstraction**: All services use `common.storage.get_storage()` which supports:
- `STORAGE_TYPE=local` → Filesystem (`./data/`)
- `STORAGE_TYPE=s3` → S3/MinIO

### Postgres Database

**Purpose**: Stores metadata and conversation history (NOT binary data)

**What's Stored**:
- Dataset metadata (name, row_count, columns, provenance)
- Conversation history (chat messages, state snapshots)
- Column metadata (dtypes, stats)
- Tags and categorization

**Why Postgres?**
- Fast queries for metadata
- JSONB support for flexible schemas
- ACID transactions for conversation history
- Relational queries (e.g., find datasets by user_id)

## Database Schema

### Postgres Tables

#### 1. `conversations` (Conversation History)
Stores chat history and state for each conversation thread.

```sql
CREATE TABLE conversations (
    thread_id VARCHAR PRIMARY KEY,
    user_id VARCHAR,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    chat_messages JSONB,           -- Array of {role, content, timestamp}
    state_snapshot JSONB,            -- Full AgentState snapshot
    dataset_map JSONB,               -- Logical dataset name -> ID mapping
    preferences JSONB                -- User preferences
);
```

#### 2. `datasets` (Dataset Metadata)
Stores metadata about all datasets (from Catalog service).

```sql
CREATE TABLE datasets (
    id VARCHAR PRIMARY KEY,
    name VARCHAR,
    description VARCHAR,
    modality VARCHAR,               -- TABULAR, IMAGE, etc.
    row_count INTEGER,
    column_count INTEGER,
    size_bytes INTEGER,
    created_at TIMESTAMP,
    provenance JSONB,                -- Source, lineage
    fingerprint VARCHAR
);
```

#### 3. `columns` (Column Metadata)
Stores column-level metadata for each dataset.

```sql
CREATE TABLE columns (
    id SERIAL PRIMARY KEY,
    dataset_id VARCHAR REFERENCES datasets(id),
    name VARCHAR,
    dtype VARCHAR,
    is_pii BOOLEAN DEFAULT FALSE,
    stats JSONB                      -- min, max, mean, distinct count
);
```

#### 4. `tags` (Dataset Tags)
Stores tags for dataset categorization.

```sql
CREATE TABLE tags (
    id SERIAL PRIMARY KEY,
    dataset_id VARCHAR REFERENCES datasets(id),
    key VARCHAR,
    value VARCHAR
);
```

**Total: 4 main tables** (conversations, datasets, columns, tags)

## Frontend Storage

### Uploaded Dataset IDs

**Location**: Frontend state (React component state or localStorage)
**NOT stored in database** - only passed in API requests

```typescript
// Frontend (React)
const [uploadedDatasetIds, setUploadedDatasetIds] = useState<string[]>([]);

// When user uploads file:
const handleUpload = async (file: File) => {
  const response = await uploadToIngestion(file);
  setUploadedDatasetIds(prev => [...prev, response.dataset_id]);
  // Optionally save to localStorage for persistence across sessions
  localStorage.setItem('uploadedDatasets', JSON.stringify([...uploadedDatasetIds, response.dataset_id]));
};

// When sending chat request:
const sendMessage = async (message: string) => {
  await fetch('/orchestrator/v1/chat', {
    method: 'POST',
    body: JSON.stringify({
      input: message,
      uploaded_dataset_ids: uploadedDatasetIds,  // Can be empty array []
      thread_id: threadId
    })
  });
};
```

### Empty Array Handling

If user doesn't attach any datasets:
```json
{
  "input": "Generate synthetic data",
  "uploaded_dataset_ids": [],  // ✅ Empty array is valid
  "thread_id": "thread-123"
}
```

## Microservices

- **Ingestion**: File upload, schema inference.
- **Profiling**: Statistical analysis, distributions.
- **Generator**: Train and sample generative models (with tool agent for hyperparameter optimization).
- **Balancing**: SMOTE, over/under-sampling (with tool agent).
- **Imputer**: Missing value handling (with tool agent).
- **Outlier Detector**: Statistical and logical anomaly detection.
- **Privacy Evaluator**: Risk scoring and PII checks.
- **Discovery Agent**: Dataset discovery via Serp API (only called when planner determines it's needed).
- **ACHILLES**: Chatbot for dataset interaction (future).

## Tool Agent Example

### Generator Service Tool Agent

```python
# services/generator/src/app/core/tool_agent.py

class GeneratorToolAgent:
    def analyze_and_decide(self, dataset_id: str, user_specification: str):
        # 1. Load dataset
        df = storage.load_dataframe(f"datasets/{dataset_id}/data.parquet")

        # 2. Analyze dataset characteristics
        analysis = {
            "row_count": len(df),
            "column_count": len(df.columns),
            "numeric_cols": len(df.select_dtypes(include=['number']).columns),
            "categorical_cols": len(df.select_dtypes(include=['object']).columns),
            "missing_ratio": df.isnull().sum().sum() / (len(df) * len(df.columns))
        }

        # 3. LLM decides optimal hyperparameters
        decision = llm_decide(analysis, user_specification)
        # Returns: {model_type: "ctgan", epochs: 150, batch_size: 200}

        return decision
```

## Canonical Data Models

See `libs/common/src/common/dataset_descriptor.py` for the core data structures.

## Discovery Agent & Serp API

- **Location**: `services/discovery-agent/` (to be implemented)
- **When Called**: Only when planner determines dataset discovery is needed
- **Tool Name**: `discover_datasets` in TOOL_REGISTRY
- **Not Always Called**: Most requests use uploaded datasets or existing catalog datasets

## Frontend Storage

### Uploaded Dataset IDs

**Location**: Frontend state (React component state or localStorage)
**NOT stored in database** - only passed in API requests

**Important**: Frontend loads user's datasets from Catalog on app start to handle users returning after long time (when localStorage might be cleared).
pt
// Frontend (React)
const [uploadedDatasetIds, setUploadedDatasetIds] = useState<string[]>([]);

// ✅ Load user's datasets on app start
useEffect(() => {
  const loadUserDatasets = async () => {
    if (userId) {
      // Query Catalog for user's datasets
      const response = await fetch(`/catalog/v1/datasets?user_id=${userId}`);
      const datasets = await response.json();
      const datasetIds = datasets.map(ds => ds.id);
      setUploadedDatasetIds(datasetIds);

      // Also restore from localStorage as backup
      const stored = localStorage.getItem('uploadedDatasets');
      if (stored) {
        const storedIds = JSON.parse(stored);
        setUploadedDatasetIds(prev => [...new Set([...prev, ...storedIds])]);
      }
    }
  };

  loadUserDatasets();
}, [userId]);

// When user uploads file:
const handleUpload = async (file: File) => {
  const response = await uploadToIngestion(file, userId);
  setUploadedDatasetIds(prev => [...prev, response.dataset_id]);
  // Save to localStorage as backup
  localStorage.setItem('uploadedDatasets', JSON.stringify([...uploadedDatasetIds, response.dataset_id]));
};

// When sending chat request:
const sendMessage = async (message: string) => {
  await fetch('/orchestrator/v1/chat', {
    method: 'POST',
    body: JSON.stringify({
      input: message,
      uploaded_dataset_ids: uploadedDatasetIds,  // Loaded from Catalog + localStorage
      thread_id: threadId,
      user_id: userId
    })
  });
};### How It Works When User Returns

**Scenario**: User returns after long time, localStorage cleared

1. **Frontend loads on app start**:

   // Query Catalog: GET /catalog/v1/datasets?user_id=user-123
   // Returns: [{id: "ds-123"}, {id: "ds-456"}]
   // Frontend sets: uploadedDatasetIds = ["ds-123", "ds-456"]
   2. **Frontend sends request**:
   {
     "input": "Continue with my dataset",
     "uploaded_dataset_ids": ["ds-123", "ds-456"],  // ✅ Loaded from Catalog
     "thread_id": "thread-abc",
     "user_id": "user-123"
   }
   3. **Orchestrator also loads from conversation history**:
   - Gets `dataset_map` from previous conversations
   - Combines with `uploaded_dataset_ids` from request
   - ML services have access to all user's datasets

**Result**: Even if localStorage is cleared, frontend loads datasets from Catalog, so ML services always receive dataset IDs.