# Ingestion Service

## Purpose

The Ingestion Service handles data upload, schema inference, and initial preprocessing using the Genuity library.

## Features

- Upload CSV/Parquet/Excel files
- Automatic schema inference (continuous/categorical/datetime detection)
- Data validation and quality checks
- TabularPreprocessor integration
- Register dataset metadata in catalog
- Store datasets in object storage (MinIO/S3)

## API Endpoints

### `POST /v1/upload`
Upload a dataset file.

**Request**:
- `multipart/form-data`
- `file`: Dataset file (CSV, Parquet, Excel)
- `name` (optional): Dataset name
- `metadata` (optional): Additional metadata JSON

**Response**:
```json
{
  "dataset_id": "uuid",
  "name": "my_dataset",
  "row_count": 1000,
  "column_count": 15,
  "columns": [
    {
      "name": "age",
      "dtype": "int64",
      "semantic_type": "continuous",
      "nunique": 50,
      "missing_count": 0
    }
  ],
  "storage_path": "s3://datasets/uuid/data.parquet"
}
```

### `GET /v1/datasets/{dataset_id}`
Get dataset metadata.

### `GET /v1/datasets`
List all datasets.

## Usage with Genuity

```python
import genuity
genuity.activate_license(os.getenv("GENUITY_LICENSE_KEY"))

preprocessor = genuity.TabularPreprocessor()
result = preprocessor.fit_transform(df)
```

## Environment Variables

- `GENUITY_LICENSE_KEY`: Genuity library license
- `S3_ENDPOINT_URL`: MinIO/S3 endpoint
- `S3_BUCKET`: Storage bucket name
- `POSTGRES_URL`: Database connection string
