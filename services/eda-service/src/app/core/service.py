"""Core EDA Service Logic — Tool Agent Integrated & Robust Artifact Generation"""
import os
import io
import logging
import requests
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg') # Non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, Any, List, Optional, Tuple
from scipy import stats
from common.data_utils import load_dataframe_from_content

from .tool_agent import EDAToolAgent

logger = logging.getLogger(__name__)

# Service URLs
DATA_SERVICE_URL = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")

# Connection Pooling for Uploads
_UPLOAD_SESSION = requests.Session()
_UPLOAD_SESSION.mount("http://", requests.adapters.HTTPAdapter(pool_connections=20, pool_maxsize=20))

# =============================================================================
# DATASET DOWNLOAD — Vulpix pattern (BytesIO Fix)
# =============================================================================

def _download_dataset(dataset_url: str) -> pd.DataFrame:
    """Download dataset from GCS signed URL."""
    try:
        logger.info("Downloading dataset from GCS URL")
        resp = requests.get(dataset_url, timeout=120)
        resp.raise_for_status()
        # Use load_dataframe_from_content for robust parsing of multiple formats
        return load_dataframe_from_content(resp.content, dataset_url)
    except Exception as e:
        logger.error(f"Download failed: {e}")
        raise ValueError(f"Failed to download dataset: {e}")


# =============================================================================
# ARTIFACT GENERATION
# =============================================================================

def _generate_plots(df: pd.DataFrame, plot_types: List[str], focus_cols: List[str]) -> List[Dict[str, Any]]:
    """Generate requested plots and return as bytes + metadata."""
    artifacts = []
    
    # Filter numeric/categorical
    numeric_df = df.select_dtypes(include=["number"])
    categorical_df = df.select_dtypes(include=["object", "category"])
    
    # Limit target columns for plotting to prevent performance degradation
    if focus_cols:
        target_numeric = [c for c in focus_cols if c in numeric_df.columns][:8]
        target_categorical = [c for c in focus_cols if c in categorical_df.columns][:5]
    else:
        target_numeric = numeric_df.columns[:8] 
        target_categorical = categorical_df.columns[:5]

    try:
        # 1. Correlation Heatmap
        if "heatmap" in plot_types and len(numeric_df.columns) > 1:
            # Only plot top 15 columns in heatmap if dataset is wide
            plot_corr_df = numeric_df[numeric_df.columns[:15]]
            plt.figure(figsize=(10, 8))
            corr = plot_corr_df.corr()
            sns.heatmap(corr, annot=True, cmap='coolwarm', fmt=".2f")
            plt.title("Correlation Matrix (Top Cols)")
            plt.tight_layout()
            
            buf = io.BytesIO()
            plt.savefig(buf, format='png')
            buf.seek(0)
            plt.close()
            
            artifacts.append({
                "type": "image",
                "filename": "correlation_heatmap.png",
                "content": buf.getvalue(),
                "description": "Correlation Heatmap of numeric columns"
            })

        # 2. Histograms (Distributions)
        if "histogram" in plot_types:
            for col in target_numeric:
                plt.figure(figsize=(8, 5))
                sns.histplot(df[col].dropna(), kde=True)
                plt.title(f"Distribution of {col}")
                plt.tight_layout()
                
                buf = io.BytesIO()
                plt.savefig(buf, format='png')
                buf.seek(0)
                plt.close()
                
                artifacts.append({
                    "type": "image",
                    "filename": f"dist_{col}.png",
                    "content": buf.getvalue(),
                    "description": f"Distribution plot for {col}"
                })

        # 3. Boxplots (Outliers)
        if "boxplot" in plot_types:
            for col in target_numeric:
                plt.figure(figsize=(8, 5))
                sns.boxplot(x=df[col].dropna())
                plt.title(f"Boxplot of {col}")
                plt.tight_layout()
                
                buf = io.BytesIO()
                plt.savefig(buf, format='png')
                buf.seek(0)
                plt.close()
                
                artifacts.append({
                    "type": "image",
                    "filename": f"boxplot_{col}.png",
                    "content": buf.getvalue(),
                    "description": f"Boxplot for {col}"
                })

        # 3.5 Pairplots (Pairwise scatter plots) - STRICT LIMITS
        if "pairplot" in plot_types and len(target_numeric) > 1:
            try:
                # Limit to 3 columns for pairplot as it is O(N^2) plots
                plot_cols = target_numeric[:3]
                plt.figure(figsize=(8, 8))
                g = sns.pairplot(df[plot_cols].dropna())
                
                buf = io.BytesIO()
                g.fig.savefig(buf, format='png', bbox_inches='tight')
                buf.seek(0)
                plt.close('all')
                
                artifacts.append({
                    "type": "image",
                    "filename": "pairplot_numeric.png",
                    "content": buf.getvalue(),
                    "description": "Pairwise scatter plots"
                })
            except Exception as pp_e:
                logger.warning(f"Pairplot generation failed: {pp_e}")

        # 4. Barplots (Categorical Counts)
        if "histogram" in plot_types or "barplot" in plot_types:
            for col in target_categorical:
                if df[col].nunique() > 15: continue # Skip high cardinality
                
                plt.figure(figsize=(10, 6))
                sns.countplot(data=df, x=col, order=df[col].value_counts().index[:10])
                plt.xticks(rotation=45)
                df[col].value_counts().head(20).plot(kind='bar')
                plt.title(f"Counts of {col}")
                plt.xticks(rotation=45)
                plt.tight_layout()
                
                buf = io.BytesIO()
                plt.savefig(buf, format='png')
                buf.seek(0)
                plt.close()
                
                artifacts.append({
                    "type": "image",
                    "filename": f"count_{col}.png",
                    "content": buf.getvalue(),
                    "description": f"Frequency count for {col}"
                })

    except Exception as e:
        logger.warning(f"Plot generation partial failure: {e}")
    
    return artifacts


