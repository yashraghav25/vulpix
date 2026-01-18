"""Privacy Evaluator Service - READ-ONLY Analysis"""
import os
import io
import logging
import requests
import pandas as pd
import numpy as np
from typing import Dict, Any
from scipy import stats
from scipy.spatial.distance import cdist

logger = logging.getLogger(__name__)


class PrivacyEvaluatorService:
    """
    Evaluate privacy risks of synthetic data compared to real data.
    
    READ-ONLY: Does not create new datasets, returns analysis only.
    Uses GCS signed URLs for downloads.
    """
    
    def __init__(self):
        pass

    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = requests.get(dataset_url, timeout=120)
            response.raise_for_status()
            return pd.read_csv(io.StringIO(response.text))
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")

    def evaluate_privacy(
        self,
        real_dataset_url: str,
        synthetic_dataset_url: str
    ) -> Dict[str, Any]:
        """
        Evaluate privacy risks of synthetic data.
        
        Computes:
        - Nearest neighbor distance ratio (NNDR)
        - Membership inference vulnerability
        - Attribute disclosure risk
        
        Returns privacy score and risk level.
        """
        # 1. Download datasets
        real_df = self._download_dataset(real_dataset_url)
        synthetic_df = self._download_dataset(synthetic_dataset_url)
        
        logger.info(f"Loaded real: {len(real_df)} rows, synthetic: {len(synthetic_df)} rows")
        
        # Get common numeric columns
        common_cols = list(set(real_df.columns) & set(synthetic_df.columns))
        numeric_cols = [c for c in common_cols if pd.api.types.is_numeric_dtype(real_df[c])]
        
        if not numeric_cols:
            return self._fallback_response("No numeric columns for privacy analysis")
        
        # 2. Compute privacy metrics
        metrics = {}
        
        # Nearest Neighbor Distance Ratio (NNDR)
        # Measures how close synthetic records are to real records
        nndr_score = self._compute_nndr(real_df[numeric_cols], synthetic_df[numeric_cols])
        metrics['nndr_score'] = nndr_score
        
        # Membership Inference Risk
        # Estimates vulnerability to membership inference attacks
        membership_risk = self._compute_membership_risk(real_df[numeric_cols], synthetic_df[numeric_cols])
        metrics['membership_inference_risk'] = membership_risk
        
        # Attribute Disclosure Risk
        # Measures how much synthetic data reveals about real data attributes
        attr_risk = self._compute_attribute_disclosure_risk(real_df[numeric_cols], synthetic_df[numeric_cols])
        metrics['attribute_disclosure_risk'] = attr_risk
        
        # Distribution Overlap
        dist_overlap = self._compute_distribution_overlap(real_df[numeric_cols], synthetic_df[numeric_cols])
        metrics['distribution_overlap'] = dist_overlap
        
        # 3. Aggregate into privacy score
        privacy_score = self._compute_aggregate_score(metrics)
        
        # 4. Determine risk level
        if privacy_score < 0.3:
            risk_level = 'low'
            recommendation = 'Synthetic data has good privacy protection. Safe to share.'
        elif privacy_score < 0.6:
            risk_level = 'medium'
            recommendation = 'Moderate privacy risk. Review sensitive columns before sharing.'
        else:
            risk_level = 'high'
            recommendation = 'High privacy risk. Synthetic data is too similar to real data.'
        
        logger.info(f"Privacy evaluation: score={privacy_score:.3f}, risk={risk_level}")
        
        return {
            'risk_level': risk_level,
            'privacy_score': round(privacy_score, 4),
            'recommendation': recommendation,
            'metrics': metrics,
            'message': f"Privacy score: {privacy_score:.4f} ({risk_level} risk)"
        }

    def _compute_nndr(self, real: pd.DataFrame, synthetic: pd.DataFrame) -> float:
        """
        Compute Nearest Neighbor Distance Ratio.
        Higher score = synthetic records are too close to real records = higher risk.
        """
        try:
            # Sample for performance
            real_sample = real.dropna().sample(n=min(500, len(real)), random_state=42)
            synthetic_sample = synthetic.dropna().sample(n=min(500, len(synthetic)), random_state=42)
            
            # Normalize
            real_norm = (real_sample - real_sample.mean()) / (real_sample.std() + 1e-8)
            synthetic_norm = (synthetic_sample - synthetic_sample.mean()) / (synthetic_sample.std() + 1e-8)
            
            # Compute distances from synthetic to real
            distances = cdist(synthetic_norm.values, real_norm.values, metric='euclidean')
            
            # For each synthetic record, get distance to nearest real record
            min_distances = distances.min(axis=1)
            
            # NNDR: ratio of records that are "too close"
            threshold = np.percentile(min_distances, 10)  # 10th percentile
            close_ratio = (min_distances < threshold).mean()
            
            return float(close_ratio)
            
        except Exception as e:
            logger.warning(f"NNDR computation failed: {e}")
            return 0.5

    def _compute_membership_risk(self, real: pd.DataFrame, synthetic: pd.DataFrame) -> float:
        """
        Estimate membership inference attack vulnerability.
        Higher = more vulnerable.
        """
        try:
            real_sample = real.dropna().sample(n=min(200, len(real)), random_state=42)
            synthetic_sample = synthetic.dropna().sample(n=min(200, len(synthetic)), random_state=42)
            
            # Normalize
            scaler_mean = real_sample.mean()
            scaler_std = real_sample.std() + 1e-8
            
            real_norm = (real_sample - scaler_mean) / scaler_std
            synthetic_norm = (synthetic_sample - scaler_mean) / scaler_std
            
            # Compute distances
            distances = cdist(synthetic_norm.values, real_norm.values, metric='euclidean')
            min_distances = distances.min(axis=1)
            
            # Records with very small distances are potential "copies"
            # Risk = proportion of nearly identical records
            copy_threshold = 0.1  # Very close in normalized space
            copy_ratio = (min_distances < copy_threshold).mean()
            
            return float(min(1.0, copy_ratio * 5))  # Scale up for risk
            
        except Exception as e:
            logger.warning(f"Membership risk failed: {e}")
            return 0.5

    def _compute_attribute_disclosure_risk(self, real: pd.DataFrame, synthetic: pd.DataFrame) -> float:
        """
        Measure attribute disclosure risk.
        If knowing some attributes allows precise reconstruction of others.
        """
        try:
            # Check correlation preservation (too perfect = leak risk)
            real_corr = real.dropna().corr()
            synthetic_corr = synthetic.dropna().corr()
            
            # If correlations are too similar, synthetic might reveal structure
            corr_diff = (real_corr - synthetic_corr).abs().mean().mean()
            
            # Very low difference = synthetic preserves too much structure
            # Map to risk: corr_diff < 0.1 = high risk, > 0.3 = low risk
            risk = max(0, 1 - corr_diff * 3)
            
            return float(risk)
            
        except Exception as e:
            logger.warning(f"Attribute disclosure failed: {e}")
            return 0.5

    def _compute_distribution_overlap(self, real: pd.DataFrame, synthetic: pd.DataFrame) -> float:
        """
        Compute distribution overlap using KS test.
        """
        try:
            overlaps = []
            for col in real.columns:
                if col in synthetic.columns:
                    real_vals = real[col].dropna()
                    synth_vals = synthetic[col].dropna()
                    
                    if len(real_vals) > 10 and len(synth_vals) > 10:
                        # KS statistic: 0 = identical, 1 = completely different
                        ks_stat, _ = stats.ks_2samp(real_vals, synth_vals)
                        overlap = 1 - ks_stat  # Convert to overlap
                        overlaps.append(overlap)
            
            if overlaps:
                return float(np.mean(overlaps))
            return 0.5
            
        except Exception as e:
            logger.warning(f"Distribution overlap failed: {e}")
            return 0.5

    def _compute_aggregate_score(self, metrics: Dict[str, float]) -> float:
        """Aggregate metrics into single privacy score (0=safe, 1=risky)"""
        weights = {
            'nndr_score': 0.3,
            'membership_inference_risk': 0.4,
            'attribute_disclosure_risk': 0.2,
            'distribution_overlap': 0.1
        }
        
        score = 0.0
        total_weight = 0.0
        
        for metric, weight in weights.items():
            if metric in metrics:
                score += metrics[metric] * weight
                total_weight += weight
        
        return score / total_weight if total_weight > 0 else 0.5

    def _fallback_response(self, message: str) -> Dict[str, Any]:
        """Return fallback response when analysis can't be performed"""
        return {
            'risk_level': 'unknown',
            'privacy_score': 0.5,
            'recommendation': message,
            'metrics': {},
            'message': message
        }
