# Genuity Data Copilot — Technical Deep-Dive PRD

**Version:** 1.0  
**Document Type:** Engineering / Architecture Specification  
**Audience:** Backend Engineers, ML Engineers, Data Infrastructure, LLM Engineers, DevOps  
**File Reference:** genuity_technical_prd.md

---

## 1. System Overview

Genuity Data Copilot is a fully agentic, LLM-driven data engineering and synthetic data automation platform. It converts natural language instructions into structured workflows and executes them using modular microservices.

### Supported Data Modalities
- Tabular numeric
- Categorical
- Time-series
- Sensor/signal
- Text

### Core Capabilities
- Synthetic data generation via trained generative models
- Dataset balancing, augmentation, rare-edge synthesis
- Feature engineering using LLMs
- Missing value imputation
- Outlier detection (statistical + logical via LLM)
- Dataset merging and composition
- ACHILLES dataset-grounded chatbot
- Semantic & statistical report generation
- Model training and inference pipeline creation
- Full data governance, privacy scoring, and auditing

### Core Components
- **LLM Planner** → Converts prompt → workflow
- **Orchestrator** → Executes workflow reliably
- **Tool Microservices** → Independent functional services
- **Object Store** → Datasets + artifacts
- **Metadata Store** → Descriptors, lineage, jobs
- **Queue** → Asynchronous long-running tasks
- **UI Layer** → Chat-based data engineering

---

## 2. Architectural Principles

### 1. Agentic Workflow Execution
The LLM is not a final-answer model — it is a planner. Its job is to map intent → structured workflow JSON.

### 2. Microservice Modularity
Every tool is its own container:
- `/v1/<tool>` endpoint
- Stateless execution
- Deterministic outputs
- Full schema validation

### 3. Data Integrity + Governance
Every dataset must have:
- Schema
- Provenance
- Fingerprint
- Lineage
- Privacy risk score

### 4. Deterministic Validation Barriers
Planner output is validated by orchestrator:
- Tool name exists
- Required args exist
- References resolvable
- Schema matches registry

### 5. Secure & Private
- PII detection
- LLM prompt sanitization
- No raw row leakage
- Privacy evaluator enforcement

---

## 3. High-Level Architecture

```
USER → Chat UI → Orchestrator → Planner → Tool Registry
                                 ↓
                          Microservices Layer
                   (Ingestion / Profile / Generator / Model /
                    Composer / Imputer / Outlier / Privacy)
                                 ↓
                           Shared Infra:
                Postgres (metadata) • S3/MinIO (data/artifacts)
                Redis/RabbitMQ (queues) • VectorDB (ACHILLES)
```

---

## 4. Orchestrator Specification

The Orchestrator is the brain of the execution layer.

### 4.1 Responsibilities
- Parse planner workflow
- Validate tool existence + schema
- Resolve variable references (`{{s1.output.dataset_id}}`)
- Execute steps sequentially or async
- Retry policies
- Manage job lifecycle
- Persist outputs, logs, metadata
- Enforce idempotency
- Safely handle LLM hallucinations

### 4.2 State Machine
```
CREATED → RUNNING → SUCCEEDED
              ↓
            FAILED → (retry → RUNNING)
```

### 4.3 Internal Modules

#### Workflow Parser
- Validate JSON schema
- Ensure DAG is acyclic
- Resolve dependencies

#### Tool Router
Fetches tool spec from registry:
- Service URL
- Method
- Input schema
- Output schema
- Timeout

#### Execution Engine
- Step-by-step execution
- Async queue offloading
- Isolation of tool failures

#### Output Manager
- Save dataset IDs
- Produce job summarization
- Collect logs, warnings

#### Error Engine
- Structured system-level errors
- Planner-retry logic
- Tool contract failures

---

## 5. Planner (LLM Workflow Generator)

### 5.1 Inputs
- User prompt
- Tool registry snapshot
- Dataset context
- Example workflows
- Safety constraints

### 5.2 Outputs
Valid workflow JSON:
```json
{
  "name": "workflow_001",
  "steps": [
    {
      "id": "s1",
      "tool": "profile_dataset",
      "args": {"dataset_id": "D1"}
    }
  ],
  "outputs": ["s1.output.report_id"]
}
```

