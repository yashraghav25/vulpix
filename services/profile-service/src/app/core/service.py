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
                return f"Profile: {context}"
            
            trace_str = self._truncate_context(str(trace), 1000)
            prompt = f"""You are a Data Forensics Expert.
Summarize this dataset profile.
Highlight key insights from the {context} scanning.
Why is this profile critical for the user's next steps?

Trace: {trace_str}

Output a single "Revolutionary" sentence."""
            response = llm.invoke(prompt)
            import re
            return re.sub(r'^["\']|["\']$', '', response.content.strip())
        except Exception:
            return f"Profile: {context}"
    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL with retry"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = self._request_with_retry("GET", dataset_url, timeout=120)
            return pd.read_csv(io.StringIO(response.text))
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")

    def profile_dataset(self, dataset_url: str) -> Dict[str, Any]:
        """
        Generate comprehensive profile/statistics of a dataset.
        Downloads from GCS URL, returns stats for orchestrator.
        
        Returns: row_count, column_count, pii_detected, missing_percentage, etc.
        """
        trace = []
        
        try:
            # 1. Download dataset
            trace.append("Downloading dataset...")
            df = self._download_dataset(dataset_url)
            initial_rows = len(df)
            logger.info(f"Profiling dataset: {initial_rows} rows, {len(df.columns)} columns")
            trace.append(f"Loaded {initial_rows} rows, {len(df.columns)} columns")
            
            # --- SANITIZATION BLOCK ---
            MAX_ROWS = 500_000
            if initial_rows > MAX_ROWS:
                msg = f"Large dataset ({initial_rows}). Sampling to {MAX_ROWS} for profiling."
                logger.warning(msg)
                trace.append(msg)
                df = df.sample(n=MAX_ROWS, random_state=42)
            
            # Drop fully empty columns
            original_cols = len(df.columns)
            df.dropna(axis=1, how='all', inplace=True)
            if len(df.columns) < original_cols:
                trace.append(f"Dropped {original_cols - len(df.columns)} empty columns")
            
            # 2. Basic Stats
            row_count = len(df)
            column_count = len(df.columns)
            
            # 3. Missing values analysis
            total_cells = row_count * column_count
            total_missing = df.isna().sum().sum()
            missing_percentage = (total_missing / total_cells * 100) if total_cells > 0 else 0.0
            trace.append(f"Missing values: {missing_percentage:.2f}%")
            
            # 4. PII Scan
            try:
                pii_cols = self._detect_pii_columns(df)
                trace.append(f"PII columns detected: {len(pii_cols)}")
            except Exception as e:
                logger.warning(f"PII detection failed: {e}")
                pii_cols = []
                trace.append("PII detection failed, skipped")
            
            # 5. Column details (with safe fallbacks)
            columns = []
            for col in df.columns:
                try:
                    col_info = {
                        "name": col,
                        "dtype": str(df[col].dtype),
                        "null_count": int(df[col].isnull().sum()),
                        "null_pct": round(df[col].isnull().sum() / row_count * 100, 2) if row_count > 0 else 0,
                        "unique_count": int(df[col].nunique()),
                        "is_pii": col in pii_cols
                    }
                    
                    if pd.api.types.is_numeric_dtype(df[col]):
                        col_info["mean"] = float(df[col].mean()) if not df[col].isna().all() else None
                        col_info["std"] = float(df[col].std()) if not df[col].isna().all() else None
                        col_info["min"] = float(df[col].min()) if not df[col].isna().all() else None
                        col_info["max"] = float(df[col].max()) if not df[col].isna().all() else None
                    
                    columns.append(col_info)
                except Exception as e:
                    logger.warning(f"Column {col} profiling failed: {e}")
                    columns.append({"name": col, "error": str(e)})
            
            trace.append(f"Profiled {len(columns)} columns")
            
            # 6. Summary statistics
            try:
                summary_stats = df.describe(include='all').to_dict()
                summary_stats = {k: {sk: str(sv) for sk, sv in v.items()} for k, v in summary_stats.items()}
            except Exception:
                summary_stats = {}
            
            # Generate summary
            summary = self._generate_summary(trace, f"{row_count} rows, {column_count} cols, {missing_percentage:.1f}% missing")
            
            return {
                "row_count": row_count,
                "column_count": column_count,
                "pii_detected": len(pii_cols) > 0,
                "pii_columns": pii_cols,
                "missing_percentage": round(missing_percentage, 2),
                "columns": columns,
                "summary_stats": summary_stats,
                "summary": summary,
                "trace": trace
            }
            
        except Exception as e:
            logger.error(f"Profile failed: {e}")
            
            # Ultimate Fallback: Minimal Profile
            if 'df' in locals() and df is not None:
                trace.append(f"CRITICAL FAILURE: {e}. Fallback to Minimal Status.")
                try:
                    basic_cols = []
                    for c in df.columns:
                        basic_cols.append({"name": c, "dtype": str(df[c].dtype), "error": "Profile Skipped"})
                    
                    return {
                        "row_count": len(df),
                        "column_count": len(df.columns),
                        "pii_detected": False,
                        "pii_columns": [],
                        "missing_percentage": 0.0,
                        "columns": basic_cols,
                        "summary_stats": {},
                        "summary": f"Profiling failed ({e}). Returning basic metadata only.",
                        "trace": trace,
                        "message": "Full profiling failed. Returning minimal dataset structure.",
                        "revolutionary_context": "Preserved critical metadata visibility despite analytical disruption."
                    }
                except Exception as inner_e:
                     raise ValueError(f"Profile and fallback failed: {e} -> {inner_e}")
            
            raise ValueError(f"Profile failed: {e}")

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
        trace = []
        
        try:
            trace.append("Downloading real dataset...")
            df_real = self._download_dataset(real_dataset_url)
            trace.append(f"Real: {len(df_real)} rows")
            
            trace.append("Downloading synthetic dataset...")
            df_synth = self._download_dataset(synthetic_dataset_url)
            trace.append(f"Synthetic: {len(df_synth)} rows")
            
            logger.info(f"Evaluating quality: real={len(df_real)} rows, synth={len(df_synth)} rows")
            
            # --- SANITIZATION BLOCK ---
            MAX_ROWS = 100_000
            if len(df_real) > MAX_ROWS:
                df_real = df_real.sample(n=MAX_ROWS, random_state=42)
                trace.append(f"Sampled real to {MAX_ROWS} rows")
            if len(df_synth) > MAX_ROWS:
                df_synth = df_synth.sample(n=MAX_ROWS, random_state=42)
                trace.append(f"Sampled synthetic to {MAX_ROWS} rows")
            
            # Ensure column alignment
            common_cols = [c for c in df_real.columns if c in df_synth.columns]
            if not common_cols:
                trace.append("No common columns found")
                return {
                    "overall_score": 0.0,
                    "error": "No common columns between real and synthetic datasets",
                    "trace": trace
                }
            
            trace.append(f"Analyzing {len(common_cols)} common columns")
            df_real = df_real[common_cols]
            df_synth = df_synth[common_cols]
            
            # Calculate column-wise similarity scores
            from scipy.stats import ks_2samp
            
            col_scores = {}
            all_scores = []
            
            for col in common_cols:
                try:
                    if pd.api.types.is_numeric_dtype(df_real[col]):
                        real_vals = df_real[col].dropna()
                        synth_vals = df_synth[col].dropna()
                        
                        if len(real_vals) > 0 and len(synth_vals) > 0:
                            stat, _ = ks_2samp(real_vals, synth_vals)
                            score = 1.0 - stat
                        else:
                            score = 0.5
                    else:
                        real_probs = df_real[col].value_counts(normalize=True)
                        synth_probs = df_synth[col].value_counts(normalize=True)
                        
                        all_cats = set(real_probs.index) | set(synth_probs.index)
                        tvd = sum(abs(real_probs.get(cat, 0) - synth_probs.get(cat, 0)) for cat in all_cats) / 2
                        score = 1.0 - tvd
                    
                    col_scores[col] = round(score, 4)
                    all_scores.append(score)
                except Exception as e:
                    logger.warning(f"Column {col} evaluation failed: {e}")
                    col_scores[col] = 0.5
                    all_scores.append(0.5)
            
            overall_score = float(np.mean(all_scores)) if all_scores else 0.0
            trace.append(f"Overall quality score: {overall_score:.4f}")
            
            summary = self._generate_summary(trace, f"Quality Score: {overall_score:.4f}")
            
            return {
                "overall_score": round(overall_score, 4),
                "metrics": {
                    "column_similarity": col_scores,
                    "columns_evaluated": len(common_cols)
                },
                "summary": summary,
                "trace": trace
            }
            
        except Exception as e:
            logger.error(f"Quality evaluation failed: {e}")
            trace.append(f"Error: {e}")
            raise ValueError(f"Quality evaluation failed: {e}")

    def assess_privacy(self, dataset_url: str) -> Dict[str, Any]:
        """
        Assess privacy risk of a dataset (check for duplicates, uniqueness).
        """
        trace = []
        
        try:
            trace.append("Downloading dataset...")
            df = self._download_dataset(dataset_url)
            trace.append(f"Loaded {len(df)} rows")
            
            # --- SANITIZATION BLOCK ---
            MAX_ROWS = 500_000
            if len(df) > MAX_ROWS:
                df = df.sample(n=MAX_ROWS, random_state=42)
                trace.append(f"Sampled to {MAX_ROWS} rows for analysis")
            
            # Check for duplicate rows
            duplicates = df.duplicated().sum()
            duplicate_rate = duplicates / len(df) if len(df) > 0 else 0
            trace.append(f"Duplicates found: {duplicates} ({duplicate_rate*100:.2f}%)")
            
            # Risk score: higher duplicates = higher risk of memorization
            risk_score = min(1.0, duplicate_rate * 10)
            
            if risk_score < 0.3:
                risk_level = "low"
            elif risk_score < 0.6:
                risk_level = "medium"
            else:
                risk_level = "high"
            
            trace.append(f"Risk level: {risk_level}")
            
            summary = self._generate_summary(trace, f"Privacy Risk: {risk_level}")
            
            return {
                "risk_score": round(float(risk_score), 4),
                "risk_level": risk_level,
                "privacy_metrics": {
                    "exact_duplicates": int(duplicates),
                    "duplicate_rate": round(float(duplicate_rate), 4),
                    "total_rows": len(df)
                },
                "summary": summary,
                "trace": trace
            }
            
        except Exception as e:
            logger.error(f"Privacy assessment failed: {e}")
            trace.append(f"Error: {e}")
            raise ValueError(f"Privacy assessment failed: {e}")
