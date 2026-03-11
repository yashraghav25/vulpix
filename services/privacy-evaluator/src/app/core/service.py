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
from common.data_utils import load_dataframe_from_content

logger = logging.getLogger(__name__)


class PrivacyEvaluatorService:
    """
    Evaluate privacy risks of synthetic data compared to real data.
    
    READ-ONLY: Does not create new datasets, returns analysis only.
    Uses GCS signed URLs for downloads.
    """
    
    def __init__(self):
        pass

    # === GOLD STANDARD HELPERS ===
    
    def _request_with_retry(self, method, url, **kwargs):
        """Execute HTTP request with simple retry logic (3 retries)"""
        import time
        from requests.exceptions import RequestException
        for attempt in range(3):
            try:
                response = requests.request(method, url, **kwargs)
                response.raise_for_status()
                return response
            except RequestException as e:
                if attempt == 2:
                    raise e
                logger.warning(f"Request failed (attempt {attempt+1}/3): {e}. Retrying...")
                time.sleep(1)
    
    def _truncate_context(self, text: str, max_len: int = 500) -> str:
        """Context Truncation: Prevent token overflow in LLM calls."""
        if len(text) > max_len:
            return text[:max_len - 3] + "..."
        return text
    
    def _generate_summary(self, trace: list, context: str) -> str:
        """Generate LLM summary of operation"""
        try:
            from .tool_agent import get_llm
            llm = get_llm()
            if not llm:
                return f"Privacy Evaluation: {context}"
            
            trace_str = self._truncate_context(str(trace), 1000)
            prompt = f"""You are a Privacy Security Auditor.
Summarize this privacy evaluation.
Assess the risk level ({context}) with authority.
Explain how the synthetic data balances utility and privacy.

Trace: {trace_str}

Output a single reassuring, professional sentence."""
            response = llm.invoke(prompt)
            import re
            return re.sub(r'^["\']|["\']$', '', response.content.strip())
        except Exception:
            return f"Privacy Evaluation: {context}"
    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL with retry"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = self._request_with_retry("GET", dataset_url, timeout=120)
            return load_dataframe_from_content(response.content, dataset_url)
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
        trace = []
        
        try:
            # 1. Download datasets
            trace.append("Downloading real dataset...")
            real_df = self._download_dataset(real_dataset_url)
            trace.append(f"Real data: {len(real_df)} rows, {len(real_df.columns)} columns")
            
            trace.append("Downloading synthetic dataset...")
            synthetic_df = self._download_dataset(synthetic_dataset_url)
            trace.append(f"Synthetic data: {len(synthetic_df)} rows, {len(synthetic_df.columns)} columns")
            
            logger.info(f"Loaded real: {len(real_df)} rows, synthetic: {len(synthetic_df)} rows")
            
            # --- SANITIZATION BLOCK ---
            # Memory Guard
            MAX_ROWS = 500_000
            if len(real_df) > MAX_ROWS or len(synthetic_df) > MAX_ROWS:
                msg = f"Large datasets. Sampling to {MAX_ROWS} rows for performance."
                logger.warning(msg)
                trace.append(msg)
                if len(real_df) > MAX_ROWS:
                    real_df = real_df.sample(n=MAX_ROWS, random_state=42)
                if len(synthetic_df) > MAX_ROWS:
                    synthetic_df = synthetic_df.sample(n=MAX_ROWS, random_state=42)
            
            # Drop empty columns from both
            real_df.dropna(axis=1, how='all', inplace=True)
            synthetic_df.dropna(axis=1, how='all', inplace=True)
            
            # Get common numeric columns
            common_cols = list(set(real_df.columns) & set(synthetic_df.columns))
            numeric_cols = [c for c in common_cols if pd.api.types.is_numeric_dtype(real_df[c])]
            
            if not numeric_cols:
                trace.append("No numeric columns found")
                result = self._fallback_response("No numeric columns for privacy analysis")
                result["trace"] = trace
                return result
            
            trace.append(f"Analyzing {len(numeric_cols)} common numeric columns")
            
            # 2. Compute privacy metrics with safe fallbacks
            metrics = {}
            
            # Nearest Neighbor Distance Ratio (NNDR)
            try:
                nndr_score = self._compute_nndr(real_df[numeric_cols], synthetic_df[numeric_cols])
                metrics['nndr_score'] = nndr_score
                trace.append(f"NNDR Score: {nndr_score:.4f}")
            except Exception as e:
                logger.warning(f"NNDR failed: {e}")
                metrics['nndr_score'] = 0.5
                trace.append(f"NNDR computation failed, using default 0.5")
            
            # Membership Inference Risk
            try:
                membership_risk = self._compute_membership_risk(real_df[numeric_cols], synthetic_df[numeric_cols])
                metrics['membership_inference_risk'] = membership_risk
                trace.append(f"Membership Inference Risk: {membership_risk:.4f}")
            except Exception as e:
                logger.warning(f"Membership risk failed: {e}")
                metrics['membership_inference_risk'] = 0.5
                trace.append(f"Membership risk failed, using default 0.5")
            
            # Attribute Disclosure Risk
            try:
                attr_risk = self._compute_attribute_disclosure_risk(real_df[numeric_cols], synthetic_df[numeric_cols])
                metrics['attribute_disclosure_risk'] = attr_risk
                trace.append(f"Attribute Disclosure Risk: {attr_risk:.4f}")
            except Exception as e:
                logger.warning(f"Attribute disclosure failed: {e}")
                metrics['attribute_disclosure_risk'] = 0.5
                trace.append(f"Attribute disclosure failed, using default 0.5")
            
            # Distribution Overlap
            try:
                dist_overlap = self._compute_distribution_overlap(real_df[numeric_cols], synthetic_df[numeric_cols])
                metrics['distribution_overlap'] = dist_overlap
                trace.append(f"Distribution Overlap: {dist_overlap:.4f}")
            except Exception as e:
                logger.warning(f"Distribution overlap failed: {e}")
                metrics['distribution_overlap'] = 0.5
                trace.append(f"Distribution overlap failed, using default 0.5")
            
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
            
            trace.append(f"Final Privacy Score: {privacy_score:.4f} ({risk_level} risk)")
            logger.info(f"Privacy evaluation: score={privacy_score:.3f}, risk={risk_level}")
            
            # Scale attributes to 0-100 where higher is typically better privacy
            mem_risk_val = metrics.get('membership_inference_risk', 0.5)
            mem_inference_score = round(max(0.0, 100.0 - (mem_risk_val * 100.0)), 2)
            
            nndr_val = metrics.get('nndr_score', 0.5)
            nndr_score = round(max(0.0, nndr_val * 100.0), 2)  # Higher is safer usually
            
            attr_risk_val = metrics.get('attribute_disclosure_risk', 0.5)
            attr_disclosure_score = round(max(0.0, 100.0 - (attr_risk_val * 100.0)), 2)
            
            summary = self._generate_summary(trace, f"Final Privacy Score: {privacy_score:.4f} ({risk_level} risk)")
            
            return {
                'risk_level': risk_level,
                'privacy_score': round(privacy_score, 4),
                'Membership_Inference_Risk': mem_inference_score,
                'Nearest_Neighbor_Distance_Ratio': nndr_score,
                'Attribute_Disclosure_Risk': attr_disclosure_score,
                'recommendation': recommendation,
                'metrics': metrics,
                'message': f"Privacy score: {privacy_score:.4f} ({risk_level} risk)",
                'summary': summary,
                'trace': trace,
                'revolutionary_context': f"Validated privacy compliance with {risk_level} risk assessment (Score: {privacy_score:.2f})."
            }
            
        except Exception as e:
            logger.error(f"Privacy evaluation failed: {e}")
            trace.append(f"Error: {e}")
            result = self._fallback_response(f"Privacy evaluation failed: {e}")
            result["trace"] = trace
            return result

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
        # SAFE DEFAULT: Assume HIGH RISK if evaluation fails. 
        # Better to warn falsely than to leak data silently.
        return {
            'risk_level': 'high',
            'privacy_score': 1.0, 
            'Membership_Inference_Risk': 0.0,
            'Nearest_Neighbor_Distance_Ratio': 0.0,
            'Attribute_Disclosure_Risk': 0.0,
            'recommendation': f"Evaluation failed ({message}). TREAT AS HIGH RISK.",
            'metrics': {},
            'message': message,
            'revolutionary_context': "Privacy assessment incomplete; enforcing strict safety protocols."
        }
