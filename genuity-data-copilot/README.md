# Genuity Data Copilot

Genuity Data Copilot is a fully agentic, LLM-driven data engineering and synthetic data automation platform. It converts natural language instructions into structured workflows and executes them using modular microservices.

## Core Capabilities

- **Synthetic Data Generation**: Create high-fidelity synthetic data using state-of-the-art generative models (CTGAN, TVAE, etc.).
- **Data Engineering**: Automated balancing, imputation, outlier detection, and feature engineering.
- **Agentic Workflow**: LLM Planner converts natural language to executable workflows.
- **Privacy & Governance**: Built-in privacy evaluation, PII detection, and audit logging.
- **ACHILLES Chatbot**: Dataset-grounded Q&A and visualization.

## Architecture

The system follows a microservices architecture with a central Orchestrator and LLM Planner.

```mermaid
graph TD
    User[User] --> UI[Chat UI]
    UI --> Orch[Orchestrator]
    Orch --> Planner[LLM Planner]
    Planner --> Registry[Tool Registry]
    Orch --> Services[Microservices Layer]
    Services --> Ingestion
    Services --> Generator
    Services --> Profiler
    Services --> Privacy
    Services --> ...
    Services --> Infra[Shared Infra: Postgres, S3, Redis]
```

See [ARCHITECTURE.md](./ARCHITECTURE.md) for details.

## Getting Started

### Prerequisites

- Docker & Docker Compose
- Python 3.10+
- Node.js 18+ (for Web UI)

### Quick Start

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/genuity/data-copilot.git
    cd genuity-data-copilot
    ```

2.  **Setup environment:**
    ```bash
    cp .env.example .env
    # Edit .env with your API keys (OpenAI, AWS, etc.)
    ```

3.  **Start the platform:**
    ```bash
    ./scripts/start_local.sh
    ```

4.  **Access the UI:**
    Open [http://localhost:3000](http://localhost:3000)

## Documentation

- [Architecture](./ARCHITECTURE.md)
- [Contributing](./CONTRIBUTING.md)
- [Security](./SECURITY.md)
- [Roadmap](./ROADMAP.md)

## License

MIT
