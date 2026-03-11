"""Core business logic for Balancing Service - GCS URL Pattern"""
import os
import io
import logging
import requests
import pandas as pd
import numpy as np
from typing import Dict, Any
from common.http_utils import request_with_retry
from common.data_utils import load_dataframe_from_content
from scipy import stats

logger = logging.getLogger(__name__)

# Data Service URL for uploading results
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")

# Activate Genuity License if available
try:
    import genuity
    license_key = os.getenv("GENUITY_LICENSE_KEY")
    if license_key:
        genuity.activate_license(license_key)
    else:
        logger.warning("GENUITY_LICENSE_KEY not set. Genuity features may fail.")
except ImportError:
    logger.warning("Genuity library not found. Advanced features disabled.")



class BalancingService:
    """Service for class balancing - uses GCS URLs"""

    def _request_with_retry(self, method, url, **kwargs):
        """Delegate to shared retry utility with exponential backoff."""
        return request_with_retry(method, url, **kwargs)

    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL using requests for reliability"""
        try:
            logger.info("Downloading dataset from GCS URL")
            # Use shared retry logic directly
            response = request_with_retry("GET", dataset_url, timeout=120)
            response.raise_for_status()
            
            # Log first 100 bytes for debugging file format/encoding issues
            content_sample = response.content[:100]
            try:
                logger.info(f"Downloaded dataset sample (first 100 bytes): {content_sample!r}")
            except:
                pass

            # Use load_dataframe_from_content to elegantly handle format correctly
            return load_dataframe_from_content(response.content, dataset_url)
            
        except Exception as e:
            logger.error(f"Failed to download/parse dataset: {e}")
            raise ValueError(f"Failed to download dataset: {e}")

    def balance_dataset(
        self,
        dataset_url: str,
        user_id: str,
        target_column: str,
        strategy: str = "simple_oversample",
        reason: str = None
    ) -> Dict[str, Any]:
        """
        Balance dataset with robust fallbacks and rich feedback.
        Returns detailed summary and trace.
        """
        trace = []
        if reason:
            trace.append(f"Agent Reason: {reason}")
            
        try:
            # 1. Download dataset from GCS URL
            trace.append(f"Downloading dataset from {dataset_url}")
            df = self._download_dataset(dataset_url)
            initial_rows = len(df)
            logger.info(f"Loaded dataset: {initial_rows} rows, {len(df.columns)} columns")
            trace.append(f"Loaded {initial_rows} rows")

            # --- GLOBAL SANITIZATION & SAFETY ---

            # 0. Memory Safety — enforce MAX_ROWS
            MAX_ROWS = int(os.getenv("MAX_ROWS", 1_000_000))
            if initial_rows > MAX_ROWS:
                msg = f"Dataset too large ({initial_rows} rows). Sampling down to {MAX_ROWS} for safety."
                logger.warning(msg)
                trace.append(msg)
                df = df.sample(MAX_ROWS, random_state=42).reset_index(drop=True)

            # A. Drop entirely empty columns (e.g. 'Unnamed: 32')
            df.dropna(axis=1, how='all', inplace=True)

            # B. Validate target column exists
            if target_column not in df.columns:
                raise ValueError(f"Target column '{target_column}' not found. Available: {list(df.columns)}")

            trace.append(f"Target column validated: {target_column}")

            # C. Drop rows where target is NaN
            original_len = len(df)
            df.dropna(subset=[target_column], inplace=True)
            dropped = original_len - len(df)
            if dropped > 0:
                msg = f"Dropped {dropped} rows with NaN target values"
                logger.warning(msg)
                trace.append(msg)

            if len(df) == 0:
                raise ValueError("All rows have NaN target values")

            # D. Detect regression targets and refuse with helpful message
            if pd.api.types.is_numeric_dtype(df[target_column]) and df[target_column].nunique() > 20:
                raise ValueError(
                    f"Target column '{target_column}' looks like a continuous/regression variable "
                    f"({df[target_column].nunique()} unique values). "
                    f"Balancing only works for classification targets (categorical columns with few classes). "
                    f"Consider binning the column into ranges first, or use a different tool."
                )

            # E. Standardize target to string for categorical consistency
            if df[target_column].nunique() <= 20:
                df[target_column] = df[target_column].astype(str)

            # 3. Analyze counts
            counts = df[target_column].value_counts()
            original_counts = {str(k): int(v) for k, v in counts.to_dict().items()}
            trace.append(f"Original distribution: {original_counts}")

            if len(counts) < 2:
                raise ValueError("Target column must have at least 2 classes")

            max_class_count = int(counts.max())
            min_class_count = int(counts.min())
            logger.info(f"Balancing '{target_column}'. Max: {max_class_count}, Min: {min_class_count}. Counts: {original_counts}")
            
            # --- PERFORMANCE SAFETY CAPS ---
            # Cap 1: TabuDiff is slow/heavy -> Switch to SMOTE if > 20k rows
            if strategy == "tabudiff" and initial_rows > 20_000:
                logger.warning(f"Dataset size ({initial_rows}) too large for TabuDiff. Downgrading to SMOTE for performance.")
                strategy = "smote"
                trace.append("Performance: Downgraded TabuDiff to SMOTE (>20k rows)")
            
            # Cap 2: SMOTE (KNN) is expensive -> Switch to Simple Oversample if > 100k rows
            if strategy == "smote" and initial_rows > 100_000:
                logger.warning(f"Dataset size ({initial_rows}) too large for SMOTE. Downgrading to Simple Oversample.")
                strategy = "simple_oversample"

            # Cap 3: Massive Data -> Force Simple Undersample if > 200k rows (unless undersample already)
            # This prevents memory OOM on massive duplicates
            if initial_rows > 200_000 and strategy != "simple_undersample":
                logger.warning(f"Dataset massive ({initial_rows}). Forcing Simple Undersample for safety.")
                strategy = "simple_undersample"
                trace.append("Performance: Forced Simple Undersample (>200k rows)")

            # --- Robust Fallback Chain ---
            final_df = None
            strategy_used = strategy

            # Fallback 1: Preferred Strategy
            try:
                trace.append(f"Attempting strategy: {strategy}")
                if strategy == "tabudiff":
                    final_df = self._tabudiff_balance(df, target_column, max_class_count)
                elif strategy == "smote":
                    final_df = self._smote_balance(df, target_column, max_class_count, trace)
                elif strategy == "hybrid":
                    final_df = self._hybrid_balance(df, target_column)
                elif strategy == "simple_undersample":
                    final_df = self._simple_undersample(df, target_column)
                else:
                    final_df = self._simple_oversample(df, target_column, max_class_count)
                
                trace.append(f"Strategy '{strategy}' successful")

            except Exception as e:
                trace.append(f"Strategy '{strategy}' failed: {str(e)}")
                
                # Fallback 2: SMOTE (if TabuDiff failed)
                if strategy == "tabudiff":
                    try:
                        trace.append("Fallback 1: Attempting Pipeline-Aware SMOTE")
                        strategy_used = "smote (fallback)"
                        final_df = self._smote_balance(df, target_column, max_class_count, trace)
                        trace.append("Fallback to SMOTE successful")
                    except Exception as e2:
                        trace.append(f"SMOTE fallback failed: {str(e2)}")
                        # Fallback 3: Simple Oversample
                        trace.append("Fallback 2: Attempting Simple Oversample")
                        strategy_used = "simple_oversample (fallback)"
                        final_df = self._simple_oversample(df, target_column, max_class_count)
                
                # Fallback for others -> Simple Oversample
                elif strategy in ["smote", "hybrid"]:
                    trace.append("Fallback: Attempting Simple Oversample")
                    strategy_used = "simple_oversample (fallback)"
                    final_df = self._simple_oversample(df, target_column, max_class_count)
                else:
                    raise e  # If simple fallback fails, we are done
            
            # 5. Shuffle result
            final_df = final_df.sample(frac=1, random_state=42).reset_index(drop=True)
            new_counts = {str(k): int(v) for k, v in final_df[target_column].value_counts().to_dict().items()}
            trace.append(f"Final distribution: {new_counts}")
            
            # 6.5 Compute rigorous metrics
            metrics = self._compute_metrics(df, final_df, target_column, original_counts, new_counts)
            
            # 6.8 Generate summary
            summary = self._generate_summary(trace, strategy_used, original_counts, new_counts)
            
            # 7. Upload
            upload_result = self._upload_result(
                final_df, user_id, strategy_used, target_column,
                original_counts, new_counts, metrics, summary, trace
            )
            return upload_result

        except Exception as e:
            logger.error(f"Balancing process failed: {e}")
            # Ultimate Fallback: Return original data instead of crashing
            # But we need to check if df was ever defined (download might have failed)
            trace.append(f"CRITICAL FAILURE: {e}. Attempting fallback.")
            
            # If df was never downloaded, we can't return it - must re-raise
            if 'df' not in locals() or df is None:
                raise ValueError(f"Balancing failed before data could be loaded: {e}")
            
            # If original_counts wasn't computed, compute it now
            if 'original_counts' not in locals():
                original_counts = {str(k): int(v) for k, v in df[target_column].value_counts().to_dict().items()}
            
            trace.append("Fallback: Returning original dataset unchanged")
            final_df = df
            strategy_used = "original_data_fallback"
            new_counts = original_counts
            
            # Generate emergency summary
            summary = f"Balancing failed due to internal error. Original dataset returned to ensure workflow continuity. Error: {e}"
            
            # Upload original data
            upload_result = self._upload_result(
                final_df, user_id, strategy_used, target_column,
                original_counts, new_counts, {}, summary, trace
            )
            return upload_result

    def _generate_summary(self, trace: list[str], strategy: str, original: dict, new: dict) -> str:
        """Generate a natural language summary using LLM with Robust Regex Parsing"""
        try:
            from .tool_agent import get_llm
            llm = get_llm()
            if not llm:
                return f"Successfully balanced dataset using {strategy}. Distributed changed from {original} to {new}."
            
            prompt = f"""Summarize this data balancing task for a user.