def _generate_html_report(
    df: pd.DataFrame, 
    analyses: Dict[str, Any], 
    decision: Dict[str, Any],
    dataset_url: str
) -> str:
    """Generate a comprehensive professional HTML report using Tailwind CSS."""
    
    # 1. Metric Cards Prep
    metrics_cards = []
    
    # Shape
    metrics_cards.append({
        "label": "Dataset Shape",
        "value": f"{len(df)} x {len(df.columns)}",
        "desc": "Total rows and columns processed"
    })
    
    # Missingness
    if "missingness" in analyses:
        m = analyses["missingness"]
        total_missing = sum(m["missing_counts"].values())
        metrics_cards.append({
            "label": "Missing Values",
            "value": str(total_missing),
            "desc": f"{max(m['missing_percent'].values()):.1f}% max in single column"
        })
        
    # Correlations
    if "correlation" in analyses:
        c = analyses["correlation"]
        strong_count = len(c.get("strong_correlations", []))
        metrics_cards.append({
            "label": "Strong Correlations",
            "value": str(strong_count),
            "desc": "Pairs with |r| > 0.70"
        })

    # Outliers
    if "outliers" in analyses:
        o = analyses["outliers"].get("outliers", {})
        total_outliers = sum(d["count"] for d in o.values())
        metrics_cards.append({
            "label": "Detected Outliers",
            "value": str(total_outliers),
            "desc": "Identified via IQR (k=1.5)"
        })

    metrics_html = ""
    for card in metrics_cards:
        metrics_html += f"""
        <div class="bg-white p-5 rounded-xl border border-gray-100 shadow-sm transition-all hover:shadow-md">
            <p class="text-[10px] font-bold text-gray-400 uppercase tracking-widest mb-1">{card['label']}</p>
            <p class="text-2xl font-bold text-neutral-800">{card['value']}</p>
            <p class="text-[10px] text-gray-500 mt-1">{card['desc']}</p>
        </div>
        """

    # 2. Detailed Analyses Sections
    sections_html = ""
    
    # Summary Stats Table
    if "summary" in analyses:
        s = analyses["summary"]
        desc_df = pd.DataFrame(s["stats"]).T
        table_html = desc_df.to_html(classes="min-w-full divide-y divide-gray-200 text-xs overflow-auto block", border=0)
        # Post-process table for styling
        table_html = table_html.replace('class="dataframe', 'class="min-w-full divide-y divide-gray-200 border border-gray-100 rounded-lg overflow-hidden"')
        table_html = table_html.replace('<thead>', '<thead class="bg-gray-50 text-gray-500 font-bold uppercase tracking-wider">')
        table_html = table_html.replace('<th>', '<th class="px-3 py-2 text-left">')
        table_html = table_html.replace('<td>', '<td class="px-3 py-2 whitespace-nowrap text-gray-600 border-t border-gray-50">')

        sections_html += f"""
        <section class="mb-12">
            <h2 class="text-xl font-bold text-neutral-800 mb-4 flex items-center gap-2">
                <span class="w-1.5 h-6 bg-indigo-500 rounded-full"></span>
                Summary Statistics
            </h2>
            <div class="overflow-x-auto rounded-xl border border-gray-100 bg-white shadow-sm">
                {table_html}
            </div>
        </section>
        """

    # Insights List
    insights_html = ""
    if "narrative" in analyses:
        for insight in analyses["narrative"].get("insights", []):
            insights_html += f"""
            <li class="flex items-start gap-3 text-sm text-gray-600 leading-relaxed mb-3">
                <div class="h-1.5 w-1.5 rounded-full bg-indigo-400 mt-1.5 shrink-0"></div>
                {insight}
            </li>
            """
    
    # Missingness Table
    if "missingness" in analyses:
        m = analyses["missingness"]
        miss_df = pd.DataFrame({"Count": m["missing_counts"], "%": m["missing_percent"]})
        miss_df = miss_df[miss_df["Count"] > 0].sort_values("Count", ascending=False).head(10)
        
        if not miss_df.empty:
            m_table = miss_df.to_html(classes="min-w-full divide-y divide-gray-200 text-xs", border=0)
            m_table = m_table.replace('<td>', '<td class="px-3 py-2 text-gray-600 border-t border-gray-50">')
            sections_html += f"""
            <section class="mb-12">
                <h2 class="text-xl font-bold text-neutral-800 mb-4 flex items-center gap-2">
                    <span class="w-1.5 h-6 bg-amber-500 rounded-full"></span>
                    Data Integrity: Missing Values
                </h2>
                <div class="bg-white p-6 rounded-xl border border-gray-100 shadow-sm">
                    {m_table}
                </div>
            </section>
            """

    # Final HTML Construction
    html = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <script src="https://cdn.tailwindcss.com"></script>
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
            body {{ font-family: 'Inter', sans-serif; }}
        </style>
    </head>
    <body class="bg-slate-50 text-neutral-900 p-6 md:p-12">
        <header class="mb-12 border-b border-gray-200 pb-8">
            <div class="flex items-center justify-between mb-6">
                <div class="flex items-center gap-2">
                    <div class="w-8 h-8 bg-indigo-600 rounded flex items-center justify-center text-white font-bold tracking-tighter shadow-md">V</div>
                    <span class="text-xs font-bold text-gray-400 uppercase tracking-widest">Enterprise EDA Service</span>
                </div>
                <div class="bg-indigo-50 text-indigo-700 px-3 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider">
                    Analysis: {decision.get('focus_columns', ['Full Dataset'])[0] if decision.get('focus_columns') else 'General Overview'}
                </div>
            </div>
            <h1 class="text-4xl font-extrabold text-neutral-900 tracking-tight leading-none mb-4">
                Exploratory Data Analysis Report
            </h1>
            <p class="text-gray-500 text-sm font-medium">
                Statistical Fingerprint &bullet; Generated {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}
            </p>
        </header>

        <div class="grid grid-cols-1 md:grid-cols-4 gap-6 mb-16">
            {metrics_html}
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-12">
            <div class="lg:col-span-8">
                {sections_html}
            </div>
            
            <div class="lg:col-span-4">
                <div class="sticky top-8">
                    <div class="bg-white rounded-2xl border border-gray-100 p-6 shadow-sm mb-6">
                        <h3 class="text-xs font-bold text-gray-400 uppercase tracking-[0.2em] mb-6">Automated Insights</h3>
                        <ul class="space-y-1">
                            {insights_html or '<li class="text-gray-400 text-xs text-center py-4 italic">No specific anomalies detected</li>'}
                        </ul>
                    </div>
                    
                    <div class="bg-neutral-900 rounded-2xl p-6 text-white shadow-xl">
                        <h4 class="text-indigo-400 text-[10px] font-bold uppercase tracking-widest mb-2">Technical Summary</h4>
                        <p class="text-[11px] text-gray-400 leading-relaxed">
                            Full audit of distribution, correlation, and integrity metrics. 
                            Charts generated in secondary artifacts provide visual confirmation of these statistical observations.
                        </p>
                    </div>
                </div>
            </div>
        </div>
        
        <footer class="mt-20 pt-8 border-t border-gray-100 flex justify-between items-center text-[10px] font-bold text-gray-300 uppercase tracking-widest">
            <span>Vulpix L4 Analytics</span>
            <span>VXP-EDA-{pd.Timestamp.now().strftime('%Y%j%H%M')}</span>
        </footer>
    </body>
    </html>
    """
    return html


# =============================================================================
# UPLOAD UTILS
# =============================================================================

def _upload_artifact(user_id: str, content: bytes, filename: str, art_type: str = "file") -> Optional[str]:
    """Upload artifact to Data Service and return URL."""
    try:
        data = {
            'user_id': user_id,
            'artifact_type': art_type
        }
        files = {
            'file': (filename, content, 'application/octet-stream')
        }
        logger.info(f"Uploading artifact {filename} to {DATA_SERVICE_URL}")
        resp = _UPLOAD_SESSION.post(f"{DATA_SERVICE_URL}/upload-artifact", files=files, data=data, timeout=30)
        resp.raise_for_status()
        
        result = resp.json()
        return result.get("artifact_url")
    except Exception as e:
        logger.error(f"Failed to upload artifact {filename}: {e}")
        return None


# =============================================================================
# ANALYSES (Simplified for brevity, reusing previous logic)
# =============================================================================

def _perform_summary(df: pd.DataFrame) -> Dict[str, Any]:
    return {
        "stats": df.describe(include="all").fillna("").to_dict()
    }

def _perform_correlation(df: pd.DataFrame) -> Dict[str, Any]:
    numeric_df = df.select_dtypes(include=["number"])
    if len(numeric_df.columns) < 2: return {}
    
    # Calculate matrix ONCE
    corr_matrix_df = numeric_df.corr()
    corr_matrix = corr_matrix_df.to_dict()
    
    strong = []
    cols = numeric_df.columns
    for i, c1 in enumerate(cols):
        for c2 in cols[i + 1:]:
            val = corr_matrix_df.loc[c1, c2] # O(1) lookup
            if abs(val) > 0.7:
                strong.append({"col1": c1, "col2": c2, "correlation": round(float(val), 4)})
    return {"correlation_matrix": corr_matrix, "strong_correlations": strong}

def _perform_missingness(df: pd.DataFrame) -> Dict[str, Any]:
    counts = df.isnull().sum().to_dict()
    pcts = (df.isnull().mean() * 100).to_dict()
    high = [c for c, p in pcts.items() if p > 50]
    return {"missing_counts": counts, "missing_percent": pcts, "high_missing_columns": high}

def _perform_outliers(df: pd.DataFrame) -> Dict[str, Any]:
    outliers = {}
    for col in df.select_dtypes(include=["number"]).columns:
        Q1 = df[col].quantile(0.25)
        Q3 = df[col].quantile(0.75)
        IQR = Q3 - Q1
        lo, hi = Q1 - 1.5 * IQR, Q3 + 1.5 * IQR
        cnt = int(((df[col] < lo) | (df[col] > hi)).sum())
        outliers[col] = {
            "count": cnt,
            "percent": round(float(cnt / len(df) * 100), 2)
        }
    return {"outliers": outliers}

def _generate_narrative_text(df: pd.DataFrame, analyses: Dict[str, Any]) -> Dict[str, Any]:
    insights = []
    if "missingness" in analyses:
         high = analyses["missingness"].get("high_missing_columns", [])
         if high: insights.append(f"Data quality warning: High missingness in {', '.join(high)}.")
    
    if "correlation" in analyses:
        strong = analyses["correlation"].get("strong_correlations", [])
        if strong:
            top = strong[0]
            insights.append(f"Key relationship: {top['col1']} is strongly correlated with {top['col2']}.")

    return {"insights": insights}


ANALYSIS_DISPATCH = {
    "summary": _perform_summary,
    "correlation": _perform_correlation,
    "missingness": _perform_missingness,
    "outliers": _perform_outliers
}


# =============================================================================
# MAIN SERVICE CLASS
# =============================================================================

class EDAService:
    """EDA Service — Intelligent, Detailed, Visual."""

    def __init__(self):
        self.agent = EDAToolAgent()

    def analyze(self, dataset_url: str, user_specification: str, user_id: str) -> Dict[str, Any]:
        try:
            trace = []

            # 1. Download
            df = _download_dataset(dataset_url)
            trace.append(f"Downloaded dataset: {len(df)} rows × {len(df.columns)} cols")
            
            # 2. Agent Decision
            decision = self.agent.analyze_and_decide(dataset_url, user_specification, df.head(100))
            trace.append(f"Agent decision: {decision['analyses']} + {decision['plots']}")
            
            # 3. Execute Analyses
            results: Dict[str, Any] = {}
            for name in decision["analyses"]:
                if name in ANALYSIS_DISPATCH:
                    results[name] = ANALYSIS_DISPATCH[name](df)
                trace.append(f"Completed analysis: {name}")

            # Add narrative logic (depends on other results)
            if "narrative" in decision["analyses"] or "summary" in decision["analyses"]:
                results["narrative"] = _generate_narrative_text(df, results)

            # 4. Generate Artifacts (Report + Plots)
            artifacts_metadata: Dict[str, Any] = {}
            
            # A. HTML Report
            html_report = _generate_html_report(df, results, decision, dataset_url)
            html_url = _upload_artifact(user_id, html_report.encode('utf-8'), "eda_report.html", "report")
            if html_url:
                import uuid
                art_id = str(uuid.uuid4())
                artifacts_metadata["report"] = {
                    "id": art_id,
                    "name": "EDA Report",
                    "type": "html",
                    "filename": "eda_report.html",
                    "url": html_url,
                    "content": html_report 
                }
                trace.append("Generated and uploaded HTML Report")

            # B. Plots
            plots = _generate_plots(df, decision["plots"], decision["focus_columns"])
            for plot in plots:
                 plot_url = _upload_artifact(user_id, plot["content"], plot["filename"], "image")
                 if plot_url:
                     import uuid
                     art_id = str(uuid.uuid4())
                     safe_key = f"plot_{plot['filename'].replace('.', '_')}"
                     artifacts_metadata[safe_key] = {
                         "id": art_id,
                         "name": plot["description"] or plot["filename"],
                         "type": "image",
                         "filename": plot["filename"],
                         "url": plot_url,
                         "description": plot["description"]
                     }
            trace.append(f"Generated {len(plots)} plots")

            return {
                "summary": f"Performed detailed EDA: {', '.join(decision['analyses'])}. Generated {len(artifacts_metadata)} artifacts.",
                "analyses": results,
                "artifacts": artifacts_metadata,
                "dataset_url": dataset_url, # Pass back input
                "trace": trace,
            }
        except Exception as e:
            import traceback
            logger.error(f"Analysis failed: {e}")
            return {
                "error": str(e),
                "traceback": traceback.format_exc(),
                "summary": "Analysis failed due to internal error.",
                "analyses": {},
                "dataset_url": dataset_url
            }
