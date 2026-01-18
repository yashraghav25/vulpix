"""Core logic for Profile Service - Synced with Data Service"""
import os
import io
import logging
import requests
import pandas as pd
import numpy as np
from typing import Dict, Any, List

import genuity

logger = logging.getLogger(__name__)


class ProfileService:
    """Profile and evaluate datasets - uses GCS URLs"""
    
    def __init__(self):
        self._activate_license()
        
    def _activate_license(self):
        key = os.getenv("GENUITY_LICENSE_KEY")
        if key:
            try:
                genuity.activate_license(key)
            except Exception as e:
                logger.warning(f"Genuity license activation failed: {e}")

    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = requests.get(dataset_url, timeout=120)
            response.raise_for_status()
            return pd.read_csv(io.StringIO(response.text))
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")

    def profile_dataset(self, dataset_url: str) -> Dict[str, Any]:
        """
        Generate comprehensive profile/statistics of a dataset.
        Downloads from GCS URL, returns stats for orchestrator.
        
        Returns: row_count, column_count, pii_detected, missing_percentage, etc.
        """
        df = self._download_dataset(dataset_url)
        
        logger.info(f"Profiling dataset: {len(df)} rows, {len(df.columns)} columns")
        
        # 1. Basic Stats
        row_count = len(df)
        column_count = len(df.columns)
        
        # 2. Missing values analysis
        total_cells = row_count * column_count
        total_missing = df.isna().sum().sum()
        missing_percentage = (total_missing / total_cells * 100) if total_cells > 0 else 0.0
        
        # 3. PII Scan (heuristic + Genuity if available)
        pii_cols = self._detect_pii_columns(df)
        
        # 4. Column details
        columns = []
        for col in df.columns:
            col_info = {
                "name": col,
                "dtype": str(df[col].dtype),
                "null_count": int(df[col].isnull().sum()),
                "null_pct": round(df[col].isnull().sum() / row_count * 100, 2) if row_count > 0 else 0,
                "unique_count": int(df[col].nunique()),
                "is_pii": col in pii_cols
            }
            
            # Add stats for numeric columns
            if pd.api.types.is_numeric_dtype(df[col]):
                col_info["mean"] = float(df[col].mean()) if not df[col].isna().all() else None
                col_info["std"] = float(df[col].std()) if not df[col].isna().all() else None
                col_info["min"] = float(df[col].min()) if not df[col].isna().all() else None
                col_info["max"] = float(df[col].max()) if not df[col].isna().all() else None
            
            columns.append(col_info)
        
        # 5. Summary statistics
        try:
            summary_stats = df.describe(include='all').to_dict()
            # Convert to JSON-safe format
            summary_stats = {k: {sk: str(sv) for sk, sv in v.items()} for k, v in summary_stats.items()}
        except Exception:
            summary_stats = {}
        
        return {
            "row_count": row_count,
            "column_count": column_count,
            "pii_detected": len(pii_cols) > 0,
            "pii_columns": pii_cols,
            "missing_percentage": round(missing_percentage, 2),
            "columns": columns,
            "summary_stats": summary_stats
        }

    def _detect_pii_columns(self, df: pd.DataFrame) -> List[str]:
        """Detect potential PII columns using heuristics"""
        pii_keywords = [
            'email', 'phone', 'ssn', 'social_security', 'address', 
            'name', 'first_name', 'last_name', 'dob', 'birth', 
            'credit_card', 'card_number', 'passport', 'license',
            'ip_address', 'zip', 'postal'
        ]
        
        pii_cols = []
        for col in df.columns:
            col_lower = col.lower()
            for keyword in pii_keywords:
                if keyword in col_lower:
                    pii_cols.append(col)
                    break
        
        return pii_cols

    def evaluate_quality(
        self,
        real_dataset_url: str,
        synthetic_dataset_url: str,
        metrics: List[str] = None
    ) -> Dict[str, Any]:
        """
        Compare synthetic data quality against real data.
        Downloads both from GCS URLs, computes similarity metrics.
        
        Returns: overall_score (0-1), detailed metrics
        """
        df_real = self._download_dataset(real_dataset_url)
        df_synth = self._download_dataset(synthetic_dataset_url)
        
        logger.info(f"Evaluating quality: real={len(df_real)} rows, synth={len(df_synth)} rows")
        
        # Ensure column alignment
        common_cols = [c for c in df_real.columns if c in df_synth.columns]
        if not common_cols:
            raise ValueError("No common columns between real and synthetic datasets")
        
        df_real = df_real[common_cols]
        df_synth = df_synth[common_cols]
        
        # Calculate column-wise similarity scores
        from scipy.stats import ks_2samp
        
        col_scores = {}
        all_scores = []
        
        for col in common_cols:
            if pd.api.types.is_numeric_dtype(df_real[col]):
                # KS test for numeric columns
                real_vals = df_real[col].dropna()
                synth_vals = df_synth[col].dropna()
                
                if len(real_vals) > 0 and len(synth_vals) > 0:
                    stat, _ = ks_2samp(real_vals, synth_vals)
                    score = 1.0 - stat  # Invert: lower KS stat = more similar = higher score
                else:
                    score = 0.5  # Default if no data
            else:
                # Total Variation Distance for categorical
                real_probs = df_real[col].value_counts(normalize=True)
                synth_probs = df_synth[col].value_counts(normalize=True)
                
                all_cats = set(real_probs.index) | set(synth_probs.index)
                tvd = sum(abs(real_probs.get(cat, 0) - synth_probs.get(cat, 0)) for cat in all_cats) / 2
                score = 1.0 - tvd
            
            col_scores[col] = round(score, 4)
            all_scores.append(score)
        
        overall_score = float(np.mean(all_scores)) if all_scores else 0.0
        
        return {
            "overall_score": round(overall_score, 4),
            "metrics": {
                "column_similarity": col_scores,
                "columns_evaluated": len(common_cols)
            }
        }

    def assess_privacy(self, dataset_url: str) -> Dict[str, Any]:
        """
        Assess privacy risk of a dataset (check for duplicates, uniqueness).
        """
        df = self._download_dataset(dataset_url)
        
        # Check for duplicate rows
        duplicates = df.duplicated().sum()
        duplicate_rate = duplicates / len(df) if len(df) > 0 else 0
        
        # Risk score: higher duplicates = higher risk of memorization
        risk_score = min(1.0, duplicate_rate * 10)  # Scale up for visibility
        
        return {
            "risk_score": round(float(risk_score), 4),
            "privacy_metrics": {
                "exact_duplicates": int(duplicates),
                "duplicate_rate": round(float(duplicate_rate), 4),
                "total_rows": len(df)
            }
        }