### 5.3 Validation Requirements
- Steps have unique IDs
- Tools exist in registry
- Required args present
- No extra args allowed
- No circular references

### 5.4 Prompt Architecture

#### System Prompt
Defines rules, schemas, tool descriptions, anti-hallucination constraints.

#### Developer Prompt
Includes:
- Example workflows
- Repair instructions
- Safe operation guidelines

#### User Context
- Uploaded datasets
- Prior outputs
- Relevant metadata

### 5.5 Planner Modes

#### Safe Mode
- No LLM column generation
- No external data retrieval
- Strict deterministic workflows

#### Full Mode
- All tools available
- Column adder enabled
- Composer enabled

#### Repair Mode
Triggered when orchestrator detects invalid step.

---

## 6. Microservices Layer Overview

Each tool is an isolated microservice.

**Common features:**
- FastAPI-based
- Stateless
- JSON in/out
- Strict schema enforcement
- Typed responses
- Deterministic behavior

### 6.1 Ingestion Service

**Responsibilities:**
- Accept CSV/Parquet/ZIP directories
- Infer schema
- Run initial profiling
- Register DatasetDescriptor
- Store dataset in S3

**Outputs:**
- `dataset_id`
- `descriptor`

### 6.2 Profiling Service

**Computes:**
- Column distributions
- Missingness patterns
- Summary statistics
- Correlations
- Semantic type guesses
- Time-series trends

**Outputs:**
- Report artifact
- Profile summary JSON

### 6.3 Generator Service

**Supports generative models:**
- CTGAN
- TVAE
- Gaussian Copulas
- (Future) Diffusion models

**Two endpoints:**

#### Train
- **Input:** `dataset_id`, `config`
- **Output:** `generator_id`

#### Sample
- **Input:** `generator_id`, `n_rows`
- **Output:** `dataset_id` (synthetic)

### 6.4 Row Expansion Service

**Techniques:**
- Bootstrapping
- Noise injection
- Cluster-wise sampling

### 6.5 Balancing Service

**Supports:**
- Oversampling
- Undersampling
- SMOTE-like
- GAN-minority augmentation

Returns new balanced dataset.

### 6.6 LLM Column Adder

**Responsibilities:**
- Feature engineering
- Knowledge-driven column creation
- Domain-rule synthesis

**Validation:**
- dtype
- range checks
- logical consistency
- no PII creation

**Outputs:**
- `dataset_id`
- `validation_report`

### 6.7 Outlier Detection Service

**Two modes:**

#### Statistical
- MAD
- Isolation Forest
- LOF
- Per-cell anomaly scoring

#### Logical (LLM)
Detects contradictions:
- "5-year-old patient with 30 years smoking"
- "Negative heart rate"
- "Pregnancy = male"

**Outputs:**
- `outlier_rows`
- `outlier_cells`
- `explanations`

### 6.8 Imputer Service

**Supports:**
- Mean/median/mode
- Multivariate imputation
- Regression imputation
- LLM semantic imputation
- Time-series forward/back fill

**Outputs:**
- new `dataset_id`
- imputation mask

### 6.9 Similarity Evaluator

**Computes:**
- Per-column distance metrics
- Correlation differences
- PCA embedding distance
- Classifier two-sample test (TSTR measure)

**Outputs:**
- `similarity_score`
- `per_column`

### 6.10 Custom Dataset Composer

**Capabilities:**
- Discover datasets
- Align schemas
- Normalize units
- Remove ambiguous columns
- Join/merge/filter
- Produce unified dataset meeting user-defined criteria

**Example:**
"Patients under 60 with diabetes who are smokers."

### 6.11 Privacy Evaluator

**Metrics:**
- Membership inference risk
- Re-identification distance
- Attribute disclosure risk
- Uniqueness-based privacy risk
- Aggregated risk score

**Output:**
- `privacy_risk_score`
- `risk_level`
- `recommendation`

### 6.12 Modeling Service

**Supports:**
- XGBoost
- LightGBM
- CatBoost
- Neural networks (future)

**Outputs:**
- `model_id`
- `metrics`
- `artifact_url`

### 6.13 ACHILLES Dataset Chatbot

**Capabilities:**
- Answer questions about dataset
- Summaries
- Column explanations
- Statistical Q&A
- Automatic chart generation
- Use dataset-grounded tools internally

