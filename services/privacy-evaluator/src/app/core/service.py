"""Privacy evaluation service using Genuity"""
import os
import pandas as pd
import numpy as np
from typing import Dict, Any
import boto3
import genuity


class PrivacyEvaluatorService:
    """Evaluate privacy risks of synthetic data using Genuity"""
    
    def __init__(self):
        """Initialize service"""
        license_key = os.getenv("GENUITY_LICENSE_KEY")
        if not license_key:
            raise ValueError("GENUITY_LICENSE_KEY not set")
        
        try:
            genuity.activate_license(license_key)
        except Exception as e:
            raise RuntimeError(f"Failed to activate Genuity: {e}")
        
        # S3 client
        self.s3_client = boto3.client(
            's3',
            endpoint_url=os.getenv('S3_ENDPOINT_URL', 'http://localhost:9000'),
            aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID', 'minioadmin'),
            aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY', 'minioadmin')
        )
        self.bucket_name = os.getenv('S3_BUCKET', 'genuity-data')
    
    def load_dataset(self, dataset_id: str) -> pd.DataFrame:
        """Load dataset from S3"""
        import io
        parquet_key = f"datasets/{dataset_id}/data.parquet"
        buffer = io.BytesIO()
        self.s3_client.download_fileobj(self.bucket_name, parquet_key, buffer)
        buffer.seek(0)
        return pd.read_parquet(buffer)
    
    def evaluate_privacy(
        self,
        real_dataset_id: str,
        synthetic_dataset_id: str
    ) -> Dict[str, Any]:
        """
        Evaluate privacy risks using Genuity evaluation framework
        
        Args:
            real_dataset_id: Original dataset ID
            synthetic_dataset_id: Synthetic dataset ID
        
        Returns:
            Privacy metrics and risk assessment
        """
        # Load datasets
        real_df = self.load_dataset(real_dataset_id)
        synthetic_df = self.load_dataset(synthetic_dataset_id)
        
        # Use Genuity's evaluation framework
        metrics = genuity.evaluate_synthetic_data(
            real_data=real_df,
            synthetic_data=synthetic_df,
            metrics=['privacy', 'statistical', 'utility']
        )
        
        # Compute risk score (0-1, higher = more risk)
        privacy_score = self._compute_privacy_score(metrics)
        
        # Risk level categorization
        if privacy_score < 0.3:
            risk_level = 'low'
            recommendation = 'Safe to share'
        elif privacy_score < 0.6:
            risk_level = 'medium'
            recommendation = 'Review before sharing'
        else:
            risk_level = 'high'
            recommendation = 'Not recommended for sharing'
        
        return {
            'privacy_score': privacy_score,
            'risk_level': risk_level,
            'recommendation': recommendation,
            'metrics': metrics,
            'real_dataset_id': real_dataset_id,
            'synthetic_dataset_id': synthetic_dataset_id
        }
    
    def _compute_privacy_score(self, metrics: Dict[str, Any]) -> float:
        """
        Compute aggregate privacy risk score from metrics
        
        Lower score = better privacy
        """
        # Extract privacy-related metrics
        privacy_metrics = metrics.get('privacy', {})
        
        # Simple aggregation (would need actual metric keys from genuity)
        # This is a placeholder - actual implementation depends on genuity's metric structure
        risk_factors = []
        
        # Example: membership inference risk, re-identification risk, etc.
        for key, value in privacy_metrics.items():
            if isinstance(value, (int, float)):
                risk_factors.append(float(value))
        
        if risk_factors:
            return min(1.0, max(0.0, np.mean(risk_factors)))
        else:
            return 0.5  # Unknown, assume medium risk
