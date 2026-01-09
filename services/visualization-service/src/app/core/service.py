"""Visualization service for automated chart generation"""
import os
import uuid
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional
import boto3
import genuity
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats
import io
import json

try:
    import google.generativeai as genai
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False


class VisualizationService:
    """Automated chart generation service"""
    
    CHART_TYPES = [
        'auto', 'histogram', 'kde', 'boxplot', 'violin',
        'scatter', 'line', 'bar', 'correlation', 'pairplot',
        'parallel_coordinates', 'qq_plot', 'distribution_comparison'
    ]
    
    OUTPUT_FORMATS = ['png', 'svg', 'html', 'json']
    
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
        
        # Set seaborn style
        sns.set_style("whitegrid")
        sns.set_palette("husl")
    
    def load_dataset(self, dataset_id: str) -> pd.DataFrame:
        """Load dataset from S3"""
        import io
        parquet_key = f"datasets/{dataset_id}/data.parquet"
        buffer = io.BytesIO()
        self.s3_client.download_fileobj(self.bucket_name, parquet_key, buffer)
        buffer.seek(0)
        return pd.read_parquet(buffer)
    
    def create_visualization(
        self,
        dataset_id: str,
        chart_type: str = 'auto',
        columns: Optional[List[str]] = None,
        config: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Create visualization for dataset
        
        Args:
            dataset_id: Dataset to visualize
            chart_type: Type of chart ('auto' for automatic selection)
            columns: Columns to visualize (None = all)
            config: Chart configuration (title, colors, etc.)
        
        Returns:
            Visualization metadata
        """
        if chart_type not in self.CHART_TYPES:
            raise ValueError(f"Invalid chart_type: {chart_type}")
        
        config = config or {}
        
        # Load dataset
        df = self.load_dataset(dataset_id)
        
        # Select columns
        if columns:
            df = df[columns]
        
        # Auto-select chart type if needed
        if chart_type == 'auto':
            chart_type = self._auto_select_chart_type(df, columns)
        
        # Generate visualization
        output_format = config.get('output_format', 'png')
        interactive = config.get('interactive', False)
        
        if interactive:
            fig = self._create_plotly_chart(df, chart_type, config)
            viz_data = self._save_plotly_chart(fig, output_format)
        else:
            fig = self._create_matplotlib_chart(df, chart_type, config)
            viz_data = self._save_matplotlib_chart(fig, output_format)
        
        # Generate viz ID
        viz_id = f"viz_{dataset_id[:8]}_{chart_type}_{uuid.uuid4().hex[:8]}"
        
        # Upload to S3
        storage_path = self._upload_visualization(viz_id, viz_data, output_format)
        
        # Metadata
        metadata = {
            'visualization_id': viz_id,
            'dataset_id': dataset_id,
            'chart_type': chart_type,
            'columns': columns or list(df.columns),
            'output_format': output_format,
            'interactive': interactive,
            'storage_path': storage_path
        }
        
        return metadata
    
    def _auto_select_chart_type(self, df: pd.DataFrame, columns: Optional[List[str]]) -> str:
        """Auto-select appropriate chart type"""
        if columns is None or len(columns) == 0:
            # Full dataset - correlation heatmap
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            if len(numeric_cols) > 1:
                return 'correlation'
            else:
                return 'histogram'
        
        elif len(columns) == 1:
            # Single column - histogram
            return 'histogram'
        
        elif len(columns) == 2:
            col1_type = df[columns[0]].dtype
            col2_type = df[columns[1]].dtype
            
            # Both numeric - scatter
            if np.issubdtype(col1_type, np.number) and np.issubdtype(col2_type, np.number):
                return 'scatter'
            # One categorical - bar
            else:
                return 'bar'
        
        else:
            # Multiple columns - pairplot or correlation
            numeric_cols = df[columns].select_dtypes(include=[np.number]).columns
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
        title = config.get('title', f'{chart_type.title()} Chart')
        figsize = config.get('figsize', (10, 6))
        
        fig, ax = plt.subplots(figsize=figsize)
        
        if chart_type == 'histogram':
            col = df.columns[0]
            ax.hist(df[col].dropna(), bins=30, edgecolor='black', alpha=0.7)
            ax.set_xlabel(col)
            ax.set_ylabel('Frequency')
            ax.set_title(f'Histogram of {col}')
        
        elif chart_type == 'kde':
            col = df.columns[0]
            df[col].dropna().plot.kde(ax=ax)
            ax.set_xlabel(col)
            ax.set_ylabel('Density')
            ax.set_title(f'KDE Plot of {col}')
        
        elif chart_type == 'boxplot':
            df.boxplot(ax=ax)
            ax.set_title('Box Plot')
        
        elif chart_type == 'scatter':
            col1, col2 = df.columns[0], df.columns[1]
            ax.scatter(df[col1], df[col2], alpha=0.5)
            ax.set_xlabel(col1)
            ax.set_ylabel(col2)
            ax.set_title(f'{col1} vs {col2}')
        
        elif chart_type == 'correlation':
            numeric_df = df.select_dtypes(include=[np.number])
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
            col = df.columns[0]
            stats.probplot(df[col].dropna(), dist="norm", plot=ax)
            ax.set_title(f'Q-Q Plot of {col}')
        
        else:
            ax.text(0.5, 0.5, f'Chart type "{chart_type}" not yet implemented',
                   ha='center', va='center', fontsize=12)
        
        plt.title(title)
        plt.tight_layout()
        
        return fig
    
    def _create_plotly_chart(
        self,
        df: pd.DataFrame,
        chart_type: str,
        config: Dict[str, Any]
    ) -> go.Figure:
        """Create interactive plotly chart"""
        title = config.get('title', f'{chart_type.title()} Chart')
        
        if chart_type == 'histogram':
            col = df.columns[0]
            fig = px.histogram(df, x=col, title=title)
        
        elif chart_type == 'scatter':
            col1, col2 = df.columns[0], df.columns[1]
            fig = px.scatter(df, x=col1, y=col2, title=title)
        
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
            # Fallback
            fig = go.Figure()
            fig.add_annotation(text=f'Chart type "{chart_type}" not yet implemented',
                             xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False)
        
        fig.update_layout(title=title)
        return fig
    
    def _save_matplotlib_chart(self, fig: plt.Figure, output_format: str) -> bytes:
        """Save matplotlib figure to bytes"""
        buffer = io.BytesIO()
        fig.savefig(buffer, format=output_format, dpi=300, bbox_inches='tight')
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
            # Convert to image
            img_bytes = fig.to_image(format=output_format)
            return img_bytes
    
    def _upload_visualization(
        self,
        viz_id: str,
        viz_data: bytes,
        output_format: str
    ) -> str:
        """Upload visualization to S3"""
        viz_key = f"visualizations/{viz_id}/chart.{output_format}"
        
        self.s3_client.put_object(
            Bucket=self.bucket_name,
            Key=viz_key,
            Body=viz_data,
            ContentType=self._get_content_type(output_format)
        )
        
        return f"s3://{self.bucket_name}/{viz_key}"

    def generate_report(self, dataset_id: str) -> Dict[str, Any]:
        """
        Generate a comprehensive report with multiple graphs and LLM analysis.
        """
        df = self.load_dataset(dataset_id)
        
        # 1. Compute summary stats
        desc = df.describe(include='all').to_dict()
        # Convert to string for prompt, truncating if too large
        desc_str = json.dumps(desc, default=str)[:10000]
        
        # 2. Get LLM Analysis
        analysis = "LLM Analysis unavailable (Gemini API key missing or library not installed)."
        if HAS_GENAI:
            api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
            if api_key:
                try:
                    genai.configure(api_key=api_key)
                    model = genai.GenerativeModel('gemini-pro')
                    prompt = f"Analyze the following dataset statistics and provide a comprehensive data quality and insights report. Identify potential issues, outliers, and patterns.\n\nStats:\n{desc_str}"
                    response = model.generate_content(prompt)
                    analysis = response.text
                except Exception as e:
                    analysis = f"LLM Generation failed: {e}"
        
        # 3. Generate "many graphs"
        # We'll generate a few standard ones
        charts = []
        
        # A. Histograms for top 3 numeric
        numeric_cols = df.select_dtypes(include=[np.number]).columns[:3]
        for col in numeric_cols:
            meta = self.create_visualization(dataset_id, 'histogram', [col], {'title': f'Distribution of {col}'})
            charts.append(meta)
            
        # B. Bar charts for top 3 categorical
        cat_cols = df.select_dtypes(include=['object', 'category']).columns[:3]
        for col in cat_cols:
            if df[col].nunique() < 50: # Only if feasible
                meta = self.create_visualization(dataset_id, 'bar', [col], {'title': f'Counts of {col}'})
                charts.append(meta)
                
        # C. Correlation if enough numeric
        if len(numeric_cols) > 1:
            meta = self.create_visualization(dataset_id, 'correlation', None, {'title': 'Correlation Matrix'})
            charts.append(meta)

        # 4. Save Report (JSON for now, or Markdown)
        report_content = {
            "dataset_id": dataset_id,
            "analysis": analysis,
            "charts": charts,
            "generated_at": str(pd.Timestamp.now())
        }
        
        # Upload report
        report_id = f"report_{dataset_id[:8]}_{uuid.uuid4().hex[:8]}"
        report_key = f"reports/{report_id}.json"
        
        self.s3_client.put_object(
            Bucket=self.bucket_name,
            Key=report_key,
            Body=json.dumps(report_content).encode('utf-8'),
            ContentType='application/json'
        )
        
        return {
            "report_id": report_id,
            "report_path": f"s3://{self.bucket_name}/{report_key}",
            "analysis_preview": analysis[:200] + "...",
            "charts_generated": len(charts)
        }
    
    def _get_content_type(self, output_format: str) -> str:
        """Get MIME type for output format"""
        content_types = {
            'png': 'image/png',
            'svg': 'image/svg+xml',
            'html': 'text/html',
            'json': 'application/json'
        }
        return content_types.get(output_format, 'application/octet-stream')