**Example:**
```
User: "What predicts ICU admission most strongly?"
ACHILLES: "SPO2, age, and respiratory rate. See chart."
```

### 6.14 Visualization Service

**Generates:**
- Histograms
- KDE plots
- Correlation heatmaps
- Pairplots
- Time-series trend charts

**Outputs:**
- PNG/JPG
- Vega-Lite JSON spec

---

## 7. Shared Infrastructure Components

The platform relies on consistent, versioned, governed infrastructure layers that ensure reliability, observability, lineage, and traceability.

### 7.1 Metadata Registry (Postgres)

**This stores:**

#### Table: datasets
- `dataset_id` (UUID, PK)
- `name`
- `modality`
- `row_count`
- `fingerprint`
- `provenance` (JSONB)
- `created_at`, `updated_at`

#### Table: dataset_columns
- `dataset_id`
- `column_name`
- `dtype`
- `semantic_type`
- `stats` (JSONB)

#### Table: jobs
- `job_id`
- `user_id`
- `status`
- `workflow_json`
- `final_outputs` (JSONB)

#### Table: artifacts
- `artifact_id`
- `artifact_type`
- `dataset_id` (optional)
- `s3_url`

### 7.2 Object Store (MinIO / AWS S3)

**Stores:**
- Raw uploaded files
- Processed parquet datasets
- Synthetic dataset outputs
- Generator weights
- Model artifacts
- Visualization images
- Privacy reports

**Naming convention:**
```
s3://datasets/<dataset_id>/data.parquet
s3://artifacts/<artifact_id>/<filename>
```

### 7.3 Message Broker (Redis / RabbitMQ)

**Used for long-running tasks:**
- Generator training
- Model training
- Large dataset joining
- Massive reporting tasks

**Message structure:**
```json
{
  "job_id": "J123",
  "step_id": "s3",
  "tool": "train_generator",
  "args": {...},
  "callback_url": "/v1/callback"
}
```

### 7.4 Vector Database (for ACHILLES)

**Stores dataset embeddings:**
- Column summaries
- Cluster embeddings
- Statistical reports
- Text descriptions

**Vector search is used for:**
- Question grounding
- Context retrieval
- Tool self-selection

### 7.5 Observability Stack

#### Metrics (Prometheus):
- Latency per tool
- Failure rates
- Token usage per LLM call
- Dataset creation rate
- Storage growth

#### Dashboards (Grafana):
- End-to-end request traces
- Memory/CPU for each microservice
- Queue backlog

#### Tracing (OpenTelemetry):
- Span per tool call
- End-to-end job trace
- Root-cause attribution for failures

#### Logs (ELK / CloudWatch):
- Structured JSON logs
- `job_id` + `step_id` tagging
- Error + warning channels

---

## 8. Canonical Data Models

These schemas are binding contracts across all microservices.

### 8.1 DatasetDescriptor Schema
```json
{
  "dataset_id": "string",
  "name": "string",
  "modality": "TABULAR | TIME_SERIES | SENSOR | TEXT",
  "row_count": 0,
  "columns": [
    {
      "name": "string",
      "dtype": "int|float|string|bool|date|datetime|text",
      "semantic_type": "string",
      "cardinality": 0,
      "statistics": {
        "mean": 0,
        "median": 0,
        "std": 0,
        "min": 0,
        "max": 0,
        "unique": 0
      }
    }
  ],
  "provenance": {
    "source": "upload | synthetic | composed | augmented",
    "parents": ["D1", "D2"],
    "timestamp": "ISO8601"
  },
  "fingerprint": "sha256-hash"
}
```

### 8.2 Artifact Schema
```json
{
  "artifact_id": "string",
  "artifact_type": "model | report | plot | generator_weights",
  "dataset_id": "string | null",
  "s3_url": "string",
  "created_at": "timestamp"
}
```

### 8.3 Tool Registry Entry Schema
```json
{
  "name": "profile_dataset",
  "description": "Profiles a dataset and returns statistical summary.",
  "service": "profile-service",
  "endpoint": "/v1/profile",
  "method": "POST",
  "inputs": { "dataset_id": "string" },
  "outputs": {
    "report_id": "string",
    "summary": "object"
  },
  "modalities": ["TABULAR"],
  "timeout": 60,
  "version": "1.0.0"
}
```

