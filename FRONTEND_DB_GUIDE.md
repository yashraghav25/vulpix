# Frontend Storage & Database Guide

## Quick Answers

### 1. Where does frontend store `uploadedDatasetIds`?

**Answer: Frontend state (React component state or localStorage), NOT in database.**

```typescript
// Frontend (React Component)
const [uploadedDatasetIds, setUploadedDatasetIds] = useState<string[]>([]);

// When user uploads file:
const response = await uploadToIngestion(file);
setUploadedDatasetIds([...uploadedDatasetIds, response.dataset_id]);

// Optional: Persist to localStorage
localStorage.setItem('uploadedDatasets', JSON.stringify(uploadedDatasetIds));

// When sending chat request:
POST /orchestrator/v1/chat
{
  "input": "Generate synthetic data",
  "uploaded_dataset_ids": uploadedDatasetIds,  // From component state
  "thread_id": "thread-123"
}
```

**Why not in DB?**
- Frontend manages UI state
- IDs are session-specific
- Can be cleared when user logs out
- Database stores conversation history, not temporary upload state

### 2. How many database schemas/tables?

**Answer: 4 main tables in Postgres**

1. **`conversations`** - Chat history and conversation state
2. **`datasets`** - Dataset metadata (from Catalog service)
3. **`columns`** - Column-level metadata
4. **`tags`** - Dataset tags

See [ARCHITECTURE.md](./ARCHITECTURE.md) for full schema details.

### 3. Can `uploaded_dataset_ids` be empty?

**Answer: YES, empty array `[]` is valid and expected.**

```json
// User doesn't upload any datasets
{
  "input": "Find datasets about ICU patients",
  "uploaded_dataset_ids": [],  // ✅ Empty array is valid
  "thread_id": "thread-123"
}
```

**When it's empty:**
- User hasn't uploaded any files
- User wants to discover datasets instead
- User references datasets from previous conversation (via `dataset_map` in conversation history)

### 4. Who writes/reads conversation history?

**Answer: Orchestrator service writes and reads from Postgres**

#### Writing (Saving):
- **Location**: `services/orchestrator/src/app/core/conversation_manager.py`
- **When**: After each chat response
- **What**: Saves user message + assistant response + full state snapshot

```python
# After workflow completes
conversation_manager.save_conversation(
    thread_id="thread-123",
    state=final_state,
    messages=[
        {"role": "user", "content": user_input},
        {"role": "assistant", "content": response}
    ]
)
```

#### Reading (Loading):
- **Location**: `services/orchestrator/src/app/api/routes.py`
- **When**: Before processing each chat request
- **What**: Loads chat history and dataset_map from previous conversations

```python
# Before processing request
conversation = conversation_manager.get_conversation(thread_id)
chat_history = conversation.chat_messages if conversation else []
dataset_map = conversation.dataset_map if conversation else {}
```

## Complete Flow

```
1. User uploads file → Frontend stores dataset_id in component state
2. User sends message → Frontend sends request with uploaded_dataset_ids array
3. Orchestrator receives → Loads conversation history from Postgres
4. Planner creates plan → With user_specification (not hyperparameters)
5. Tool agent analyzes → Dataset + user_spec → Decides hyperparameters
6. ML service executes → With optimized parameters
7. Orchestrator saves → Conversation history to Postgres
8. Response returned → To frontend
```

## Database Schema Summary

### conversations table
```sql
CREATE TABLE conversations (
    thread_id VARCHAR PRIMARY KEY,
    user_id VARCHAR,
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    chat_messages JSONB,      -- [{role, content, timestamp}, ...]
    state_snapshot JSONB,      -- Full AgentState
    dataset_map JSONB,         -- {"my_dataset": "ds-123"}
    preferences JSONB          -- User preferences
);
```

### datasets table (from Catalog)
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

### columns table
```sql
CREATE TABLE columns (
    id SERIAL PRIMARY KEY,
    dataset_id VARCHAR REFERENCES datasets(id),
    name VARCHAR,
    dtype VARCHAR,
    is_pii BOOLEAN,
    stats JSONB
);
```

### tags table
```sql
CREATE TABLE tags (
    id SERIAL PRIMARY KEY,
    dataset_id VARCHAR REFERENCES datasets(id),
    key VARCHAR,
    value VARCHAR
);
```

## Key Points

✅ Frontend stores `uploadedDatasetIds` in React state/localStorage
✅ Database has 4 main tables (conversations, datasets, columns, tags)
✅ `uploaded_dataset_ids` can be empty array `[]`
✅ Orchestrator writes/reads conversation history from Postgres
✅ Tool agents automatically decide hyperparameters (not planner)
✅ Discovery agent (Serp API) only called when planner determines it's needed

