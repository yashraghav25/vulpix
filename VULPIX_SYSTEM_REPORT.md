# VULPIX – Complete System Report
*Last updated: 2026-03-09 | Generated from line-by-line codebase audit*

---

## 1. What Is Vulpix?

Vulpix is an AI-powered Data Copilot. Users upload CSV/Parquet datasets and interact via natural language. An LLM Orchestrator plans multi-step workflows (balance → impute → train → visualize) and executes them across 16 specialized microservices. Results stream back to a Next.js UI as live workflow cards with metrics, charts, and download links.

---

## 2. Network Topology

```
┌─────────────────── Docker Compose ───────────────────┐
│                                                       │
│  vulpix-ui (Next.js)     :3001  ← user browser       │
│       ↓ SSE stream                                    │
│  vulpix-backend (Node)   :3000  ← API proxy           │
│       ↓ HTTP                                          │
│  orchestrator (FastAPI)  :8000  ← THE BRAIN            │
│       ↓ REST calls to 16 services                     │
│                                                       │
│  ┌─ ML Services ────────────────────────────────────┐ │
│  │ balancing        :8005   generator     :8003      │ │
│  │ imputer          :8007   modeling      :8011      │ │
│  │ outlier-detector :8008   row-extension :8012      │ │
│  └───────────────────────────────────────────────────┘ │
│  ┌─ Analytics Services ─────────────────────────────┐ │
│  │ eda-service      :8014   sql-service   :8015      │ │
│  │ visualization    :8010   insights      :8017      │ │
│  └───────────────────────────────────────────────────┘ │
│  ┌─ Utility Services ──────────────────────────────┐  │
│  │ pii-service      :8016   join-service  :8018      │ │
│  │ column-llm-adder :8006   codebox       :8019      │ │
│  │ privacy-evaluator:8013   data-service  :8009      │ │
│  └───────────────────────────────────────────────────┘ │
│                                                       │
│  PostgreSQL (vulpix_db)  :5432                        │
│  Fake GCS Emulator       :4443                        │
└───────────────────────────────────────────────────────┘
```

**Key rule:** No dataset lives in RAM across services. Every output is uploaded to `data-service:8009/v1/upload` → GCS, and only signed URLs are passed between services.

---

## 3. The Orchestrator (The Brain)

**Location:** `services/orchestrator/src/`

### 3.1 Request Flow

```
User message → /v1/chat/stream
    │
    ├─ 1. Intent Detection (gpt-4o-mini)
    │      → "chat_only" → skip graph, respond directly
    │      → "tool_execution" → spin up LangGraph
    │
    ├─ 2. Data Consultant Layer (consultancy.py)
    │      → Enriches prompt with domain expertise
    │      → Emitted as SSE `consultant_advice` event
    │
    ├─ 3. LangGraph Execution
    │      ├─ planner_node  → JSON plan [{tool, args}]
    │      ├─ tool_executor → Runs tools sequentially
    │      └─ responder_node → Final markdown response
    │
    └─ 4. SSE Events streamed to frontend:
           status, plan, tool_start, tool_end,
           consultant_advice, artifact, dataset, response
```

### 3.2 Key Files

| File | Lines | Purpose |
|---|---|---|
| `agent/nodes.py` | 33,624 B | Planner, Executor, Responder LangGraph nodes |
| `agent/tools.py` | 48,040 B | 16 tool wrappers + TOOL_REGISTRY |
| `agent/state.py` | 13,298 B | AgentState TypedDict + preview/summary helpers |
| `agent/graph.py` | 2,271 B | LangGraph wiring (planner→executor→responder) |
| `agent/consultancy.py` | 3,945 B | Data Consultant LLM enrichment layer |
| `agent/workflow_retriever.py` | 3,722 B | RAG retriever for workflow examples |
| `app/api/routes.py` | Main API | `/v1/chat`, `/v1/chat/stream`, SSE streaming |

### 3.3 Safety Mechanisms