### 8.4 Workflow Schema

Workflow generated by Planner must match:
```json
{
  "name": "string",
  "steps": [
    {
      "id": "s1",
      "tool": "string",
      "args": { }
    }
  ],
  "outputs": ["s3.output.dataset_id"]
}
```

### 8.5 Job Status Schema
```json
{
  "job_id": "string",
  "status": "CREATED | RUNNING | SUCCEEDED | FAILED | CANCELLED",
  "steps": [
    {
      "id": "string",
      "tool": "string",
      "status": "string",
      "start_time": "ts",
      "end_time": "ts",
      "logs": ["..."],
      "outputs": {...}
    }
  ],
  "final_outputs": {...}
}
```

---

## 9. Runtime Flow Specifications

### 9.1 Flow A — User Uploads Dataset → Synthetic Generation

1. User uploads dataset
2. Ingestion service returns D0
3. User prompts: "Balance the dataset and generate 50k synthetic rows."
4. Planner outputs workflow: `profile → balance → train_generator → sample`
5. Orchestrator executes steps
6. Synthetic dataset returned: D_synth
7. Privacy evaluator runs automatically

### 9.2 Flow B — Request with No Dataset Provided

**User:** "Create dataset for diabetic smokers under 60."

**Execution:**
1. Planner → discovery-agent
2. Finds relevant source datasets
3. Composer merges, aligns, filters → D_comp
4. Generator trains on composed dataset
5. Synthetic dataset returned

### 9.3 Flow C — LLM Column Engineering

**User:** "Add a risk_score column derived from age, BMI, smoker_status."

**Flow:**
1. Planner selects `add_column_llm`
2. Column-adder service generates column values
3. Service validates data integrity
4. Returns new dataset D_new

### 9.4 Flow D — ACHILLES Chatbot

**User:** "What features best predict ICU admission?"

**Flow:**
1. ACHILLES loads embeddings + summaries
2. Uses statistical + semantic grounding
3. May call profiling/modeling tools internally
4. Returns answer + charts

---

## 10. Error Handling Framework

Errors are typed, structured, and machine-readable.

### 10.1 Planner Errors

| Error | Meaning |
|-------|---------|
| UNKNOWN_TOOL | Tool not in registry |
| INVALID_WORKFLOW | Malformed JSON |
| MISSING_ARGUMENT | Required tool input missing |
| REFERENCE_ERROR | Cannot resolve `{{sX.output.y}}` |

Planner is re-invoked in repair mode when possible.

### 10.2 Orchestrator Errors

| Error | Meaning |
|-------|---------|
| TOOL_TIMEOUT | Microservice exceeded timeout |
| TOOL_EXECUTION_ERROR | Non-200 response |
| DATASET_NOT_FOUND | Missing dataset_id |
| WORKFLOW_ABORTED | Fatal step failure |

### 10.3 Tool Errors

Every tool must return:
```json
{
  "error": {
    "code": "INVALID_ARGUMENT",
    "message": "...",
    "retryable": false
  }
}
```

### 10.4 Safety & Data Errors

- Mixed-type columns
- Impossible values
- PII leakage attempts
- Outlier anomalies
- Schema conflicts

---

## 11. Deployment Architecture

The platform is deployable in phases:
- **MVP:** Docker Compose on EC2
- **Scale:** ECS or Kubernetes
- **Enterprise:** Multi-cluster, GPU pools, auto-scaling, Canary deploys

### 11.1 MVP Deployment (Docker on EC2)

**Components:**
- `frontend` → React/Next.js
- `orchestrator` → FastAPI
- `microservices/*` → Each tool as its own container
- `postgres` → RDS
- `redis` → queue
- `minio` → S3-compatible store

**Advantages:**
- Low overhead
- Simple debugging
- Easy iteration

### 11.2 Production Deployment (ECS / Kubernetes)

**Required components:**
- Ingress (ALB/Istio)
- Deployments for each tool
- Horizontal Pod Autoscaler based on latency or queue length
- KEDA for auto-scaling on Redis/RabbitMQ backlog
- Persistent storage for Postgres + S3
- GPU-enabled nodes for generative models (future)

