# Complete Flow Verification

This document verifies the complete flow from user input to ML service execution, showing all objects passed at each step.

## Complete Flow

### Step 1: Frontend → Orchestrator

**Location**: `webapp/webui/src/components/ChatInterface.tsx` (to be implemented)

**Request**:
```typescript
POST /orchestrator/v1/chat
{
  "input": "Generate 10k synthetic rows using best model",
  "thread_id": "thread-abc123",
  "uploaded_dataset_ids": ["ds-abc123"],  // From frontend state
  "user_id": "user-xyz"
}
```

**Object Type**: `AgentRequest` (Pydantic)
- `input: str`
- `thread_id: Optional[str]`
- `uploaded_dataset_ids: List[str]` ✅ NEW
- `user_id: Optional[str]` ✅ NEW

---

### Step 2: Orchestrator Receives Request

**Location**: `services/orchestrator/src/app/api/routes.py`
**Function**: `chat_endpoint()`

**Process**:
1. Creates `ConversationManager` instance
2. Loads conversation history from Postgres using `thread_id`
3. Gets `chat_history` and `dataset_map` from previous conversations

**Database Query**:
```python
conversation = db.query(Conversation).filter(
    Conversation.thread_id == thread_id
).first()

chat_history = conversation.chat_messages[-10:] if conversation else []
dataset_map = conversation.dataset_map if conversation else {}
```

---

### Step 3: Build Initial AgentState

**Location**: `services/orchestrator/src/app/api/routes.py`
**Object**: `AgentState` (TypedDict)

```python
initial_state = {
    "input": "Generate 10k synthetic rows using best model",
    "thread_id": "thread-abc123",
    "chat_history": [
        {"role": "user", "content": "Previous message", "timestamp": "..."},
        {"role": "assistant", "content": "Previous response", "timestamp": "..."}
    ],
    "uploaded_dataset_ids": ["ds-abc123"],  # From request
    "plan": [],
    "current_step_index": 0,
    "dataset_map": {"my_dataset": "ds-abc123"},  # From DB
    "run_config": {},
    "scratchpad": [],
    "response": None,
    "error": None
}
```

---

### Step 4: Planner Node

**Location**: `services/orchestrator/src/agent/nodes.py`
**Function**: `planner_node()`

**Input**: `AgentState` (from Step 3)

**Process**:
1. Formats tool descriptions from `TOOL_REGISTRY`
2. Builds prompt with:
   - `tool_descriptions`
   - `input` (user request)
   - `chat_history`
   - `dataset_map`
   - `uploaded_dataset_ids` ✅ NEW
   - `scratchpad`
3. Calls Gemini LLM
4. LLM returns JSON plan

**LLM Output**:
```json
{
  "steps": [
    {
      "step_id": 1,
      "tool_name": "train_generator",
      "tool_args": {
        "dataset_id": "ds-abc123",
        "user_specification": "Generate 10k synthetic rows using best model"
      },
      "description": "Train generator model"
    }
  ]
}
```

**Returns**: Updated `AgentState`
```python
{
    "plan": [
        {
            "step_id": 1,
            "tool_name": "train_generator",
            "tool_args": {
                "dataset_id": "ds-abc123",
                "user_specification": "Generate 10k synthetic rows using best model"
            },
            "status": "pending",
            "result": None
        }
    ],
    "current_step_index": 0
}
```

---

### Step 5: Executor Node

**Location**: `services/orchestrator/src/agent/nodes.py`
**Function**: `tool_executor_node()`

**Input**: `AgentState` with plan

**Process**:
1. Gets current step from plan
2. Extracts `tool_name` and `tool_args`
3. Resolves dataset references from `dataset_map`
4. Finds tool function from `TOOL_REGISTRY`
5. Calls tool function with `tool_args`

**Tool Function Call**:
```python
train_generator(
    dataset_id="ds-abc123",
    user_specification="Generate 10k synthetic rows using best model"
)
```

---

### Step 6: Tool Function → ML Service

**Location**: `services/orchestrator/src/agent/tools.py`
**Function**: `train_generator()`

**Input Parameters**:
- `dataset_id: str = "ds-abc123"`
- `user_specification: str = "Generate 10k synthetic rows using best model"`

**Process**:
1. Builds HTTP payload:
```python
payload = {
    "dataset_id": "ds-abc123",
    "user_specification": "Generate 10k synthetic rows using best model"
}
```

2. Makes HTTP POST request:
```python
POST http://generator:8003/v1/train
Content-Type: application/json
{
  "dataset_id": "ds-abc123",
  "user_specification": "Generate 10k synthetic rows using best model"
}
```

**Returns**: String result
```
"Training started. Generator ID: gen-xyz789"
```

---

### Step 7: ML Service Receives Request

**Location**: `services/generator/src/app/api/routes.py`
**Function**: `train_generator()`

**Request Schema**: `TrainRequest` (Pydantic)
```python
class TrainRequest(BaseModel):
    dataset_id: str
    user_specification: str  # ✅ NEW - replaces epochs, batch_size, etc.
```

**Received Object**:
```python
{
    "dataset_id": "ds-abc123",
    "user_specification": "Generate 10k synthetic rows using best model"
}
```

---