- **Dataset Hallucination Protection:** Planner forced to output logical keys (`"input"`, `"step_1_impute"`) not descriptive text
- **Smart Dataset Chaining:** If LLM produces broken dataset ref, executor searches backward through `datasets` dict via `get_latest_dataset_url(before_step_idx)`
- **Fail-Forward:** Exceptions from microservices are appended to scratchpad as `"FAILED - {error}"` instead of crashing the graph
- **PII Hashing in Previews:** `state.py` hashes string values in dataset previews via MD5 before sending to LLM, preventing PII leakage through context

---

## 4. The 16 Tool Services

### 4.1 ML Services

| # | Service | Port | What It Does | Fallback Chain |
|---|---|---|---|---|
| 1 | **balancing** | 8005 | Fix class imbalance (SMOTE, TabuDiff, oversampling) | SMOTE→Oversampling. Hard stop >1M rows. >50k rows downgrades SMOTE→basic |
| 2 | **generator** | 8003 | Generate synthetic datasets (CTGAN/TVAE/Copula/TabuDiff) | CTGAN→TVAE→Copula→Bootstrap (impossible to fail) |
| 3 | **imputer** | 8007 | Fill missing values (mean/median/mode/KNN/MICE) | Rejects column if >90% NaN. Forces median if skew>1.5 |
| 4 | **modeling** | 8011 | Train ML models + predict (XGBoost/RF/LR/SVM) | XGBoost→RandomForest→LogisticRegression |
| 5 | **outlier-detector** | 8008 | Detect outliers (IQR/Z-score/Isolation Forest) | Z-score+remove blocked→flag only. >50k rows→IQR |
| 6 | **row-extension** | 8012 | Add synthetic rows to existing dataset | Same as generator fallback chain |

### 4.2 Analytics Services

| # | Service | Port | What It Does | Key Detail |
|---|---|---|---|---|
| 7 | **eda-service** | 8014 | Full EDA (stats, correlation, distribution, hypothesis tests) | LLM-driven analysis selection |
| 8 | **visualization** | 8010 | Charts (Matplotlib/Seaborn/Plotly) | Time-series heuristic preserves chronological order. Red error image fallback |
| 9 | **sql-service** | 8015 | Natural language → DuckDB SQL | Blocks DROP/DELETE/UPDATE. Forces LIMIT 5000. Memory cap 1GB |
| 10 | **insights-service** | 8017 | LLM narrative business analysis | Feeds `.describe().to_markdown()` to LLM |

### 4.3 Utility Services

| # | Service | Port | What It Does | Key Detail |
|---|---|---|---|---|
| 11 | **pii-service** | 8016 | Detect + sanitize PII columns | Deterministic column analysis, not LLM-based |
| 12 | **join-service** | 8018 | Merge 2-3 datasets | GPT resolves join keys via column intersection |
| 13 | **column-llm-adder** | 8006 | Add text/categorical column via LLM | Text only. Math→use codebox instead |
| 14 | **codebox** | 8019 | Execute arbitrary Python in Docker sandbox | AST parser blocks `eval/exec/os/sys/subprocess`. Docker container per run |
| 15 | **privacy-evaluator** | 8013 | Assess privacy risk of synthetic vs real data | Read-only. Returns risk_level + privacy_score |
| 16 | **data-service** | 8009 | GCS storage gateway | 100MB upload limit. Path traversal protection. Pre-ingest PII strip |

### 4.4 Graceful Fallback Status (After Our Audit)

✅ = Returns error context, workflow continues | ❌ = HTTP 500 crash

| Service | Before Audit | After Audit |
|---|---|---|
| balancing | ✅ Had fallback | ✅ |
| imputer | ⚠️ Fallback existed but `logger` was undefined (NameError) | ✅ Fixed |
| outlier-detector | ⚠️ Same NameError bug | ✅ Fixed |
| row-extension | ✅ Had fallback | ✅ |
| modeling/predict | ✅ Had fallback | ✅ |
| **pii-service** | ❌ HTTP 500 | ✅ Added fallback |
| **generator** | ❌ HTTP 500 | ✅ Added fallback |
| **modeling/train** | ❌ HTTP 500 | ✅ Added fallback |
| **visualization** | ❌ HTTP 500 | ✅ Added fallback |
| **eda-service** | ❌ HTTP 500 | ✅ Added fallback |
| **sql-service** | ❌ HTTP 500 | ✅ Added fallback |
| **insights-service** | ❌ HTTP 500 | ✅ Added fallback |
| **join-service** | ❌ HTTP 500 | ✅ Added fallback |
| **privacy-evaluator** | ❌ HTTP 500 | ✅ Added fallback |