### 11.3 Observability Requirements

- Traces for each workflow step
- Structured logging
- LLM token usage monitoring
- Tool-specific SLO dashboards
- Privacy risk event alerts

---

## 12. Performance Requirements

### Orchestrator:
- Handle 100+ concurrent jobs
- Sub-500ms overhead per step

### Microservices:

| Service | Requirement |
|---------|-------------|
| profile | < 3 seconds for <100k rows |
| balance | < 3 seconds |
| generator sample | < 5 seconds for 50k rows |
| generator train | async; no strict SLA |
| model train | async; must stream logs |

### UI:
- Streaming responses in < 300ms
- File upload < 5 seconds for 100 MB

---

## 13. Security Architecture

Security is first-class and mandatory.

### 13.1 Authentication

- User JWT tokens
- API keys for service → service
- Role-based privileges

**Roles:**
- analyst
- data_scientist
- admin

### 13.2 Authorization Matrix

| Action | Analyst | Data Scientist | Admin |
|--------|---------|----------------|-------|
| Upload dataset | ✔ | ✔ | ✔ |
| Trigger workflow | ✔ | ✔ | ✔ |
| Delete dataset | ❌ | ✔ | ✔ |
| View system metrics | ❌ | ❌ | ✔ |

### 13.3 PII Handling

- Automatic PII detection
- Masked columns by default
- LLM-safe sampling required
- No raw row values sent to LLM tools
- PII flagged in descriptor

### 13.4 Privacy Evaluator Enforcement

If synthetic dataset exceeds risk threshold:
- export = blocked
- workflow = marked_as_sensitive

### 13.5 Logging Requirements

Logs MUST NOT contain:
- Raw data rows
- Sensitive column values
- Personally identifiable text

---

## 14. Tool Interface Contracts (Critical)

All tools MUST conform to this exact interface.

### 14.1 HTTP Request Contract
```
POST /v1/<tool>
{
  "args": {...},
  "context": {
    "job_id": "J123",
    "step_id": "s2",
    "user_id": "U1",
    "dataset_id": "D1"
  }
}
```

### 14.2 Success Response
```json
{
  "output": {...},
  "logs": ["..."],
  "warnings": ["..."]
}
```

### 14.3 Error Response
```json
{
  "error": {
    "code": "INVALID_ARGUMENT",
    "message": "Column age must be numeric.",
    "retryable": false
  }
}
```

### 14.4 Idempotency Rules

- Same inputs → deterministic outputs
- For LLM-based tools, seed must be logged

---

## 15. Testing Strategy

A multi-layer test suite ensures correctness.

### 15.1 Unit Tests

Each microservice must include:
- Input validation tests
- Output schema tests
- Error condition tests
- Boundary tests

### 15.2 Integration Tests

Simulate orchestrator → service execution:
- Tool call success path
- Tool call failure injection
- Multi-step workflow execution
- Missing dataset_id errors
- Timeout behavior

### 15.3 End-to-End Tests

Simulate full user journeys:

#### Example E2E Test 1

**Prompt:** "Create synthetic dataset of 10k diabetic smokers."

**Checks:**
- composer selected
- generator trains
- synthetic dataset produced
- privacy report included

#### Example E2E Test 2

**Prompt:** "Add severity_score column."

**Checks:**
- column added
- dtype validated
- no logical contradictions

#### Example E2E Test 3

**Prompt:** "Which variables correlate with mortality?"

**Checks:**
- ACHILLES returns grounded results
- Optional charts generated

### 15.4 Golden Dataset Suite

Includes:
- Balanced dataset
- Imbalanced dataset
- High-cardinality categorical
- Sparse dataset
- Time-series dataset
- Sensor waveform dataset
- Mixed-type failure cases

---

## 16. Edge Cases & Failure Modes

### 16.1 Dataset Issues

- **Empty dataset** → fail with EMPTY_DATASET
- **1-row dataset** → skip generator training
- **Mixed-type columns** → ingestion must coerce or fail
- **Very wide dataset (>2000 columns)** → disable LLM column adder; ACHILLES uses chunked schema

### 16.2 Planner Failures

- Unknown tool
- Invalid schema
- Missing args
- Unresolvable references

Planner enters repair mode.

### 16.3 Orchestrator Failures