### Step 8: Tool Agent Analyzes & Decides

**Location**: `services/generator/src/app/core/tool_agent.py` (to be implemented)
**Function**: `GeneratorToolAgent.analyze_and_decide()`

**Input**:
- `dataset_id: str`
- `user_specification: str`

**Process**:
1. Loads dataset from storage
2. Analyzes dataset characteristics
3. Parses `user_specification` with LLM
4. Decides hyperparameters

**Output**:
```python
{
    "model_type": "ctgan",
    "epochs": 150,
    "batch_size": 200,
    "num_rows": 10000  # Extracted from user_specification
}
```

---

### Step 9: ML Service Executes

**Location**: `services/generator/src/app/core/service.py`
**Function**: `GeneratorService.train_model_task()`

**Called with**:
```python
service.train_model_task(
    dataset_id="ds-abc123",
    model_type="ctgan",      # From tool agent
    epochs=150,               # From tool agent
    batch_size=200,          # From tool agent
    user_specification="..."  # For logging
)
```

---

### Step 10: Save Conversation

**Location**: `services/orchestrator/src/app/core/conversation_manager.py`
**Function**: `save_conversation()`

**Process**:
1. Loads or creates `Conversation` record
2. Appends messages to `chat_messages`
3. Updates `state_snapshot` with full `AgentState`
4. Updates `dataset_map` with new dataset IDs
5. Commits to Postgres

**Database Record**:
```python
Conversation(
    thread_id="thread-abc123",
    user_id="user-xyz",
    chat_messages=[
        {"role": "user", "content": "Generate 10k...", "timestamp": "..."},
        {"role": "assistant", "content": "I've generated...", "timestamp": "..."}
    ],
    state_snapshot={...full AgentState...},
    dataset_map={"my_dataset": "ds-abc123", "generated": "ds-new456"}
)
```

---

### Step 11: Return Response

**Location**: `services/orchestrator/src/app/api/routes.py`

**Response Object**: `AgentResponse` (Pydantic)
```python
{
    "response": "I've generated 10,000 synthetic rows using CTGAN...",
    "thread_id": "thread-abc123",
    "plan": [
        {
            "step_id": 1,
            "tool_name": "train_generator",
            "status": "success",
            "result": "Training started. Generator ID: gen-xyz789"
        }
    ]
}
```

---

## Object Transfer Summary

| Step | From | To | Object Type | Key Fields |
|------|------|-----|-------------|------------|
| 1 | Frontend | Orchestrator | `AgentRequest` | `input`, `thread_id`, `uploaded_dataset_ids`, `user_id` |
| 2 | Orchestrator | DB | `Conversation` query | `thread_id` |
| 3 | DB | Orchestrator | `Conversation` | `chat_messages`, `dataset_map` |
| 4 | Orchestrator | Planner | `AgentState` | `input`, `chat_history`, `uploaded_dataset_ids`, `dataset_map` |
| 5 | Planner | LLM | Prompt string | Tool descriptions, user input, context |
| 6 | LLM | Planner | JSON | `steps` with `tool_name`, `tool_args` |
| 7 | Planner | Executor | `AgentState` | Updated `plan` |
| 8 | Executor | Tool Function | Function args | `dataset_id`, `user_specification` |
| 9 | Tool Function | ML Service | HTTP Request | `TrainRequest` with `dataset_id`, `user_specification` |
| 10 | ML Service | Tool Agent | Function args | `dataset_id`, `user_specification` |
| 11 | Tool Agent | ML Service | Function args | `dataset_id`, `model_type`, `epochs`, `batch_size` |
| 12 | ML Service | Tool Function | HTTP Response | `TrainResponse` with `generator_id` |
| 13 | Tool Function | Executor | String | "Training started. Generator ID: gen-xyz789" |
| 14 | Executor | Orchestrator | `AgentState` | Updated `scratchpad`, `dataset_map` |
| 15 | Orchestrator | DB | `Conversation` | Full state snapshot |
| 16 | Orchestrator | Frontend | `AgentResponse` | `response`, `thread_id`, `plan` |

---

## Key Points

✅ **Frontend** stores `uploaded_dataset_ids` in state, passes in request
✅ **Orchestrator** loads conversation history from Postgres
✅ **Planner** receives `uploaded_dataset_ids` and `dataset_map`
✅ **Planner** creates plan with `user_specification` (NOT hyperparameters)
✅ **Tool functions** receive `dataset_id` + `user_specification`
✅ **ML services** receive `TrainRequest` with `user_specification`
✅ **Tool agents** (to be implemented) will analyze and decide hyperparameters
✅ **Conversation** saved to Postgres after each interaction

---

## Verification Checklist

- [x] Catalog service supports `user_id` query
- [x] Ingestion service stores `user_id` in provenance
- [x] Orchestrator has conversation manager
- [x] Orchestrator loads/saves conversation history
- [x] AgentState includes `uploaded_dataset_ids` and `thread_id`
- [x] Planner prompt includes `uploaded_dataset_ids`
- [x] Planner creates plans with `user_specification`
- [x] Tool functions receive simplified parameters
- [x] Database schema supports conversations table
- [ ] Tool agents implemented (to be done by ML team)
- [ ] ML service schemas updated (to be done by ML team)