---

## 5. Orchestrator Tool Wrappers (`tools.py`)

Every tool wrapper follows the same pattern:
```python
def tool_name(dataset_url, user_id, user_specification) -> dict:
    resp = _post(f"{SERVICE_URL}/endpoint", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
    return {
        "summary": "...",          # Human-readable text for LLM
        "trace": [...],            # Debug breadcrumbs
        "metrics": {...},          # Structured data for frontend pills/cards
        "datasets": {...},         # Output dataset URLs for chaining
        "artifacts": {...},        # Charts, models, markdown reports
    }
```

### Fixes Applied During Audit

| Tool Wrapper | Bug Found | Fix |
|---|---|---|
| `generate_synthetic_data` | Ghost `training_time` field (always null) | Removed |
| `impute_missing` | Summary references non-existent `strategy_used` | Removed |
| `evaluate_privacy` | No `metrics`, dumps raw dict as text | Added `risk_level` + `privacy_score` |
| `visualize_dataset` | **Leaked raw `resp`** (exposes internal IDs) | Returns clean formatted dict |
| `analyze_dataset_eda` | **Leaked raw `resp`** | Returns clean formatted dict |
| `query_dataset_sql` | Summary dumps 3000 chars of rows as text | Clean summary |
| `detect_pii` | No `metrics`, dumps Python dict as text | Added `pii_detected`/`pii_columns`/`reasons` |
| `sanitize_pii` | Missing `pii_columns` + `reasons` | Added both |
| `generate_dataset_insights` | No metrics | Added `focus` |
| `extend_dataset` | Missing service-returned fields | Added `original_size`/`extended_size`/`method_used` |

---

## 6. Frontend Architecture

**Location:** `webapp/`

### 6.1 Pages

| Route | File | Purpose |
|---|---|---|
| `/` | `app/page.tsx` | Landing page |
| `/login` | `app/login/page.tsx` | Login form |
| `/signup` | `app/signup/page.tsx` | Registration form |
| `/chat` | `app/chat/page.tsx` | Main chat interface (529 lines) |
| `/vulpix` | `app/vulpix/page.tsx` | Data upload + how-to guide |

### 6.2 Chat Components

| Component | Size | Purpose |
|---|---|---|
| `WorkflowStepsSummary.tsx` | 39 KB | Renders tool result cards with sub-components |
| `LiveSteps.tsx` | 19 KB | SSE event handler — streams plan/trace/results |
| `MessageBubble.tsx` | 13 KB | Renders messages + ConsultantAdviceCard |
| `ChatInput.tsx` | 7 KB | Message input with file upload |
| `PromptSuggestions.tsx` | 7 KB | Suggested prompt chips |
| `MarkdownArtifactViewer.tsx` | 6 KB | Renders `.md` artifacts with react-markdown |
| `ImageArtifactViewer.tsx` | 5 KB | Renders chart images with lightbox |
| `DatasetArtifactCards.tsx` | 4 KB | Renders dataset/model cards with color themes |

### 6.3 Tool-Specific Sub-Components in WorkflowStepsSummary

