"""Row Extension Service - Synced with Data Service"""
import os
import io
import logging
import requests
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional
from scipy import stats
from sklearn.utils import resample
from common.data_utils import load_dataframe_from_content

logger = logging.getLogger(__name__)

# Data Service URL for uploading results
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")


class RowExtensionService:
    """Dataset augmentation - uses GCS URLs and Data Service"""
    
    METHODS = ['bootstrap', 'noise', 'hybrid', 'generator']
    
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
                return f"Row Extension: {context}"
            
            trace_str = self._truncate_context(str(trace), 1000)
            prompt = f"""You are a Generative AI Specialist. 
Summarize this dataset extension.
Highlight the advanced technique used ({method}) and the scale of augmentation ({rows_added} new rows).
Explain how this empowers robust model training.

Trace: {trace_str}
Context: {context}

Output a single visionary sentence."""
            response = llm.invoke(prompt)
            import re
            return re.sub(r'^[\"\'\s]+|[\"\'\s]+$', '', response.content.strip())
        except Exception:
            return f"Row Extension: {context}"

    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL with retry"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = self._request_with_retry("GET", dataset_url, timeout=120)
            return load_dataframe_from_content(response.content, dataset_url)
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")

    def extend_dataset(
        self,
        dataset_url: str,
        user_id: str,
        target_size: Optional[int] = None,
        method: str = 'generator',
        generator_type: str = 'tvae',  # LLM decides: tvae, ctgan, tabudiff, copula
        noise_level: float = 0.1
    ) -> Dict[str, Any]:
        """
        Extend dataset by generating additional rows.
        Downloads from GCS URL, extends, uploads to Data Service.
        
        Methods:
        - bootstrap: Resample with replacement
        - noise: Bootstrap + Gaussian noise on numeric columns
        - hybrid: Bootstrap with noise injection
        - generator: Use Genuity generative model (PREFERRED)
        
        Generator Types (LLM decides based on dataset):
        - tvae: Best for small datasets, mixed types
        - ctgan: Best quality, complex distributions
        - tabudiff: Diffusion models, high fidelity
        - copula: Fast, good for large datasets
        
        Returns dataset_id and dataset_url for orchestrator.
        """
        trace = []
        
        try:
            # Validate method
            if method not in self.METHODS:
                trace.append(f"Invalid method '{method}', defaulting to bootstrap")
                method = 'bootstrap'
            
            # 1. Download dataset
            trace.append("Downloading dataset...")
            df = self._download_dataset(dataset_url)
            original_size = len(df)
            logger.info(f"Loaded dataset: {original_size} rows, {len(df.columns)} columns")
            trace.append(f"Loaded {original_size} rows, {len(df.columns)} columns")
            
            # --- SANITIZATION BLOCK ---
            MAX_ROWS = 500_000
            if original_size > MAX_ROWS:
                msg = f"Dataset large ({original_size}). Sampling to {MAX_ROWS}."
                logger.warning(msg)
                trace.append(msg)
                df = df.sample(n=MAX_ROWS, random_state=42)
                original_size = len(df)
            
            # Drop empty columns
            original_cols = len(df.columns)
            df.dropna(axis=1, how='all', inplace=True)
            if len(df.columns) < original_cols:
                trace.append(f"Dropped {original_cols - len(df.columns)} empty columns")
            
            # 2. Determine target size
            if target_size is None:
                target_size = original_size * 2  # Default: double the dataset
            
            # --- PERFORMANCE CAPS ---
            MAX_TARGET = 1_000_000
            if target_size > MAX_TARGET:
                trace.append(f"Target size {target_size} exceeds limit. Capping to {MAX_TARGET}.")
                target_size = MAX_TARGET
            
            if target_size <= original_size:
                trace.append(f"Target size ({target_size}) <= original ({original_size}). Returning original.")
                result = self._upload_result(df, user_id, 'none', original_size, original_size, 0)
                result["trace"] = trace
                result["summary"] = self._generate_summary(trace, "No extension needed")
                return result
            
            rows_needed = target_size - original_size
            trace.append(f"Need to generate {rows_needed} additional rows")
            
            # 3. Identify numeric columns for noise methods
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            
            # 4. Extend dataset with safe fallback
            try:
                if method == 'generator':
                    trace.append(f"Using Genuity generator ({generator_type})...")
                    extended_df = self._generator_extension(df, target_size, generator_type, trace)
                elif method == 'bootstrap':
                    trace.append("Using bootstrap resampling...")
                    extended_df = self._bootstrap(df, target_size)
                elif method == 'noise':
                    trace.append("Using noise augmentation...")
                    extended_df = self._noise_augmentation(df, target_size, noise_level, numeric_cols)
                elif method == 'hybrid':
                    trace.append("Using hybrid method...")
                    bootstrapped = self._bootstrap(df, target_size)
                    extended_df = self._add_noise_to_df(bootstrapped, noise_level, numeric_cols)
                else:
                    extended_df = self._bootstrap(df, target_size)
            except Exception as e:
                logger.warning(f"Method {method} failed: {e}. Falling back to bootstrap.")
                trace.append(f"Method {method} failed, falling back to bootstrap")
                try:
                    extended_df = self._bootstrap(df, target_size)
                    method = 'bootstrap (fallback)'
                except Exception as boot_e:
                    logger.error(f"Bootstrap fallback failed: {boot_e}. Using Duplication.")
                    trace.append(f"Bootstrap failed: {boot_e}. Falling back to Duplication.")
                    extended_df = self._duplicate_fallback(df, target_size)
                    method = 'duplication (ultimate fallback)'

            extended_size = len(extended_df)
            rows_added = extended_size - original_size
            
            trace.append(f"Extended to {extended_size} rows (+{rows_added})")
            logger.info(f"Extended from {original_size} to {extended_size} rows using {method}")
            
            # 4.5 Compute robust metrics
            metrics = self._compute_metrics(df, extended_df)
            
            # 5. Upload to Data Service
            result = self._upload_result(
                df=extended_df,
                user_id=user_id,
                method=method,
                original_size=original_size,
                extended_size=extended_size,
                rows_added=rows_added,
                metrics=metrics
            )
            
            summary = self._generate_summary(trace, f"Extended {original_size} → {extended_size} rows using {method}")
            result["summary"] = summary
            result["trace"] = trace
            result["generator_type"] = generator_type if method == 'generator' else None
            result["revolutionary_context"] = f"Augmented dataset to {extended_size} rows, enhancing statistical power."
            
            return result
            
        except Exception as e:
            logger.error(f"Extension failed: {e}")
            trace.append(f"Error: {e}")
            raise ValueError(f"Extension failed: {e}")

    def _duplicate_fallback(self, df: pd.DataFrame, target_size: int) -> pd.DataFrame:
        """Ultimate fallback: Simple duplication to reach target size"""
        current_size = len(df)
        if current_size == 0:
             return df
        multiplier = (target_size // current_size) + 1
        extended = pd.concat([df] * multiplier, ignore_index=True)
        return extended.iloc[:target_size]

    def _bootstrap(self, df: pd.DataFrame, target_size: int) -> pd.DataFrame:
        """Simple bootstrapping - resample with replacement"""
        return resample(df, n_samples=target_size, replace=True, random_state=42)

    def _noise_augmentation(
        self,
        df: pd.DataFrame,
        target_size: int,
        noise_level: float,
        numeric_cols: List[str]
    ) -> pd.DataFrame:
        """Bootstrap + add Gaussian noise to continuous columns"""
        bootstrapped = self._bootstrap(df, target_size)
        return self._add_noise_to_df(bootstrapped, noise_level, numeric_cols)

    def _add_noise_to_df(
        self,
        df: pd.DataFrame,
        noise_level: float,
        numeric_cols: List[str]
    ) -> pd.DataFrame:
        """Add Gaussian noise to numeric columns"""
        df_noisy = df.copy()
        
        for col in numeric_cols:
            if col in df.columns:
                col_std = df[col].std()
                if pd.notna(col_std) and col_std > 0:
                    noise = np.random.normal(0, noise_level * col_std, size=len(df))
                    df_noisy[col] = df[col] + noise
        
        return df_noisy

    def _generator_extension(self, df: pd.DataFrame, target_size: int, generator_type: str = 'tvae', trace: list = None) -> pd.DataFrame:
        """
        Extend using Genuity generative models.
        
        Generator Types (LLM decides based on dataset characteristics):
        - tvae: Best for small datasets, mixed types, accepts raw DataFrame
        - ctgan: Best quality, complex distributions
        - tabudiff: Diffusion models, high fidelity
        - copula: Fast, good for large datasets
        """
        if trace is None:
            trace = []
        
        try:
            import genuity
            
            # Activate license
            key = os.getenv("GENUITY_LICENSE_KEY")
            if key:
                genuity.activate_license(key)
            
            num_needed = target_size - len(df)
            if num_needed <= 0:
                return df
            
            trace.append(f"Dataset size: {len(df)} rows, generating {num_needed} synthetic rows")
            trace.append(f"Using generator: {generator_type}")
            
            # === GENERATOR SELECTION (LLM-DECIDED) ===
            generator_type = generator_type.lower().strip()
            
            if generator_type == 'tvae':
                synthetic_df = self._generate_with_tvae(df, num_needed, trace)
            elif generator_type == 'ctgan':
                synthetic_df = self._generate_with_ctgan(df, num_needed, trace)
            elif generator_type == 'tabudiff':
                synthetic_df = self._generate_with_tabudiff(df, num_needed, trace)
            elif generator_type == 'copula':
                synthetic_df = self._generate_with_copula(df, num_needed, trace)
            else:
                # Fallback to TVAE (safest)
                trace.append(f"Unknown generator_type '{generator_type}', using TVAE")
                synthetic_df = self._generate_with_tvae(df, num_needed, trace)
            
            # Concat with original
            extended_df = pd.concat([df, synthetic_df], ignore_index=True)
            trace.append(f"Final extended size: {len(extended_df)}")
            
            return extended_df
            
        except Exception as e:
            logger.warning(f"Generator extension failed: {e}")
            trace.append(f"Generator failed: {e}. Falling back to bootstrap.")
            return self._bootstrap(df, target_size)
    
    def _generate_with_tvae(self, df: pd.DataFrame, n_samples: int, trace: list) -> pd.DataFrame:
        """Generate using TVAE - accepts raw DataFrame directly"""
        from genuity.core_generator import TVAEAPI
        
        model = TVAEAPI()
        model.fit(
            df,
            epochs=500,                  # Good for small datasets
            batch_size=min(100, len(df)) # Adaptive batch size
        )
        synthetic = model.generate(n_samples)
        trace.append(f"TVAE generated {len(synthetic)} rows")
        return synthetic
    
    def _generate_with_ctgan(self, df: pd.DataFrame, n_samples: int, trace: list) -> pd.DataFrame:
        """Generate using CTGAN - needs preprocessed numpy with indices"""
        from genuity.data_processor import TabularPreprocessor, TabularPostprocessor
        from genuity.core_generator import CTGANAPI
        
        # Preprocess
        preprocessor = TabularPreprocessor(verbose=False)
        result = preprocessor.fit_transform(df)
        train_data = result['preprocessed'].values
        output_info = preprocessor.get_output_info()
        
        # Calculate indices
        n_features = train_data.shape[1]
        cat_indices = []
        for info in output_info:
            cat_indices.extend(range(info['start_idx'], info['end_idx']))
        cont_indices = [i for i in range(n_features) if i not in cat_indices]
        
        # Train
        model = CTGANAPI()
        model.fit(
            data=train_data,
            continuous_cols=cont_indices,
            categorical_cols=cat_indices,
            epochs=1000,               # High epochs for best quality
            output_info=output_info
        )
        
        # Generate
        synthetic_data = model.generate(n_samples)
        synthetic_df = pd.DataFrame(synthetic_data, columns=result['preprocessed'].columns)
        
        # Postprocess
        postprocessor = TabularPostprocessor(preprocessor_object=preprocessor)
        final = postprocessor.inverse_transform_modified_data(synthetic_df)
        trace.append(f"CTGAN generated {len(final)} rows")
        return final
    
    def _generate_with_tabudiff(self, df: pd.DataFrame, n_samples: int, trace: list) -> pd.DataFrame:
        """Generate using TabuDiff - needs preprocessed values"""
        from genuity.data_processor import TabularPreprocessor, TabularPostprocessor
        from genuity.core_generator import TabuDiffBasicAPI
        
        # Preprocess
        preprocessor = TabularPreprocessor(verbose=False)
        result = preprocessor.fit_transform(df)
        train_data = result['preprocessed'].values
        
        # Train
        model = TabuDiffBasicAPI()
        model.fit(train_data)
        
        # Generate
        synthetic_data = model.generate_dataframe(num_samples=n_samples)
        synthetic_df = pd.DataFrame(synthetic_data.values, columns=result['preprocessed'].columns)
        
        # Postprocess
        postprocessor = TabularPostprocessor(preprocessor_object=preprocessor)
        final = postprocessor.inverse_transform_modified_data(synthetic_df)
        trace.append(f"TabuDiff generated {len(final)} rows")
        return final
    
    def _generate_with_copula(self, df: pd.DataFrame, n_samples: int, trace: list) -> pd.DataFrame:
        """Generate using Copula - fastest, needs indices and pretransformed=True"""
        from genuity.data_processor import TabularPreprocessor, TabularPostprocessor
        from genuity.core_generator import CopulaAPI
        
        # Preprocess
        preprocessor = TabularPreprocessor(verbose=False)
        result = preprocessor.fit_transform(df)
        train_data = result['preprocessed'].values
        output_info = preprocessor.get_output_info()
        
        # Calculate indices
        n_features = train_data.shape[1]
        cat_indices = []
        for info in output_info:
            cat_indices.extend(range(info['start_idx'], info['end_idx']))
        cont_indices = [i for i in range(n_features) if i not in cat_indices]
        
        # Train
        model = CopulaAPI()
        model.fit(
            data=train_data,
            continuous_cols=cont_indices,
            categorical_cols=cat_indices,
            pretransformed=True,       # Data is already preprocessed
            output_info=output_info
        )
        
        # Generate
        synthetic_data = model.generate(n_samples)
        synthetic_df = pd.DataFrame(synthetic_data, columns=result['preprocessed'].columns)
        
        # Postprocess
        postprocessor = TabularPostprocessor(preprocessor_object=preprocessor)
        final = postprocessor.inverse_transform_modified_data(synthetic_df)
        trace.append(f"Copula generated {len(final)} rows")
        return final

    def _upload_result(
        self,
        df: pd.DataFrame,
        user_id: str,
        method: str,
        original_size: int,
        extended_size: int,
        rows_added: int,
        metrics: Dict[str, float] = None
    ) -> Dict[str, Any]:
        """Upload result to Data Service with retry"""
        csv_data = df.to_csv(index=False)
        
        try:
            response = self._request_with_retry(
                "POST",
                f"{DATA_SERVICE_URL}/upload",
                data={
                    "user_id": user_id,
                    "data": csv_data,
                    "filename": f"extended_{method}_{extended_size}rows.csv"
                },
                timeout=120
            )
            result = response.json()
            
            logger.info(f"Uploaded extended dataset: {result['dataset_id']}")
            
            if metrics is None:
                metrics = {}
                
            return {
                "dataset_id": result["dataset_id"],
                "dataset_url": result["dataset_url"],
                "rows_added": rows_added,
                "original_size": original_size,
                "extended_size": extended_size,
                "method_used": method,
                "Drift_Score": metrics.get("Drift_Score"),
                "Noise_Fidelity": metrics.get("Noise_Fidelity"),
                "Augmentation_Multiplier": metrics.get("Augmentation_Multiplier"),
                "message": f"Extended dataset from {original_size} to {extended_size} rows (+{rows_added}) using {method}"
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload result: {e}")
            raise ValueError(f"Failed to upload result: {e}")

    def _compute_metrics(self, orig_df: pd.DataFrame, extended_df: pd.DataFrame) -> Dict[str, float]:
        """Compute rigorous statistical metrics reflecting data extension quality."""
        metrics = {}
        try:
            # 1. Augmentation Multiplier
            orig_len = len(orig_df)
            ext_len = len(extended_df)
            if orig_len > 0:
                metrics["Augmentation_Multiplier"] = round(float(ext_len / orig_len), 2)
            else:
                metrics["Augmentation_Multiplier"] = 0.0
                
            # 2. Drift Score (Based on KS Test) & 3. Noise Fidelity (Correlation difference)
            num_cols = [c for c in orig_df.columns if pd.api.types.is_numeric_dtype(orig_df[c])]
            
            ks_overlaps = []
            if len(num_cols) > 0:
                for col in num_cols:
                    orig_vals = orig_df[col].dropna()
                    ext_vals = extended_df[col].dropna()
                    if len(orig_vals) > 5 and len(ext_vals) > 5:
                        ks_stat, _ = stats.ks_2samp(orig_vals, ext_vals)
                        ks_overlaps.append(1.0 - ks_stat)
                
                # High overlap = Low drift = High Drift Score (max 100)
                mean_overlap = np.mean(ks_overlaps) if ks_overlaps else 1.0
                metrics["Drift_Score"] = round(float(mean_overlap * 100), 2)
            else:
                metrics["Drift_Score"] = 100.0
                
            # 3. Noise Fidelity
            if len(num_cols) > 1:
                orig_corr = orig_df[num_cols].corr().fillna(0).values
                ext_corr = extended_df[num_cols].corr().fillna(0).values
                mad_corr = np.mean(np.abs(orig_corr - ext_corr))
                
                # Fidelity is higher if the structure is preserved smoothly.
                # Transform MAD (max ~2) to a 0-100 score. Give it some tolerance for noise.
                fidelity = max(0.0, 100.0 - (mad_corr * 100.0))
                metrics["Noise_Fidelity"] = round(float(fidelity), 2)
            else:
                metrics["Noise_Fidelity"] = 100.0
                
        except Exception as e:
            logger.warning(f"Failed to compute row extension metrics: {e}")
            
        return metrics

