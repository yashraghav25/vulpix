# Architecture

## System Overview

Genuity Data Copilot is designed as a modular, agentic system where an LLM Planner orchestrates independent microservices to achieve complex data tasks.

### Core Components

- **LLM Planner**: Converts user prompts into structured JSON workflows.
- **Orchestrator**: Executes workflows, manages state, retries, and error handling.
- **Tool Microservices**: Independent, stateless services for specific tasks (Ingestion, Profiling, Generation, etc.).
- **Shared Infrastructure**:
    - **Postgres**: Metadata registry (datasets, jobs, artifacts).
    - **S3/MinIO**: Object storage for large datasets and models.
    - **Redis/RabbitMQ**: Message broker for async tasks.
    - **VectorDB**: For ACHILLES chatbot context.

## Data Flow

1.  **User Request**: User sends a natural language prompt via the UI.
2.  **Planning**: The LLM Planner analyzes the request, consults the Tool Registry, and generates a DAG workflow.
3.  **Execution**: The Orchestrator validates the workflow and executes steps sequentially or in parallel.
4.  **Microservices**: Each step invokes a specific microservice (e.g., `profile-service`, `generator-service`).
5.  **Persistence**: Intermediate and final results are stored in S3, with metadata in Postgres.
6.  **Response**: The Orchestrator returns the final result (dataset ID, report, etc.) to the UI.

## Microservices

- **Ingestion**: File upload, schema inference.
- **Profiling**: Statistical analysis, distributions.
- **Generator**: Train and sample generative models.
- **Balancing**: SMOTE, over/under-sampling.
- **Imputer**: Missing value handling.
- **Outlier Detector**: Statistical and logical anomaly detection.
- **Privacy Evaluator**: Risk scoring and PII checks.
- **ACHILLES**: Chatbot for dataset interaction.

## Canonical Data Models

See `libs/common/src/common/dataset_descriptor.py` for the core data structures.