- Tool timeout → retry
- Tool crash → fail step
- Missing dataset → stop workflow
- Invalid output schema → fail

### 16.4 Tool Failures

Every tool must support:
- deterministic errors
- structured messages
- retryable flags
- schema mismatch detection

---

## 17. Scalability Roadmap

### 17.1 Multi-Agent Expansion

Future: planner spawns specialized sub-agents.

**Examples:**
- Feature engineering agent
- Report generation agent
- Synthetic strategy planner agent

### 17.2 Kubernetes Migration

- HPA
- KEDA queue scaling
- Node pools for GPU tasks
- Istio canary routing
- Observability mesh

### 17.3 Advanced Generative Models

**Future:**
- Diffusion models for tabular
- Transformers for structured text
- Foundation models for multi-table synthetic data

---

## 18. Documentation Requirements

### Every tool must include:
- Overview
- Input schema
- Output schema
- Example calls
- Error modes

### Platform docs must include:
- Developer onboarding
- Planner prompt engineering guide
- Tool registry maintenance guide
- Multi-tenant architecture guidance
- Privacy & compliance handbook

---

## 19. Appendices

### 19.1 Appendix A — Example Tool Registry Entries

#### Profile Tool
```json
{
  "name": "profile_dataset",
  "service": "profile-service",
  "endpoint": "/v1/profile",
  "inputs": { "dataset_id": "string" },
  "outputs": {
    "report_id": "string",
    "summary": "object"
  },
  "modalities": ["TABULAR"],
  "timeout": 60
}
```

#### Balancing Tool
```json
{
  "name": "balance_dataset",
  "service": "balancing-service",
  "endpoint": "/v1/balance",
  "inputs": {
    "dataset_id": "string",
    "target_column": "string",
    "strategy": "oversample | smote | gan"
  },
  "outputs": { "dataset_id": "string" }
}
```

#### Column Adder Tool
```json
{
  "name": "add_column_llm",
  "service": "column-adder",
  "endpoint": "/v1/add",
  "inputs": {
    "dataset_id": "string",
    "column_name": "string",
    "prompt": "string"
  },
  "outputs": {
    "dataset_id": "string",
    "validation": "object"
  }
}
```

### 19.2 Appendix B — Planner Prompt Template

```
You are the Workflow Planner. Convert user intent into a JSON workflow.

RULES:
1. Only use tools from the tool registry.
2. Output valid JSON with: name, steps, outputs.
3. Steps must have id, tool, args.
4. All args must match tool input schema.
5. Use {{sX.output.Y}} format for references.
6. Do NOT invent new tools or fields.
7. Keep workflow minimal and logically ordered.
8. If no dataset is provided, use discovery and composer.
9. Never output natural language outside JSON.
```

### 19.3 Appendix C — Error Codes

| Code | Meaning |
|------|---------|
| INVALID_ARGUMENT | Tool input schema mismatch |
| DATASET_NOT_FOUND | Dataset missing in registry |
| UNKNOWN_TOOL | Planner referenced invalid tool |
| INVALID_WORKFLOW | Workflow JSON invalid |
| TOOL_EXECUTION_ERROR | Microservice crash |
| TIMEOUT | Step exceeded runtime |
| PRIVACY_RISK_HIGH | Synthetic dataset unsafe |
| MODEL_DIVERGENCE | Model training failure |

---

## 20. Glossary

| Term | Definition |
|------|------------|
| Orchestrator | Executes workflows defined by AI planner |
| Planner | LLM that converts natural language → workflow JSON |
| Tool | Microservice implementing a data operation |
| DatasetDescriptor | Canonical schema & metadata for datasets |
| Artifact | Model, visualization, report, or generator file |
| ACHILLES | Dataset-grounded Q&A chatbot |
| Synthetic Data | Artificial data produced by models |
| Privacy Risk | Likelihood of re-identification |

---

## 21. Conclusion

This PRD defines the complete architectural, operational, security, and engineering specifications required to build the Genuity Data Copilot, a fully agentic AI platform unifying data manipulation, generation, analysis, and governance.

It is designed for:
- **Scalability**
- **Modularity**
- **Strong privacy guarantees**
- **Enterprise reliability**
- **Easy extensibility**
- **Long-term AI-agent autonomy**