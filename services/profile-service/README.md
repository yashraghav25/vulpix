# Profile Service

## Purpose

Statistical profiling and exploratory data analysis using the Genuity library.

## Features

- Comprehensive data profiling (distributions, correlations, statistics)
- Missing value analysis
- Outlier detection
- Data quality scoring
- Column relationships and correlations
- Automated insights generation

## API Endpoints

### `POST /v1/profile`
Profile a dataset.

**Request**:
```json
{
  "dataset_id": "uuid",
  "include_correlations": true,
  "include_outliers": true
}
```

**Response**:
```json
{
  "dataset_id": "uuid",
  "profile_id": "prof_uuid",
  "summary": {
    "row_count": 1000,
    "column_count": 15,
    "missing_cells": 50,
    "duplicates": 5
  },
  "columns": [...],
  "correlations": {...},
  "outliers": {...},
  "quality_score": 0.95
}
```

### `GET /v1/profiles/{profile_id}`
Get saved profile.

## Usage

Leverages genuity.TabularPreprocessor for column detection and statistical analysis.
