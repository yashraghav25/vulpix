"""Visualization service - Synced with Data Service"""
import os
import io
import uuid
import logging
import tempfile
import requests
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional

import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats

logger = logging.getLogger(__name__)

# Data Service URL for uploading artifacts
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")


class VisualizationService:
    """Chart generation service - uses GCS URLs and Data Service"""
    
    CHART_TYPES = [
        'auto', 'histogram', 'kde', 'boxplot', 'violin',
        'scatter', 'line', 'bar', 'correlation', 'pairplot',
        'qq_plot', 'distribution_comparison', 'pie', 'all'
    ]
    
    def __init__(self):
        """Initialize service with seaborn styling and LLM"""
        sns.set_style("whitegrid")
        sns.set_palette("husl")
        self.llm = self._get_llm()

    def _get_llm(self):
        """Get LLM instance - supports OpenAI and Gemini"""
        openai_key = os.getenv("OPENAI_API_KEY")
        if openai_key:
            try:
                from langchain_openai import ChatOpenAI
                return ChatOpenAI(model="gpt-4o-mini", openai_api_key=openai_key, temperature=0.3)
            except ImportError:
                return None
        
        gemini_key = os.getenv("GEMINI_API_KEY")
        if gemini_key:
            try:
                from langchain_google_genai import ChatGoogleGenerativeAI
                return ChatGoogleGenerativeAI(model="gemini-1.5-flash", google_api_key=gemini_key, temperature=0.3)
            except ImportError:
                return None
        return None

    def _request_with_retry(self, method, url, **kwargs):
        """Execute HTTP request with simple retry logic (3 retries)"""
        import time
        for attempt in range(3):
            try:
                response = requests.request(method, url, **kwargs)
                response.raise_for_status()
                return response
            except requests.exceptions.RequestException as e:
                if attempt == 2:
                    raise e
                logger.warning(f"Request failed (attempt {attempt+1}/3): {e}. Retrying...")
                time.sleep(1)

    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL with retries"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = self._request_with_retry("GET", dataset_url, timeout=120)
            return pd.read_csv(io.StringIO(response.text))
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")

    def create_visualization(
        self,
        dataset_url: str,
        user_id: str,
        chart_type: str = 'auto',
        columns: Optional[List[str]] = None,
        config: Dict[str, Any] = None,
        thread_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create visualization for dataset.
        Downloads from GCS URL, creates chart, uploads to Data Service.
        """
        trace = []
        
        # --- SANITIZATION & SAFETY (Early) ---
        # 1. Validate Chart Type (Path Traversal/Injection Protection)
        import re
        if chart_type and not re.match(r'^[a-z0-9_]+$', chart_type):
            trace.append(f"Invalid characters in chart_type '{chart_type}'. Reverting to 'auto'.")
            chart_type = 'auto'

        if chart_type not in self.CHART_TYPES:
            raise ValueError(f"Invalid chart_type: {chart_type}. Valid: {self.CHART_TYPES}")
        
        config = config or {}
        
        try:
            # 1. Download dataset
            trace.append(f"Downloading dataset from {dataset_url}")
            df = self._download_dataset(dataset_url)
            
            # 2. Infinite Value Handling (Replace inf with NaN before processing)
            df.replace([np.inf, -np.inf], np.nan, inplace=True)
            
            logger.info(f"Loaded dataset: {len(df)} rows, {len(df.columns)} columns")
            trace.append(f"Loaded {len(df)} rows")
            
            # 3. Memory Safety Check & Sampling
            MAX_ROWS = 1_000_000
            if len(df) > MAX_ROWS:
                trace.append(f"Dataset too large ({len(df)} rows). Forcing sample of 50,000.")
                df = df.sample(50000, random_state=42)
            elif len(df) > 100_000:
                # Time Series Safety: For line charts, random sampling destroys order. Use tail.
                if chart_type == 'line' or 'date' in str(df.columns).lower():
                    trace.append(f"Dataset large ({len(df)} rows). Using last 50,000 rows for Time Series safety.")
                    df = df.tail(50000)
                else:
                    trace.append(f"Dataset large ({len(df)} rows). Sampling 50,000 for performance.")
                    df = df.sample(50000, random_state=42)
            
            # 4. Drop entirely empty columns
            df.dropna(axis=1, how='all', inplace=True)
            
            # 5. Select columns & Handle NaNs explicitly
            if columns:
                valid_columns = [c for c in columns if c in df.columns]
                if valid_columns:
                    df = df[valid_columns]
                    trace.append(f"Selected columns: {valid_columns}")
            
            columns_used = list(df.columns)
            
            # Explicit NaN Dropping for chosen columns
            original_len = len(df)
            df.dropna(inplace=True)
            dropped = original_len - len(df)
            if dropped > 0:
                trace.append(f"Dropped {dropped} rows containing missing values to rectify plot.")
            
            # 3. Auto-select chart type if needed
            if chart_type == 'auto':
                chart_type = self._auto_select_chart_type(df, columns)
                trace.append(f"Auto-selected chart type: {chart_type}")
            
            # --- HANDLE 'ALL' MODE ---
            if chart_type == 'all':
                trace.append("Generating ALL applicable chart types.")
                generated_artifacts = []
                
                # Determine applicable charts
                candidates = ['histogram', 'boxplot', 'scatter', 'correlation', 'bar', 'pie', 'kde']
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                cat_cols = df.select_dtypes(include=['object', 'category']).columns
                
                final_charts = []
                for cand in candidates:
                    if cand in ['scatter', 'correlation'] and len(numeric_cols) < 2:
                        continue
                    if cand in ['pie', 'bar'] and len(cat_cols) == 0:
                        continue
                    final_charts.append(cand)
                
                trace.append(f"Selected charts for 'all' mode: {final_charts}")
                
                output_format = config.get('output_format', 'png')
                interactive = config.get('interactive', False)
                
                for c_type in final_charts:
                    try:
                        # Temporary config for title
                        sub_config = config.copy()
                        sub_config['title'] = f"{c_type.title()} (All Mode)"
                        
                        if interactive:
                            fig = self._create_plotly_chart(df, c_type, sub_config)
                            viz_data = self._save_plotly_chart(fig, output_format)
                        else:
                            fig = self._create_matplotlib_chart(df, c_type, sub_config)
                            viz_data = self._save_matplotlib_chart(fig, output_format)
                        
                        filename = f"{c_type}_chart.{output_format}"
                        res = self._upload_artifact(viz_data, user_id, filename, output_format, thread_id)
                        generated_artifacts.append({
                            "type": c_type,
                            "artifact_id": res["artifact_id"],
                            "artifact_url": res["artifact_url"],
                            "metadata": res.get("metadata", {})
                        })
                    except Exception as loop_e:
                        trace.append(f"Failed to generate {c_type} in 'all' mode: {loop_e}")
                
                if not generated_artifacts:
                    raise ValueError("Failed to generate any charts in 'all' mode.")
                
                # Use the first one as primary
                primary = generated_artifacts[0]
                
                summary = self._generate_summary(trace, "Multiple Charts (All Mode)", columns_used)
                
                return {
                    "artifact_id": primary["artifact_id"],
                    "artifact_url": primary["artifact_url"],
                    "artifacts": generated_artifacts,
                    "chart_type": "all",
                    "columns_used": columns_used,
                    "message": f"Generated {len(generated_artifacts)} charts: {[a['type'] for a in generated_artifacts]}",
                    "summary": summary,
                    "trace": trace,
                    "revolutionary_context": f"Comprehensive visual analysis generated {len(generated_artifacts)} perspectives."
                }

            # 4. Generate visualization (Standard Single Mode)
            output_format = config.get('output_format', 'png')
            interactive = config.get('interactive', False)
            
            trace.append(f"Generating {chart_type} chart (interactive={interactive})")
            
            if interactive:
                fig = self._create_plotly_chart(df, chart_type, config)
                viz_data = self._save_plotly_chart(fig, output_format)
            else:
                fig = self._create_matplotlib_chart(df, chart_type, config)
                viz_data = self._save_matplotlib_chart(fig, output_format)
            
            # 5. Upload to Data Service /upload-artifact
            filename = f"{chart_type}_chart.{output_format}"
            result = self._upload_artifact(viz_data, user_id, filename, output_format, thread_id)
            
            # 6. Generate Summary
            summary = self._generate_summary(trace, chart_type, columns_used)
            
            return {
                "artifact_id": result["artifact_id"],
                "artifact_url": result["artifact_url"],
                "chart_type": chart_type,
                "columns_used": columns_used,
                "message": f"Created {chart_type} chart visualizing {len(columns_used)} column(s)",
                "summary": summary,
                "trace": trace,
                "metadata": result.get("metadata", {}),
                "revolutionary_context": f"Visualized {len(columns_used)} dimensions using {chart_type} logic to reveal hidden patterns."
            }
            
        except Exception as e:
            logger.error(f"Visualization failed: {e}")
            
            # --- STRATEGY CHAIN FALLBACK ---
            # Attempt simpler charts before giving up to Error Image
            
            trace.append(f"Primary chart '{chart_type}' failed. Attempting strategy fallback.")
            
            # Define fallback: simpler chart type
            fallback_chart = 'histogram' # Default simplest univariate
            if chart_type == 'histogram':
                 fallback_chart = 'bar' # Try bar if hist fails
            
            try:
                # Only attempt fallback if we haven't already tried it
                if chart_type != fallback_chart:
                    logger.info(f"Fallback Strategy: Creating {fallback_chart}...")
                    
                    # Force simplest config
                    config = config or {}
                    config['title'] = f"Fallback: {fallback_chart.title()} of Data"
                    
                    # Generate simple chart fallback
                    if interactive:
                        fig = self._create_plotly_chart(df, fallback_chart, config)
                        viz_data = self._save_plotly_chart(fig, output_format)
                    else:
                        fig = self._create_matplotlib_chart(df, fallback_chart, config)
                        viz_data = self._save_matplotlib_chart(fig, output_format)
                        
                    # Upload
                    filename = f"fallback_{fallback_chart}.{output_format}"
                    result = self._upload_artifact(viz_data, user_id, filename, output_format, thread_id)
                    
                    summary = self._generate_summary(trace, f"Fallback {fallback_chart.title()} Chart")
                    
                    return {
                        "artifact_id": result["artifact_id"],
                        "artifact_url": result["artifact_url"],
                        "chart_type": fallback_chart,
                        "columns_used": columns_used,
                        "message": f"Primary chart failed. Created {fallback_chart} as fallback.",
                        "summary": summary,
                        "trace": trace,
                        "chart_type": fallback_chart,
                        "revolutionary_context": f"Simulated alternative visual perspective ({fallback_chart}) to maintain insight flow."
                    }
                    
            except Exception as fb_e:
                trace.append(f"Fallback chart '{fallback_chart}' failed: {fb_e}")
                logger.warning(f"Fallback chart {fallback_chart} failed: {fb_e}")
            
            
            # Ultimate Fallback: Error Placeholder Image
            trace.append(f"CRITICAL FAILURE: {e}. Fallback to Error Image.")
            
            try:
                # Generate simple "Error" image
                fig = plt.figure(figsize=(6, 4))
                plt.text(0.5, 0.5, f"Visualization Failed\n{str(e)[:50]}...", 
                         ha='center', va='center', color='red', wrap=True)
                plt.axis('off')
                
                # Save
                output_format = config.get('output_format', 'png') if config else 'png'
                viz_data = self._save_matplotlib_chart(fig, output_format)
                
                # Upload
                filename = f"error_fallback.{output_format}"
                result = self._upload_artifact(viz_data, user_id, filename, output_format, thread_id)
                
                return {
                    "artifact_id": result["artifact_id"],
                    "artifact_url": result["artifact_url"],
                    "chart_type": "error_fallback",
                    "columns_used": [],
                    "message": f"Visualization generation failed ({e}). Returned placeholder.",
                    "summary": f"Visualization failed due to error: {e}.",
                    "trace": trace,
                    "revolutionary_context": "Maintained interface continuity via error-handling visualization fallback."
                }
            except Exception as inner_e:
                 logger.error(f"Fallback failed: {inner_e}")
                 raise ValueError(f"Visualization and fallback failed: {e} -> {inner_e}")

    def _generate_summary(self, trace: list, chart_type: str, columns: list) -> str:
        """Generate logical summary of the visualization"""
        try:
            if self.llm:
                col_str = ", ".join(columns[:5])
                prompt = f"""You are a Data Visualization Virtuoso.
Summarize this visualization.
Explain how the {chart_type} chart illuminates relationships in the columns: {col_str}.
Why does this visual unlock new understanding?

Trace: {chr(10).join(trace)}

Output a single "Revolutionary" sentence impacting the viewer."""
                response = self.llm.invoke(prompt)
                return response.content.strip()
            return f"Created {chart_type} chart for {len(columns)} columns."
        except Exception:
            return f"Created {chart_type} chart."

    def _upload_artifact(
        self,
        data: bytes,
        user_id: str,
        filename: str,
        output_format: str,
        thread_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Upload visualization to Data Service with retries"""
        content_type = self._get_content_type(output_format)
        
        try:
            # Create temp file for upload
            with tempfile.NamedTemporaryFile(suffix=f'.{output_format}', delete=False) as tmp:
                tmp.write(data)
                tmp_path = tmp.name
            
            with open(tmp_path, 'rb') as f:
                response = self._request_with_retry(
                    "POST",
                    f"{DATA_SERVICE_URL}/upload-artifact",
                    data={
                        "user_id": user_id,
                        "artifact_type": "visualization",
                        "thread_id": thread_id
                    },
                    files={
                        "file": (filename, f, content_type)
                    },
                    timeout=120
                )
            
            # Clean up temp file
            os.unlink(tmp_path)
            
            result = response.json()
            logger.info(f"Uploaded visualization: {result['artifact_id']}")
            
            return {
                "artifact_id": result["artifact_id"],
                "artifact_url": result["artifact_url"],
                "metadata": result.get("metadata", {})
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to upload visualization: {e}")
            raise ValueError(f"Failed to upload visualization: {e}")

    def _auto_select_chart_type(self, df: pd.DataFrame, columns: Optional[List[str]]) -> str:
        """Auto-select appropriate chart type based on data"""
        col_count = len(df.columns)
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        
        if col_count == 0:
            return 'histogram'
        elif col_count == 1:
            if len(numeric_cols) == 1:
                return 'histogram'
            else:
                return 'bar'
        elif col_count == 2:
            if len(numeric_cols) == 2:
                return 'scatter'
            else:
                return 'bar'
        else:
            if len(numeric_cols) > 1:
                return 'correlation'
            else:
                return 'bar'

    def _create_matplotlib_chart(
        self,
        df: pd.DataFrame,
        chart_type: str,
        config: Dict[str, Any]
    ) -> plt.Figure:
        """Create matplotlib/seaborn chart"""
        title = config.get('title', f'{chart_type.replace("_", " ").title()} Chart')
        figsize = config.get('figsize', (10, 6))
        
        fig, ax = plt.subplots(figsize=figsize)
        
        try:
            if chart_type == 'histogram':
                col = df.select_dtypes(include=[np.number]).columns[0]
                ax.hist(df[col].dropna(), bins=30, edgecolor='black', alpha=0.7)
                ax.set_xlabel(col)
                ax.set_ylabel('Frequency')
                ax.set_title(f'Histogram of {col}')
            
            elif chart_type == 'kde':
                col = df.select_dtypes(include=[np.number]).columns[0]
                df[col].dropna().plot.kde(ax=ax)
                ax.set_xlabel(col)
                ax.set_ylabel('Density')
                ax.set_title(f'KDE Plot of {col}')
            
            elif chart_type == 'boxplot':
                numeric_df = df.select_dtypes(include=[np.number])
                numeric_df.boxplot(ax=ax)
                ax.set_title('Box Plot')
            
            elif chart_type == 'scatter':
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                if len(numeric_cols) >= 2:
                    col1, col2 = numeric_cols[0], numeric_cols[1]
                    ax.scatter(df[col1], df[col2], alpha=0.5)
                    ax.set_xlabel(col1)
                    ax.set_ylabel(col2)
                    ax.set_title(f'{col1} vs {col2}')
            
            elif chart_type == 'correlation':
                numeric_df = df.select_dtypes(include=[np.number])
                if len(numeric_df.columns) > 1:
                    corr = numeric_df.corr()
                    sns.heatmap(corr, annot=True, fmt='.2f', cmap='coolwarm', ax=ax)
                    ax.set_title('Correlation Heatmap')
            
            elif chart_type == 'bar':
                col = df.columns[0]
                value_counts = df[col].value_counts().head(10)
                value_counts.plot.bar(ax=ax)
                ax.set_xlabel(col)
                ax.set_ylabel('Count')
                ax.set_title(f'Top 10 {col} Values')
                plt.xticks(rotation=45, ha='right')
                ax.set_title(f'Top 10 {col} Values')
                plt.xticks(rotation=45, ha='right')
            
            elif chart_type == 'pie':
                cat_cols = df.select_dtypes(include=['object', 'category']).columns
                if len(cat_cols) > 0:
                    col = cat_cols[0]
                else:
                    col = df.columns[0] # Fallback
                counts = df[col].value_counts().head(10)
                ax.pie(counts, labels=counts.index, autopct='%1.1f%%')
                ax.set_title(f'Pie Chart of {col}')
            
            elif chart_type == 'qq_plot':
                col = df.select_dtypes(include=[np.number]).columns[0]
                stats.probplot(df[col].dropna(), dist="norm", plot=ax)
                ax.set_title(f'Q-Q Plot of {col}')
            
            else:
                ax.text(0.5, 0.5, f'Chart type "{chart_type}" - generating basic histogram',
                       ha='center', va='center', fontsize=12)
                # Fallback to histogram
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                if len(numeric_cols) > 0:
                    ax.hist(df[numeric_cols[0]].dropna(), bins=30)
                    
        except Exception as e:
            ax.text(0.5, 0.5, f'Error creating chart: {str(e)[:50]}',
                   ha='center', va='center', fontsize=12)
        
        plt.tight_layout()
        return fig

    def _create_plotly_chart(
        self,
        df: pd.DataFrame,
        chart_type: str,
        config: Dict[str, Any]
    ) -> go.Figure:
        """Create interactive plotly chart"""
        title = config.get('title', f'{chart_type.replace("_", " ").title()} Chart')
        
        try:
            if chart_type == 'histogram':
                col = df.select_dtypes(include=[np.number]).columns[0]
                fig = px.histogram(df, x=col, title=title)
            
            elif chart_type == 'scatter':
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                if len(numeric_cols) >= 2:
                    fig = px.scatter(df, x=numeric_cols[0], y=numeric_cols[1], title=title)
                else:
                    fig = go.Figure()
            
            elif chart_type == 'correlation':
                numeric_df = df.select_dtypes(include=[np.number])
                corr = numeric_df.corr()
                fig = px.imshow(corr, text_auto=True, title=title, color_continuous_scale='RdBu_r')
            
            elif chart_type == 'bar':
                col = df.columns[0]
                value_counts = df[col].value_counts().head(10).reset_index()
                value_counts.columns = [col, 'count']
                value_counts.columns = [col, 'count']
                fig = px.bar(value_counts, x=col, y='count', title=title)

            elif chart_type == 'pie':
                cat_cols = df.select_dtypes(include=['object', 'category']).columns
                if len(cat_cols) > 0:
                    col = cat_cols[0]
                else:
                    col = df.columns[0]
                counts = df[col].value_counts().head(10).reset_index()
                counts.columns = [col, 'count']
                fig = px.pie(counts, values='count', names=col, title=title)
            
            elif chart_type == 'boxplot':
                fig = px.box(df, title=title)
            
            else:
                fig = go.Figure()
                fig.add_annotation(text=f'Chart type "{chart_type}" - fallback',
                                 xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False)
            
            fig.update_layout(title=title)
            return fig
            
        except Exception as e:
            fig = go.Figure()
            fig.add_annotation(text=f'Error: {str(e)[:50]}',
                             xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False)
            return fig

    def _save_matplotlib_chart(self, fig: plt.Figure, output_format: str) -> bytes:
        """Save matplotlib figure to bytes"""
        buffer = io.BytesIO()
        fig.savefig(buffer, format=output_format, dpi=150, bbox_inches='tight')
        plt.close(fig)
        buffer.seek(0)
        return buffer.read()

    def _save_plotly_chart(self, fig: go.Figure, output_format: str) -> bytes:
        """Save plotly figure to bytes"""
        if output_format == 'html':
            html = fig.to_html(include_plotlyjs='cdn')
            return html.encode()
        elif output_format == 'json':
            import json
            return json.dumps(fig.to_dict()).encode()
        else:
            # PNG/other image formats
            try:
                img_bytes = fig.to_image(format=output_format)
                return img_bytes
            except Exception:
                # Fallback to matplotlib
                logger.warning("Plotly image export failed, falling back to matplotlib")
                buffer = io.BytesIO()
                fig.write_image(buffer, format=output_format)
                buffer.seek(0)
                return buffer.read()

    def _get_content_type(self, output_format: str) -> str:
        """Get MIME type for output format"""
        content_types = {
            'png': 'image/png',
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'svg': 'image/svg+xml',
            'html': 'text/html',
            'json': 'application/json',
            'pdf': 'application/pdf'
        }
        return content_types.get(output_format, 'application/octet-stream')
