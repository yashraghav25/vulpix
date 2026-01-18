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
        'qq_plot', 'distribution_comparison'
    ]
    
    def __init__(self):
        """Initialize service with seaborn styling"""
        sns.set_style("whitegrid")
        sns.set_palette("husl")

    def _download_dataset(self, dataset_url: str) -> pd.DataFrame:
        """Download dataset from GCS signed URL"""
        try:
            logger.info("Downloading dataset from GCS URL")
            response = requests.get(dataset_url, timeout=120)
            response.raise_for_status()
            return pd.read_csv(io.StringIO(response.text))
        except Exception as e:
            raise ValueError(f"Failed to download dataset: {e}")

    def create_visualization(
        self,
        dataset_url: str,
        user_id: str,
        chart_type: str = 'auto',
        columns: Optional[List[str]] = None,
        config: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Create visualization for dataset.
        Downloads from GCS URL, creates chart, uploads to Data Service.
        
        Returns artifact_id and artifact_url for orchestrator.
        """
        if chart_type not in self.CHART_TYPES:
            raise ValueError(f"Invalid chart_type: {chart_type}. Valid: {self.CHART_TYPES}")
        
        config = config or {}
        
        # 1. Download dataset
        df = self._download_dataset(dataset_url)
        logger.info(f"Loaded dataset: {len(df)} rows, {len(df.columns)} columns")
        
        # 2. Select columns
        if columns:
            valid_columns = [c for c in columns if c in df.columns]
            if valid_columns:
                df = df[valid_columns]
        
        columns_used = list(df.columns)
        
        # 3. Auto-select chart type if needed
        if chart_type == 'auto':
            chart_type = self._auto_select_chart_type(df, columns)
        
        # 4. Generate visualization
        output_format = config.get('output_format', 'png')
        interactive = config.get('interactive', False)
        
        if interactive:
            fig = self._create_plotly_chart(df, chart_type, config)
            viz_data = self._save_plotly_chart(fig, output_format)
        else:
            fig = self._create_matplotlib_chart(df, chart_type, config)
            viz_data = self._save_matplotlib_chart(fig, output_format)
        
        # 5. Upload to Data Service /upload-artifact
        filename = f"{chart_type}_chart.{output_format}"
        result = self._upload_artifact(viz_data, user_id, filename, output_format)
        
        return {
            "artifact_id": result["artifact_id"],
            "artifact_url": result["artifact_url"],
            "chart_type": chart_type,
            "columns_used": columns_used,
            "message": f"Created {chart_type} chart visualizing {len(columns_used)} column(s)"
        }

    def _upload_artifact(
        self,
        data: bytes,
        user_id: str,
        filename: str,
        output_format: str
    ) -> Dict[str, Any]:
        """Upload visualization to Data Service /upload-artifact"""
        content_type = self._get_content_type(output_format)
        
        try:
            # Create temp file for upload
            with tempfile.NamedTemporaryFile(suffix=f'.{output_format}', delete=False) as tmp:
                tmp.write(data)
                tmp_path = tmp.name
            
            with open(tmp_path, 'rb') as f:
                response = requests.post(
                    f"{DATA_SERVICE_URL}/upload-artifact",
                    data={
                        "user_id": user_id,
                        "artifact_type": "visualization"
                    },
                    files={
                        "file": (filename, f, content_type)
                    },
                    timeout=120
                )
            
            # Clean up temp file
            os.unlink(tmp_path)
            
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Uploaded visualization: {result['artifact_id']}")
            
            return {
                "artifact_id": result["artifact_id"],
                "artifact_url": result["artifact_url"]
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
                fig = px.bar(value_counts, x=col, y='count', title=title)
            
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
