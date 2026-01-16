"""Core business logic for Ingestion Service using Genuity library"""
import os
import hashlib
import uuid
from typing import Dict, Any, Tuple
from pathlib import Path
import pandas as pd
from datetime import datetime
import genuity
import sys
import requests
import json
from fastapi.encoders import jsonable_encoder

# Add libs to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.storage import get_storage

from ..models.schemas import ColumnMetadata, DatasetMetadata, ColumnType


class IngestionService:
    """Service for ingesting and preprocessing datasets using Genuity"""

    def __init__(self):
        """Initialize service with Genuity activation and storage manager"""
        # Activate Genuity license
        license_key = os.getenv("GENUITY_LICENSE_KEY")
        if not license_key:
            raise ValueError("GENUITY_LICENSE_KEY environment variable not set")

        try:
            genuity.activate_license(license_key)
        except Exception as e:
            print(f"WARNING: Failed to activate Genuity license: {e}")
            # Continue anyway for testing/offline scenarios

        # Initialize storage manager (works with local or S3)
        self.storage = get_storage()

    def read_file(self, file_path: str, file_extension: str) -> pd.DataFrame:
        """Read uploaded file into DataFrame"""
        if file_extension == '.csv':
            return pd.read_csv(file_path)
        elif file_extension == '.parquet':
            return pd.read_parquet(file_path)
        elif file_extension in ['.xlsx', '.xls']:
            return pd.read_excel(file_path)
        else:
            raise ValueError(f"Unsupported file format: {file_extension}")

    def infer_schema(self, df: pd.DataFrame) -> Tuple[Dict[str, Any], genuity.TabularPreprocessor]:
        """
        Infer schema and column types using Genuity TabularPreprocessor

        Returns:
            Tuple of (schema_dict, fitted_preprocessor)
        """
        # Create preprocessor for schema inference
        preprocessor = genuity.TabularPreprocessor(
            cardinality_ratio_threshold=100000,
            handle_datetime=True,
            verbose=False
        )

        # Fit to get column classifications
        result = preprocessor.fit_transform(df)

        # Get column info from preprocessor
        column_info = preprocessor.get_column_info()

        # Build column metadata
        columns = []
        for col in df.columns:
            dtype = str(df[col].dtype)
            nunique = df[col].nunique()
            missing_count = int(df[col].isna().sum())
            missing_pct = (missing_count / len(df)) * 100

            # Determine semantic type from preprocessor classification
            if col in column_info.get('continuous_columns', []):
                semantic_type = ColumnType.CONTINUOUS
                stats = {
                    'mean': float(df[col].mean()) if pd.notna(df[col].mean()) else None,
                    'median': float(df[col].median()) if pd.notna(df[col].median()) else None,
                    'std': float(df[col].std()) if pd.notna(df[col].std()) else None,
                    'min': float(df[col].min()) if pd.notna(df[col].min()) else None,
                    'max': float(df[col].max()) if pd.notna(df[col].max()) else None,
                }
            elif col in column_info.get('categorical_columns', []):
                semantic_type = ColumnType.CATEGORICAL
                stats = {
                    'top_values': df[col].value_counts().head(10).to_dict()
                }
            elif col in column_info.get('binary_columns', []):
                semantic_type = ColumnType.BINARY
                stats = {
                    'value_counts': df[col].value_counts().to_dict()
                }
            elif col in column_info.get('datetime_columns', []):
                semantic_type = ColumnType.DATETIME
                stats = {
                    'min': str(df[col].min()),
                    'max': str(df[col].max())
                }
            else:
                # Check if text
                if dtype == 'object' and df[col].astype(str).str.len().mean() > 100:
                    semantic_type = ColumnType.TEXT
                    stats = {
                        'avg_length': float(df[col].astype(str).str.len().mean())
                    }
                else:
                    semantic_type = ColumnType.CATEGORICAL
                    stats = {}

            columns.append(ColumnMetadata(
                name=col,
                dtype=dtype,
                semantic_type=semantic_type,
                nunique=nunique,
                missing_count=missing_count,
                missing_percentage=round(missing_pct, 2),
                statistics=stats
            ))

        schema = {
            'columns': columns,
            'row_count': len(df),
            'column_count': len(df.columns),
            'column_info': column_info
        }

        return schema, preprocessor

    def compute_fingerprint(self, df: pd.DataFrame) -> str:
        """Compute dataset fingerprint using SHA256 hash"""
        # Use column names, dtypes, and shape for fingerprint
        fingerprint_data = f"{df.columns.tolist()}_{df.dtypes.tolist()}_{df.shape}"
        return hashlib.sha256(fingerprint_data.encode()).hexdigest()[:16]

    def store_dataset(
        self,
        df: pd.DataFrame,
        dataset_id: str,
        preprocessor: genuity.TabularPreprocessor
    ) -> str:
        """
        Store dataset and preprocessor in storage

        Returns:
            Storage path to stored dataset
        """
        # Store DataFrame
        data_path = f"datasets/{dataset_id}/data.csv"
        storage_path = self.storage.save_dataframe(df, data_path)

        # Save and store preprocessor
        import tempfile
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix='.joblib', delete=False) as tmp:
                preprocessor.save_preprocessor(tmp.name)
                tmp_path = tmp.name
            # File is closed here

            preprocessor_path = f"datasets/{dataset_id}/preprocessor.joblib"
            self.storage.save_file(tmp_path, preprocessor_path)
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

        return storage_path

    def process_upload(
        self,
        file_path: str,
        filename: str,
        dataset_name: str = None,
        user_id: str = None
    ) -> DatasetMetadata:
        """
        Process uploaded file through ingestion pipeline

        Steps:
        1. Read file into DataFrame
        2. Infer schema using Genuity
        3. Compute fingerprint
        4. Store in object storage
        5. Return metadata
        """
        # Generate dataset ID
        dataset_id = str(uuid.uuid4())

        # Get file extension
        file_extension = Path(filename).suffix.lower()

        # Read file
        df = self.read_file(file_path, file_extension)

        # Infer schema and get preprocessor
        schema, preprocessor = self.infer_schema(df)

        # Compute fingerprint
        fingerprint = self.compute_fingerprint(df)

        # Store dataset and preprocessor
        storage_path = self.store_dataset(df, dataset_id, preprocessor)

        # Get file size
        file_size = os.path.getsize(file_path)

        # Create metadata
        metadata = DatasetMetadata(
            dataset_id=dataset_id,
            name=dataset_name or filename,
            row_count=schema['row_count'],
            column_count=schema['column_count'],
            columns=schema['columns'],
            storage_path=storage_path,
            file_size_bytes=file_size,
            created_at=datetime.utcnow(),
            fingerprint=fingerprint,
            provenance={
                'source': 'upload',
                'user_id': user_id,  # Store user_id in provenance
                'filename': filename,
                'file_extension': file_extension,
                'timestamp': datetime.utcnow().isoformat()
            }
        )

        # Register with Catalog Service
        try:
            catalog_base_url = os.getenv("CATALOG_URL", "http://localhost:8008/v1").rstrip('/')
            catalog_url = f"{catalog_base_url}/datasets"
            
            # Convert DatasetMetadata to dict
            payload = jsonable_encoder(metadata)
            # Map fields if necessary (DatasetMetadata roughly matches Catalog DatasetCreate)
            # Map fields
            payload['id'] = payload.pop('dataset_id')
            payload['size_bytes'] = payload.pop('file_size_bytes')

            # Helper to map ColumnMetadata for Catalog
            # Ingestion ColumnMetadata has 'semantic_type' enum, Catalog uses 'dtype' string mostly?
            # Actually Catalog Schema:
            # class ColumnCreate(BaseModel):
            #    name: str
            #    dtype: str
            #    is_pii: bool = False
            #    stats: Dict[str, Any] = {}

            # We need to reshape columns list
            catalog_cols = []
            for col in metadata.columns:
                catalog_cols.append({
                    "name": col.name,
                    "dtype": col.dtype,
                    "is_pii": False, # Todo: Add PII detection
                    "stats": col.statistics or {}
                })
            payload['columns'] = catalog_cols

            # ID is already set

            print(f"Sending metadata to {catalog_url}...")
            response = requests.post(catalog_url, json=payload, timeout=5)
            print(f"Catalog response: {response.status_code} - {response.text}")

            if response.status_code == 200:
                print(f"Dataset registered with catalog: {dataset_id}")
            else:
                print(f"Failed to register with catalog: {response.text}")
        except Exception as e:
            print(f"Warning: Could not contact Catalog Service at {catalog_url}: {e}")

        return metadata

    def get_dataset(self, dataset_id: str) -> pd.DataFrame:
        """Load dataset from storage"""
        data_path = f"datasets/{dataset_id}/data.csv"
        return self.storage.load_dataframe(data_path)

    def get_preprocessor(self, dataset_id: str) -> genuity.TabularPreprocessor:
        """Load preprocessor from storage"""
        import tempfile
        
        preprocessor_path = f"datasets/{dataset_id}/preprocessor.joblib"
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix='.joblib', delete=False) as tmp:
                self.storage.load_file(preprocessor_path, tmp.name)
                tmp_path = tmp.name
            # File is closed here
            
            preprocessor = genuity.TabularPreprocessor.load_preprocessor(tmp_path)
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

        return preprocessor