| Sub-Component | For Tool | Display |
|---|---|---|
| `BeforeAfterBar` | balance | Side-by-side class distribution bars |
| `ModelCard` | train_prediction_model | Accuracy/F1/R2/RMSE gauge |
| `MiniDataTable` | query_dataset_sql | Column headers + preview rows |
| `ChartThumbnails` | visualize / eda | Image grid with lightbox |
| `AnimatedCounter` | all tools | Animated metric number |
| **Missing bar chart** | impute_missing | Per-column teal bars (single-sided) |
| **Outlier bar chart** | detect_outliers | Per-column rose bars + % label |
| **PII Card** | detect/sanitize_pii | Shield badge + red pills + reasons |
| **Privacy badge** | evaluate_privacy | Color-coded risk (green/yellow/red) |
| **Viz pills** | visualize_dataset | `chart_type` accent + `columns_used` tags |
| `GenericMetricsPills` | all tools (fallback) | Key-value pills for any remaining metrics |

### 6.4 SSE Event Flow

```
Frontend (LiveSteps.tsx)          Backend (routes.py)
─────────────────────             ─────────────────
   EventSource ←──────────────── StreamingResponse
       │
       ├─ "status"  → Updates status text
       ├─ "plan"    → Renders WorkflowStep cards
       ├─ "tool_start" → Sets step to "running"
       ├─ "tool_end"   → Sets step to "completed" + metrics
       ├─ "consultant_advice" → ConsultantAdviceCard
       ├─ "trace"   → Debug breadcrumbs
       └─ "response" → Final markdown (MessageBubble)
```

### 6.5 Persistence

- Messages stored as `Message[]` with optional `workflowSteps`, `consultantAdvice`
- `consultantAdvice` is included in the final `response` SSE event and saved to message metadata
- Chat history loaded from backend PostgreSQL via conversation threads

---

## 7. Shared Libraries (`libs/`)

| Library | Purpose |
|---|---|
| `common/` | Structured JSON logging, correlation ID middleware, GCS upload helpers |
| `llm/` | LLM client wrappers (OpenAI/Gemini) |
| `ml/` | Shared ML utilities |
| `sdk/` | Genuity SDK (TabularPreprocessor, data encoding) |

---

## 8. Security Stack

| Layer | Mechanism |
|---|---|
| **Data Service** | 100MB upload limit, path traversal regex, pre-ingest PII strip |
| **Codebox** | AST parser blocks `eval/exec/os/sys/subprocess`. Docker sandbox per run. 60s timeout. Force-removes container on completion |
| **SQL Service** | Blocks DROP/DELETE/UPDATE/INSERT/ALTER/TRUNCATE. LIMIT 5000. Memory cap 1GB. Thread cap 2 |
| **PII Service** | Deterministic column name + value analysis (not LLM-based). Runs before ML tools |
| **State Previews** | MD5-hashes all string values before sending to LLM to prevent PII leakage |
| **Outlier Detector** | Blocks Z-score+remove combination to prevent data distribution destruction |
| **Generator** | Hard RAM stops: >20k rows downgrades CTGAN→TVAE, >50k→Copula |
| **Modeling** | Caps XGBoost: n_estimators≤500, max_depth≤15, max_iter≤2000 |

---

## 9. Database

- **PostgreSQL** on port 5432 (container: `vulpix-db`)
- Schema managed via SQLAlchemy (`orchestrator/src/app/models/db_models.py`)
- Stores: conversation threads, message history, user accounts
- Thread-based persistence: each conversation has a `thread_id` allowing multi-turn context

---

## 10. Config & Environment

- `.env` at project root (6.4 KB) — all API keys, service URLs, DB credentials
- Each service reads its `SERVICE_URL` env vars from docker-compose
- `docker-compose.yml` (9.7 KB) — defines all 36 containers + networks + volumes
- `docker-compose.prod.yml` (9.3 KB) — production overrides

---

## 11. File Counts

| Area | Files | Key Extensions |
|---|---|---|
| `services/` | 165 children | `.py` (FastAPI, Pydantic, ML logic) |
| `webapp/` | 65 children | `.tsx`, `.ts`, `.css` |
| `libs/` | 12 children | `.py` (shared utilities) |
| Root | 116 files | `.md`, `.py` test scripts, `.txt` logs, `.yml` docker |

---

*This document supersedes all previous `.md` files (ARCHITECTURE.md, DOCUMENTATION.md, TOOL_GUIDE.md, etc.) as the single source of truth for the Vulpix system.*