Trace Logs:
{chr(10).join(trace)}

Task: Balanced using {strategy}
Original Counts: {original}
New Counts: {new}

Output a concise, professional summary. Mention if fallback happened.
"""
            response = llm.invoke(prompt)
            content = response.content.strip()
            
            # Use Regex to clean formatting if LLM adds quotes/newlines
            import re
            # Just take the first sentence or clean string
            clean_content = re.sub(r'^["\']|["\']$', '', content)
            return clean_content
        except Exception:
            return f"Balanced using {strategy}. Counts: {new}"

    def _upload_result(
        self,
        df: pd.DataFrame,
        user_id: str,
        strategy: str,
        target_column: str,
        original_counts: Dict,
        new_counts: Dict,
        metrics: Dict[str, float],
        summary: str,
        trace: list[str]
    ) -> Dict[str, Any]:
        """Upload balanced dataset to Data Service"""
        try:
            csv_data = df.to_csv(index=False)
            response = self._request_with_retry(
                "POST",
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": f"balanced_{strategy.split()[0]}_{target_column}.csv"
                },
                timeout=120
            )
            result = response.json()
            
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "original_counts": original_counts,
                "new_counts": new_counts,
                "Shannon_Entropy_Score": metrics.get("Shannon_Entropy_Score"),
                "Minority_Class_Lift": metrics.get("Minority_Class_Lift"),
                "Structural_Similarity_Index": metrics.get("Structural_Similarity_Index"),
                "strategy_used": strategy,
                "message": summary,
                "summary": summary,
                "trace": trace
            }
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload balanced dataset: {e}")
            raise ValueError(f"Failed to upload balanced dataset: {e}")

    def _compute_metrics(self, orig_df: pd.DataFrame, new_df: pd.DataFrame, target: str, orig_counts: dict, new_counts: dict) -> Dict[str, float]:
        """Compute rigorous statistical metrics evaluating the balancing operation."""
        metrics = {}
        try:
            # 1. Shannon Entropy Score (Quality)
            classes = list(new_counts.values())
            if len(classes) > 1:
                # Max entropy happens when all classes are equal
                max_entropy = stats.entropy([1] * len(classes))
                actual_entropy = stats.entropy(classes)
                entropy_score = (actual_entropy / max_entropy) * 100 if max_entropy > 0 else 0
                metrics["Shannon_Entropy_Score"] = round(float(entropy_score), 2)
            else:
                metrics["Shannon_Entropy_Score"] = 0.0
                
            # 2. Minority Class Lift (Business)
            if orig_counts and new_counts:
                # Find minority class in original
                minority_class = min(orig_counts.keys(), key=lambda k: int(orig_counts[k]))
                
                orig_total = sum(int(v) for v in orig_counts.values())
                new_total = sum(int(v) for v in new_counts.values())
                
                orig_pct = (int(orig_counts[minority_class]) / orig_total) * 100 if orig_total > 0 else 0
                new_pct = (int(new_counts.get(minority_class, 0)) / new_total) * 100 if new_total > 0 else 0
                
                lift = max(0.0, new_pct - orig_pct)
                metrics["Minority_Class_Lift"] = round(float(lift), 2)

            # 3. Structural Similarity Index (Statistical Integrity)
            # Evaluate using KS test on continuous features for the minority class
            minority_class = min(orig_counts.keys(), key=lambda k: int(orig_counts[k]))
            orig_minority_df = orig_df[orig_df[target].astype(str) == str(minority_class)]
            new_minority_df = new_df[new_df[target].astype(str) == str(minority_class)]
            
            num_cols = [c for c in orig_df.columns if pd.api.types.is_numeric_dtype(orig_df[c]) and c != target]
            overlaps = []
            
            for col in num_cols:
                real_vals = orig_minority_df[col].dropna()
                synth_vals = new_minority_df[col].dropna()
                
                if len(real_vals) > 5 and len(synth_vals) > 5:
                    ks_stat, _ = stats.ks_2samp(real_vals, synth_vals)
                    overlap = max(0.0, 1.0 - ks_stat)
                    overlaps.append(overlap)
            
            metrics["Structural_Similarity_Index"] = round(float(np.mean(overlaps) * 100) if overlaps else 100.0, 2)
            
        except Exception as e:
            logger.warning(f"Failed to compute robust balancing metrics: {e}")
            
        return metrics

    def _simple_oversample(self, df: pd.DataFrame, target: str, max_count: int) -> pd.DataFrame:
        """Simple random oversampling - duplicate minority class rows"""
        counts = df[target].value_counts()
        dfs = []
        
        for cls in counts.index:
            cls_df = df[df[target] == cls]
            count = len(cls_df)
            dfs.append(cls_df)
            
            if count < max_count and count > 0:
                n_needed = max_count - count
                oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                dfs.append(oversampled)
        
        return pd.concat(dfs, ignore_index=True)

    def _simple_undersample(self, df: pd.DataFrame, target: str) -> pd.DataFrame:
        """Simple random undersampling - remove majority class rows"""
        counts = df[target].value_counts()
        min_count = int(counts.min())
        
        if min_count == 0:
            # Can't undersample to 0, use next smallest non-zero
            non_zero_counts = counts[counts > 0]
            if len(non_zero_counts) == 0:
                raise ValueError("All classes have 0 samples")
            min_count = int(non_zero_counts.min())
        
        dfs = []
        for cls in counts.index:
            cls_df = df[df[target] == cls]
            count = len(cls_df)
            
            if count > min_count:
                dfs.append(cls_df.sample(min_count, random_state=42))
            elif count > 0:
                dfs.append(cls_df)
        
        return pd.concat(dfs, ignore_index=True)

    def _hybrid_balance(self, df: pd.DataFrame, target: str) -> pd.DataFrame:
        """Undersample majority + oversample minority to median count"""
        counts = df[target].value_counts()
        target_count = int(counts.median())  # Use median, not average
        
        if target_count == 0:
            target_count = max(1, int(counts.max() / 2))
        
        logger.info(f"Hybrid: targeting {target_count} samples per class")

        dfs = []
        for cls in counts.index:
            cls_df = df[df[target] == cls]
            count = len(cls_df)
            
            if count == 0:
                continue
            elif count > target_count:
                dfs.append(cls_df.sample(target_count, random_state=42))
            elif count < target_count:
                dfs.append(cls_df)
                n_needed = target_count - count
                dfs.append(cls_df.sample(n_needed, replace=True, random_state=42))
            else:
                dfs.append(cls_df)
        
        return pd.concat(dfs, ignore_index=True)

    def _smote_balance(self, df: pd.DataFrame, target: str, max_count: int, trace: list = None) -> pd.DataFrame:
        """Pipeline-aware SMOTE/SMOTENC synthetic oversampling"""
        if trace is None: trace = []
        try:
            from imblearn.over_sampling import SMOTE, SMOTENC
            
            # 1. Check if simple oversample is needed (too few samples)
            min_samples = df[target].value_counts().min()
            if min_samples < 2:
                logger.warning("Too few samples for SMOTE, using simple oversample")
                return self._simple_oversample(df, target, max_count)
                
            # 2. Size Cap for SMOTE specifically to prevent matrix exponential inflation
            if len(df) > 50_000:
                 trace.append("WARNING: Dataset size > 50k. Applying SMOTE to large datasets inflates memory heavily. Downsampling to 50k before SMOTE.")
                 df = df.sample(n=50_000, random_state=42)
                 
            # 3. Separate Features and Target
            X = df.drop(columns=[target]).copy()
            y = df[target].copy()

            # 4. Simple robust imputation for SMOTE
            for col in X.columns:
                 if X[col].isna().any():
                     if pd.api.types.is_numeric_dtype(X[col]):
                         X[col].fillna(X[col].median(), inplace=True)
                     else:
                         X[col].fillna(X[col].mode()[0] if not X[col].mode().empty else "Unknown", inplace=True)

            # 5. Identify categorical features
            cat_indices = []
            for i, col in enumerate(X.columns):
                # We categorize true objects/strings as well as numeric columns with < 10 unique values (like 0/1 flags)
                if not pd.api.types.is_numeric_dtype(X[col]) or X[col].nunique() < 10:
                     cat_indices.append(i)
                     X[col] = X[col].astype(str) # Force string for SMOTENC interpolation safety

            # 6. Apply SMOTE variant
            k_neighbors = min(5, max(1, min_samples - 1))
            
            if cat_indices:
                trace.append(f"PIPELINE AWARE: Detected {len(cat_indices)} categorical features. Using SMOTENC to prevent impossible synthetic interpolations (e.g. 0.5 Male).")
                sampler = SMOTENC(categorical_features=cat_indices, k_neighbors=k_neighbors, random_state=42)
            else:
                trace.append("PIPELINE AWARE: All features continuous. Using standard SMOTE.")
                sampler = SMOTE(k_neighbors=k_neighbors, random_state=42)

            X_res, y_res = sampler.fit_resample(X, y)
            
            # 7. Reconstruct
            X_res[target] = y_res
            return X_res

        except ImportError:
            logger.warning("imblearn not installed, using simple oversample")
            return self._simple_oversample(df, target, max_count)
        except Exception as e:
            msg = f"SMOTE variation failed: {e}. Falling back to simple oversample."
            logger.warning(msg)
            if trace is not None: trace.append(msg)
            return self._simple_oversample(df, target, max_count)

    def _tabudiff_balance(self, df: pd.DataFrame, target: str, max_count: int) -> pd.DataFrame:
        """Generate synthetic data for minority classes using TabuDiff"""
        try:
            import genuity
            from genuity.core_generator import TabuDiffBasicAPI

            counts = df[target].value_counts()
            balanced_dfs = [df.copy()]  # Keep original

            for cls in counts.index:
                count = counts[cls]
                n_needed = max_count - count
                
                if n_needed <= 0:
                    continue

                cls_df = df[df[target] == cls]
                
                if len(cls_df) < 5:
                    # Too few samples for training, use simple oversample
                    logger.warning(f"Class '{cls}' has only {len(cls_df)} samples, using oversample")
                    oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                    balanced_dfs.append(oversampled)
                    continue

                logger.info(f"Generating {n_needed} synthetic rows for class '{cls}' using TabuDiff")

                try:
                    # Drop target for generation, we know what class these belong to
                    cls_features = cls_df.drop(columns=[target])
                    
                    preprocessor = genuity.TabularPreprocessor(verbose=False)
                    proc_res = preprocessor.fit_transform(cls_features)
                    proc_df = proc_res.get('preprocessed', cls_features)

                    model = TabuDiffBasicAPI()
                    model.fit_dataframe(proc_df, verbose=False)
                    synthetic_raw = model.generate_dataframe(num_samples=n_needed)

                    # Fix: Assign feature names required by postprocessor
                    if hasattr(preprocessor, 'feature_names_'):
                        synthetic_raw.columns = preprocessor.feature_names_
                    else:
                        # Fallback if property missing, though docs say it exists
                        logger.warning("preprocessor.feature_names_ missing, assuming TabuDiff output columns match")

                    postprocessor = genuity.TabularPostprocessor(preprocessor_object=preprocessor, verbose=False)
                    synthetic_features = postprocessor.inverse_transform_modified_data(synthetic_raw)
                    
                    # Add target column back
                    synthetic_features[target] = cls
                    balanced_dfs.append(synthetic_features)

                except Exception as e:
                    logger.warning(f"TabuDiff failed for class {cls}: {e}, using simple oversample")
                    oversampled = cls_df.sample(n_needed, replace=True, random_state=42)
                    balanced_dfs.append(oversampled)

            return pd.concat(balanced_dfs, ignore_index=True)

        except ImportError as e:
            logger.warning(f"TabuDiff import failed ({e}), falling back to simple oversampling")
            return self._simple_oversample(df, target, max_count)
        except Exception as e:
            logger.warning(f"TabuDiff failed ({e}), falling back to simple oversampling")
            return self._simple_oversample(df, target, max_count)
