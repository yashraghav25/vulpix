# Security Policy

## Core Principles

1.  **Privacy First**: All datasets are evaluated for privacy risks (re-identification, membership inference).
2.  **Data Sovereignty**: Raw data never leaves the secure execution environment.
3.  **Sanitization**: LLM prompts are sanitized to prevent data leakage.
4.  **Access Control**: Role-based access control (RBAC) for all resources.

## Authentication

- All services require authentication via API tokens or JWTs.
- Internal service-to-service communication is secured via mTLS or internal network isolation.

## PII Handling

- The **Ingestion Service** and **Privacy Evaluator** automatically scan for PII.
- PII is redacted or tokenized before being passed to LLM-based components (unless explicitly authorized for local models).

## Reporting Vulnerabilities

Please report security issues to security@genuity.ai.
