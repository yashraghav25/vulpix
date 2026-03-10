"""Shared storage utility for local filesystem and S3"""
import os
from pathlib import Path
from typing import Optional
import pandas as pd
import boto3
from .data_utils import load_dataframe_from_content


class StorageManager:
    """Unified storage manager supporting local filesystem and S3"""
    
    def __init__(self):
        """Initialize storage based on environment configuration"""
        self.storage_type = os.getenv('STORAGE_TYPE', 'local')
        
        if self.storage_type == 'local':
            self.base_path = Path(os.getenv('LOCAL_STORAGE_PATH', './data'))
            self.base_path.mkdir(parents=True, exist_ok=True)
            
            # Create subdirectories
            (self.base_path / 'datasets').mkdir(exist_ok=True)
            (self.base_path / 'generators').mkdir(exist_ok=True)
            (self.base_path / 'models').mkdir(exist_ok=True)
            (self.base_path / 'visualizations').mkdir(exist_ok=True)
        
        elif self.storage_type == 's3':
            self.s3_client = boto3.client(
                's3',
                endpoint_url=os.getenv('S3_ENDPOINT_URL'),
                aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
                aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY')
            )
            self.bucket_name = os.getenv('S3_BUCKET', 'genuity-data')
            self._ensure_bucket_exists()
    
    def _ensure_bucket_exists(self):
        """Create S3 bucket if it doesn't exist"""
        try:
            self.s3_client.head_bucket(Bucket=self.bucket_name)
        except:
            self.s3_client.create_bucket(Bucket=self.bucket_name)
    
    def save_dataframe(self, df: pd.DataFrame, path: str) -> str:
        """
        Save DataFrame to storage
        
        Args:
            df: DataFrame to save
            path: Relative path (e.g., 'datasets/uuid/data.parquet')
        
        Returns:
            Full storage path
        """
        if self.storage_type == 'local':
            full_path = self.base_path / path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            
            ext = full_path.suffix.lower()
            if ext == '.parquet':
                df.to_parquet(full_path, index=False)
            elif ext in ['.xlsx', '.xls']:
                df.to_excel(full_path, index=False)
            else:
                df.to_csv(full_path, index=False)
                
            return str(full_path)
        
        else:  # s3
            import io
            buffer = io.BytesIO()
            ext = str(path).split('.')[-1].lower() if '.' in str(path) else 'csv'
            
            if ext == 'parquet':
                df.to_parquet(buffer, index=False)
            elif ext in ['xlsx', 'xls']:
                df.to_excel(buffer, index=False)
            else:
                str_buffer = io.StringIO()
                df.to_csv(str_buffer, index=False)
                buffer.write(str_buffer.getvalue().encode('utf-8'))
                
            buffer.seek(0)
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=path,
                Body=buffer.getvalue()
            )
            return f"s3://{self.bucket_name}/{path}"
    
    def load_dataframe(self, path: str) -> pd.DataFrame:
        """
        Load DataFrame from storage
        
        Args:
            path: Relative path or full S3 path
        
        Returns:
            DataFrame
        """
        if self.storage_type == 'local':
            full_path = self.base_path / path
            with open(full_path, 'rb') as f:
                content = f.read()
            return load_dataframe_from_content(content, str(full_path))
        
        else:  # s3
            import io
            # Remove s3:// prefix if present
            if path.startswith('s3://'):
                path = path.replace(f's3://{self.bucket_name}/', '')
            
            obj = self.s3_client.get_object(Bucket=self.bucket_name, Key=path)
            return load_dataframe_from_content(obj['Body'].read(), path)
    
    def save_file(self, source_path: str, dest_path: str) -> str:
        """
        Save file to storage
        
        Args:
            source_path: Local file path to upload
            dest_path: Relative destination path
        
        Returns:
            Full storage path
        """
        if self.storage_type == 'local':
            full_path = self.base_path / dest_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            
            import shutil
            shutil.copy2(source_path, full_path)
            return str(full_path)
        
        else:  # s3
            self.s3_client.upload_file(source_path, self.bucket_name, dest_path)
            return f"s3://{self.bucket_name}/{dest_path}"
    
    def load_file(self, path: str, dest_path: str) -> str:
        """
        Load file from storage to local path
        
        Args:
            path: Relative storage path
            dest_path: Local destination path
        
        Returns:
            Local file path
        """
        if self.storage_type == 'local':
            source_path = self.base_path / path
            
            import shutil
            shutil.copy2(source_path, dest_path)
            return dest_path
        
        else:  # s3
            if path.startswith('s3://'):
                path = path.replace(f's3://{self.bucket_name}/', '')
            
            self.s3_client.download_file(self.bucket_name, path, dest_path)
            return dest_path
    
    def save_json(self, data: dict, path: str) -> str:
        """
        Save JSON data to storage
        
        Args:
            data: Dictionary to save as JSON
            path: Relative path
        
        Returns:
            Full storage path
        """
        import json
        
        if self.storage_type == 'local':
            full_path = self.base_path / path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(full_path, 'w') as f:
                json.dump(data, f, indent=2, default=str)
            
            return str(full_path)
        
        else:  # s3
            json_str = json.dumps(data, indent=2, default=str)
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=path,
                Body=json_str.encode()
            )
            return f"s3://{self.bucket_name}/{path}"
    
    def load_json(self, path: str) -> dict:
        """
        Load JSON from storage
        
        Args:
            path: Relative storage path
        
        Returns:
            Dictionary
        """
        import json
        
        if self.storage_type == 'local':
            full_path = self.base_path / path
            with open(full_path, 'r') as f:
                return json.load(f)
        
        else:  # s3
            if path.startswith('s3://'):
                path = path.replace(f's3://{self.bucket_name}/', '')
            
            obj = self.s3_client.get_object(Bucket=self.bucket_name, Key=path)
            return json.loads(obj['Body'].read().decode())
    
    def save_bytes(self, data: bytes, path: str, content_type: str = 'application/octet-stream') -> str:
        """
        Save bytes to storage
        
        Args:
            data: Bytes to save
            path: Relative path
            content_type: MIME type
        
        Returns:
            Full storage path
        """
        if self.storage_type == 'local':
            full_path = self.base_path / path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(full_path, 'wb') as f:
                f.write(data)
            
            return str(full_path)
        
        else:  # s3
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=path,
                Body=data,
                ContentType=content_type
            )
            return f"s3://{self.bucket_name}/{path}"
    
    def exists(self, path: str) -> bool:
        """Check if path exists in storage"""
        if self.storage_type == 'local':
            return (self.base_path / path).exists()
        else:  # s3
            try:
                self.s3_client.head_object(Bucket=self.bucket_name, Key=path)
                return True
            except:
                return False
    
    def get_path(self, path: str) -> str:
        """Get full storage path"""
        if self.storage_type == 'local':
            return str(self.base_path / path)
        else:
            return f"s3://{self.bucket_name}/{path}"


# Global storage instance
_storage = None

def get_storage() -> StorageManager:
    """Get or create global storage instance"""
    global _storage
    if _storage is None:
        _storage = StorageManager()
    return _storage
