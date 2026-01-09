# Genuity Data Copilot

Genuity Data Copilot is a fully agentic, LLM-driven data engineering and synthetic data automation platform. It converts natural language instructions into structured workflows and executes them using modular microservices with intelligent tool-level agents.

## Core Capabilities

- **Synthetic Data Generation**: Create high-fidelity synthetic data using state-of-the-art generative models (CTGAN, TVAE, etc.) with automatic hyperparameter optimization.
- **Data Engineering**: Automated balancing, imputation, outlier detection, and feature engineering.
- **Intelligent Tool Agents**: Each ML service automatically analyzes datasets and optimizes hyperparameters (epochs, batch_size, model_type) based on data characteristics.
- **Agentic Workflow**: LLM Planner converts natural language to simplified workflows with `user_specification` parameters.
- **Conversation History**: Persistent chat history stored in Postgres, enabling context-aware conversations.
- **Privacy & Governance**: Built-in privacy evaluation, PII detection, and audit logging.
- **Dataset Discovery**: Optional Serp API integration for discovering datasets from the web (only when needed).

## Architecture

The system follows a microservices architecture with a central Orchestrator, LLM Planner, and intelligent tool-level agents.

```mermaid
graph TD
    User[User] --> UI[Chat UI]
    UI -->|uploaded_dataset_ids: []| Orch[Orchestrator]
    Orch -->|Load from Postgres| History[Conversation History]
    Orch --> Planner[LLM Planner]
    Planner -->|user_specification| Tools[Tool Registry]
    Tools -->|dataset_id + user_spec| Agent[Tool Agent]
    Agent -->|Analyze Dataset| Analysis[Dataset Analysis]
    Agent -->|Decide Hyperparams| ML[ML Service]
    ML --> Storage[S3/MinIO]
    Orch -->|Save to Postgres| History
    Orch --> UI
```

### Key Features

1. **Simplified Planning**: Planner only provides `user_specification`, not technical hyperparameters
2. **Tool Intelligence**: Each tool analyzes datasets and automatically optimizes hyperparameters
3. **Frontend Storage**: Uploaded dataset IDs stored in frontend state, passed in API requests
4. **Conversation Persistence**: Chat history stored in Postgres using `thread_id`
5. **Empty Array Support**: `uploaded_dataset_ids` can be `[]` if no datasets uploaded

See [ARCHITECTURE.md](./ARCHITECTURE.md) for detailed architecture.

## Database Schema

The system uses **Postgres** with 4 main tables:

1. **`conversations`**: Chat history and conversation state (thread_id, chat_messages, state_snapshot)
2. **`datasets`**: Dataset metadata (id, name, row_count, provenance)
3. **`columns`**: Column-level metadata (dataset_id, name, dtype, stats)
4. **`tags`**: Dataset tags for categorization

See [ARCHITECTURE.md](./ARCHITECTURE.md) for full schema details.

## Getting Started

### Prerequisites

- Docker & Docker Compose
- Python 3.10+
- Node.js 18+ (for Web UI)
- Postgres 14+ (for conversation history)

### Quick Start

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/genuity/data-copilot.git
    cd genuity-data-copilot
    ```

2.  **Setup environment:**
    ```bash
    cp .env.example .env
    # Edit .env with your API keys (GEMINI_API_KEY, GENUITY_LICENSE_KEY, etc.)
    ```

3.  **Start the platform:**
    ```bash
    ./scripts/start_local.sh
    ```

4.  **Access the UI:**
    Open [http://localhost:3000](http://localhost:3000)

## Workflow Example

### 1. User Uploads Dataset (Optional)

```typescript
// Frontend stores dataset ID in component state
const [uploadedDatasetIds, setUploadedDatasetIds] = useState<string[]>([]);

// Upload file
const response = await uploadToIngestion(file);
setUploadedDatasetIds([...uploadedDatasetIds, response.dataset_id]);
```

### 2. User Sends Chat Message

```typescript
// Frontend sends request
POST /orchestrator/v1/chat
{
  "input": "Generate 10k synthetic rows using best model",
  "uploaded_dataset_ids": ["ds-abc123"],  // Can be [] if no uploads
  "thread_id": "thread-xyz789"
}
```

### 3. Orchestrator Flow

1. Loads conversation history from Postgres
2. Planner creates simplified plan with `user_specification`
3. Tool agent analyzes dataset and decides hyperparameters
4. ML service executes with optimized parameters
5. Saves conversation to Postgres
6. Returns response to frontend

### 4. Response

```json
{
  "response": "I've generated 10,000 synthetic rows using CTGAN (150 epochs, batch_size=200)...",
  "thread_id": "thread-xyz789",
  "plan": [...]
}
```

## Frontend Storage

**Important**: Uploaded dataset IDs are stored in **frontend state** (React state or localStorage), **NOT in the database**.

- Frontend maintains `uploadedDatasetIds` array
- Passes it in each chat request
- Can be empty array `[]` if no datasets uploaded
- Optionally persisted to localStorage for session continuity

## Documentation

- [Architecture](./ARCHITECTURE.md) - Detailed system architecture and data flow
- [Local Setup](./LOCAL_SETUP.md) - Development setup guide
- [Contributing](./CONTRIBUTING.md) - Contribution guidelines
- [Security](./SECURITY.md) - Security practices
- [Roadmap](./ROADMAP.md) - Development roadmap

## License

MIT
