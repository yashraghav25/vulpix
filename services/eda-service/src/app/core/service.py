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
    
    # Apply focus columns if specified
    if focus_cols:
        target_numeric = [c for c in focus_cols if c in numeric_df.columns]
        target_categorical = [c for c in focus_cols if c in categorical_df.columns]
    else:
        target_numeric = numeric_df.columns[:5] # Limit default to 5
        target_categorical = categorical_df.columns[:5]

    try:
        # 1. Correlation Heatmap
        if "heatmap" in plot_types and len(numeric_df.columns) > 1:
            plt.figure(figsize=(10, 8))
            corr = numeric_df.corr()
            sns.heatmap(corr, annot=True, cmap='coolwarm', fmt=".2f")
            plt.title("Correlation Matrix")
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

        # 3.5 Pairplots (Pairwise scatter plots)
        if "pairplot" in plot_types and len(target_numeric) > 1:
            try:
                # Limit to first 5 numeric columns to prevent explosion
                plot_cols = target_numeric[:5]
                plt.figure(figsize=(10, 10))
                g = sns.pairplot(df[plot_cols].dropna())
                g.fig.suptitle("Pairwise Relationships", y=1.02)
                
                buf = io.BytesIO()
                g.fig.savefig(buf, format='png', bbox_inches='tight')
                buf.seek(0)
                plt.close('all')
                
                artifacts.append({
                    "type": "image",
                    "filename": "pairplot_numeric.png",
                    "content": buf.getvalue(),
                    "description": "Pairwise scatter plots for key numeric columns"
                })
            except Exception as pp_e:
                logger.warning(f"Pairplot generation failed: {pp_e}")

        # 4. Barplots (Categorical Counts)
        # Often implicit in "distribution" for categorical data
        if "histogram" in plot_types or "barplot" in plot_types:
            for col in target_categorical:
                if df[col].nunique() > 20: continue # Skip high cardinality
                
                plt.figure(figsize=(10, 6))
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


def _generate_markdown_report(
    df: pd.DataFrame, 
    analyses: Dict[str, Any], 
    decision: Dict[str, Any],
    dataset_url: str
) -> str:
    """Generate a comprehensive Markdown report."""
    
    report = []
    report.append(f"# 📊 Exploratory Data Analysis Report\n")
    
    focus_str = ', '.join(decision.get('focus_columns', [])) or 'General Overview'
    
    # Overview blockquote
    report.append(f"> **Dataset Overview**")
    report.append(f"> - 📏 **Shape:** `{len(df)}` rows × `{len(df.columns)}` columns")
    report.append(f"> - 🎯 **Focus:** `{focus_str}`")
    report.append(f"> - 🕒 **Generated:** `{pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}`\n")

    # 1. Summary Stats
    if "summary" in analyses:
        s = analyses["summary"]
        report.append("### 📈 1. Summary Statistics")
        desc = pd.DataFrame(s["stats"]).T
        report.append(desc.to_markdown(tablefmt="github", floatfmt=".2f"))
        report.append("\n---\n")

    # 2. Missingness
    if "missingness" in analyses:
        m = analyses["missingness"]
        report.append("### ❓ 2. Missing Values")
        high = m.get("high_missing_columns", [])
        if high:
            report.append(f"> [!WARNING]\n> **High missingness detected in:** `{', '.join(high)}`\n")
        
        miss_df = pd.DataFrame({
            "Missing Count": m["missing_counts"],
            "Percentage (%)": m["missing_percent"]
        })
        miss_df = miss_df[miss_df["Missing Count"] > 0]
        if not miss_df.empty:
            report.append(miss_df.to_markdown(tablefmt="github", floatfmt=".2f"))
        else:
            report.append("✅ *No missing values found in the dataset.*")
        report.append("\n---\n")

    # 3. Correlation
    if "correlation" in analyses:
        c = analyses["correlation"]
        report.append("### 🔗 3. Correlation Analysis")
        strong = c.get("strong_correlations", [])
        if strong:
            report.append("**Strong Correlations (|r| > 0.7):**\n")
            for item in strong:
                report.append(f"- `{item['col1']}` ↔️ `{item['col2']}` : **{item['correlation']}**")
        else:
            report.append("ℹ️ *No strong correlations found.*")
        report.append("\n---\n")
        
    # 4. Outliers
    if "outliers" in analyses:
        o = analyses["outliers"].get("outliers", {})
        report.append("### ⚠️ 4. Outlier Detection (IQR Method)")
        outlier_list = []
        for col, data in o.items():
            if data["count"] > 0:
                outlier_list.append(f"- **{col}**: `{data['count']}` outliers (*{data['percent']}%*)")
        
        if outlier_list:
            report.append("\n".join(outlier_list))
        else:
            report.append("✅ *No significant outliers detected.*")
        report.append("\n---\n")

    # 5. Narrative / Insights
    if "narrative" in analyses:
        n = analyses["narrative"]
        report.append("### 💡 5. Automated Insights")
        for insight in n.get("insights", []):
            report.append(f"- {insight}")
    
    return "\n".join(report)


# =============================================================================
# UPLOAD UTILS
# =============================================================================

def _upload_artifact(user_id: str, content: bytes, filename: str, art_type: str = "file") -> Optional[str]:
    """Upload artifact to Data Service and return URL."""
    try:
        files = {
            'file': (filename, content, 'application/octet-stream')
        }
        data = {
            'user_id': user_id,
            'artifact_type': art_type
        }
        
        logger.info(f"Uploading artifact {filename} to {DATA_SERVICE_URL}")
        resp = requests.post(f"{DATA_SERVICE_URL}/upload-artifact", files=files, data=data, timeout=60)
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
    corr_matrix = numeric_df.corr().to_dict()
    strong = []
    for i, c1 in enumerate(numeric_df.columns):
        for c2 in numeric_df.columns[i + 1:]:
            val = numeric_df[[c1, c2]].corr().iloc[0, 1]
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
    "outliers": _perform_outliers,
    "narrative": _generate_narrative_text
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
            
            # A. Markdown Report
            md_report = _generate_markdown_report(df, results, decision, dataset_url)
            md_url = _upload_artifact(user_id, md_report.encode('utf-8'), "eda_report.md", "report")
            if md_url:
                import uuid
                art_id = str(uuid.uuid4())
                artifacts_metadata["report"] = {
                    "id": art_id,
                    "name": "EDA Report",
                    "type": "markdown",
                    "filename": "eda_report.md",
                    "url": md_url,
                    "content": md_report 
                }
                trace.append("Generated and uploaded Markdown Report")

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
