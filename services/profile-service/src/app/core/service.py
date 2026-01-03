"""Core logic for Profile Service including Evaluation and Privacy"""
import os
import sys
import logging
from pathlib import Path
import pandas as pd
import numpy as np
from typing import Dict, Any, List

# Add libs
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.storage import get_storage
import genuity

logger = logging.getLogger(__name__)

class ProfileService:
    def __init__(self):
        self.storage = get_storage()
        self._activate_license()
        
    def _activate_license(self):
        key = os.getenv("GENUITY_LICENSE_KEY")
        if key:
            try:
                genuity.activate_license(key)
            except Exception as e:
                logger.warning(f"Genuity license activation failed: {e}")

    def _load_dataset(self, dataset_id: str) -> pd.DataFrame:
        try:
            return self.storage.load_dataframe(f"datasets/{dataset_id}/data.parquet")
        except Exception:
            # Fallback/Retry logic could go here
            raise ValueError(f"Dataset {dataset_id} not found")

    def profile_dataset(self, dataset_id: str) -> Dict[str, Any]:
        """Basic Descriptive Stats + PII Scan"""
        df = self._load_dataset(dataset_id)
        
        # 1. Basic Stats
        desc = df.describe(include='all').to_dict()
        
        # 2. PII Scan (Simulated Genuity PII or Regex)
        pii_cols = []
        for col in df.columns:
            # Heuristic PII checks
            if "email" in col.lower() or "phone" in col.lower() or "ssn" in col.lower():
                pii_cols.append(col)
                
        # 3. Column details
        columns = []
        for col in df.columns:
            columns.append({
                "name": col,
                "dtype": str(df[col].dtype),
                "null_count": int(df[col].isnull().sum())
            })
            
        return {
            "dataset_id": dataset_id,
            "row_count": len(df),
            "columns": columns,
            "pii_detected": len(pii_cols) > 0,
            "pii_columns": pii_cols,
            "summary_stats": {k: str(v) for k,v in desc.items()} # Stringify for JSON safety
        }

    def evaluate_quality(self, real_id: str, synth_id: str, metrics: List[str]) -> Dict[str, Any]:
        """
        Compare Real vs Synthetic using Genuity Evaluator.
        """
        df_real = self._load_dataset(real_id)
        df_synth = self._load_dataset(synth_id)
        
        # Ensure alignment
        common_cols = [c for c in df_real.columns if c in df_synth.columns]
        df_real = df_real[common_cols]
        df_synth = df_synth[common_cols]
        
        # Genuity Evaluator (Conceptual Usage)
        # Assuming Genuity has an Evaluator class as mentioned in docs
        # If not explicit, we implement standard metrics manually
        
        report = {}
        
        # 1. KS Test (Column-wise Distribution Similarity)
        # Low score = identical distributions (0.0 is perfect match, 1.0 is totally different)
        # But commonly we invert it for "Quality Score" (1.0 = perfect)
        
        ks_scores = []
        from scipy.stats import ks_2samp
        
        col_scores = {}
        for col in common_cols:
            if pd.api.types.is_numeric_dtype(df_real[col]):
                stat, pval = ks_2samp(df_real[col].dropna(), df_synth[col].dropna())
                score = 1.0 - stat # Invert statistic
                col_scores[col] = score
                ks_scores.append(score)
            else:
                # TVD for categorical
                # Simplified: 1 - L1 distance of value_counts normalized
                real_probs = df_real[col].value_counts(normalize=True)
                synth_probs = df_synth[col].value_counts(normalize=True)
                
                # Align indices
                all_cats = set(real_probs.index) | set(synth_probs.index)
                tvd = 0
                for cat in all_cats:
                    p = real_probs.get(cat, 0)
                    q = synth_probs.get(cat, 0)
                    tvd += abs(p - q)
                tvd = tvd * 0.5
                score = 1.0 - tvd
                col_scores[col] = score
                ks_scores.append(score)
                
        avg_quality = float(np.mean(ks_scores)) if ks_scores else 0.0
        
        report["column_similarity"] = col_scores
        report["overall_quality_score"] = avg_quality
        
        return {
            "real_dataset_id": real_id,
            "synthetic_dataset_id": synth_id,
            "overall_score": avg_quality,
            "metrics": report
        }

    def assess_privacy(self, dataset_id: str) -> Dict[str, Any]:
        """
        Estimate Re-identification Risk / Privacy metric.
        """
        df = self._load_dataset(dataset_id)
        
        # Use Genuity's Differential Privacy utilities if available
        # Or standard Distance to Closest Record (DCR) for risk
        
        # Simulating a basic DCR check on a sample
        # (Assuming we are checking against some 'training data' context, 
        # but here we just check for duplicates within itself or uniqueness)
        
        # Simply check for duplicate rows (risk of overfitting/copying)
        duplicates = df.duplicated().sum()
        risk_score = 0.0
        if duplicates > 0:
            risk_score = min(1.0, duplicates / len(df))
            
        return {
            "dataset_id": dataset_id,
            "risk_score": float(risk_score),
            "privacy_metrics": {
                "exact_duplicates": int(duplicates),
                "duplicate_rate": float(duplicates / len(df))
            }
        }
