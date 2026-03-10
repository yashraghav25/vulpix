"""Core Insights Service Logic — migrated from VulChat modules/insights/logic.py"""
import os
import io
import logging
import requests
import pandas as pd
from typing import Dict, Any
from common.data_utils import load_dataframe_from_content

logger = logging.getLogger(__name__)


# =============================================================================
# LLM HELPER — Vulpix pattern (Gemini first, OpenAI fallback)
# =============================================================================

def get_llm():
    """Get LLM for narrative generation."""
    # Enforce OpenAI usage as per user request to mitigate routing/generation errors
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        try:
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(model="gpt-4o-mini", openai_api_key=openai_key, temperature=0.2)
        except ImportError:
            pass
            
    return None


# =============================================================================
# DATASET DOWNLOAD
# =============================================================================

def _download_dataset(dataset_url: str) -> pd.DataFrame:
    """Download dataset from GCS signed URL."""
    try:
        logger.info("Downloading dataset from GCS URL")
        resp = requests.get(dataset_url, timeout=120)
        resp.raise_for_status()
        return load_dataframe_from_content(resp.content, dataset_url)
    except Exception as e:
        raise ValueError(f"Failed to download dataset: {e}")


# =============================================================================
# MAIN SERVICE CLASS
# =============================================================================

class InsightsService:
    """Insights Service — generates business narrative from dataset using LLM."""

    def generate(self, dataset_url: str, user_specification: str) -> Dict[str, Any]:
        trace = []

        # 1. Download
        df = _download_dataset(dataset_url)
        trace.append(f"Downloaded: {len(df)} rows × {len(df.columns)} cols")

        # 2. Prepare context for LLM
        sample = df.head(20).to_markdown(index=False)
        stats_md = df.describe(include="all").fillna("").to_markdown()
        columns = ", ".join(df.columns)

        prompt = f"""Analyze the following dataset and provide clear, business-relevant insights.

Focus: {user_specification}

Columns: {columns}

Sample Data (first 20 rows):
{sample}

Statistics:
{stats_md}

Provide a detailed narrative highlighting trends, anomalies, key findings, and actionable recommendations.
Be specific — mention actual column names and values.

IMPORTANT FORMATTING RULES:
1. Output MUST be formatted in highly polished, professional Markdown suitable for a modern UI.
2. Start the report with an H1 header containing an appropriate emoji (e.g. `# 📊 Business Insights Report`).
3. Use a markdown blockquote for an executive summary at the very beginning.
4. Structure the report with clear H3 headings with emojis (e.g. `### 📈 Key Trends`, `### ⚠️ Anomalies Detect`, `### 💡 Recommendations`).
5. Use markdown tables if you are comparing more than 2 numbers or categories.
6. Use GitHub-style alerts for critical warnings or success notes (e.g., `> [!NOTE]`, `> [!WARNING]`, `> [!TIP]`).
7. Bold important metrics and column names (e.g., "**Revenue** increased by **15%**").
8. Ensure there is liberal spacing (`\n\n`) between sections and lists.
"""

        # 3. Generate
        llm = get_llm()
        if llm:
            try:
                response = llm.invoke(prompt)
                text = response.content.strip()
                trace.append("Generated LLM narrative")
            except Exception as e:
                logger.warning(f"LLM generation failed: {e}")
                text = self._fallback_insights(df)
                trace.append("Generated fallback narrative")
        else:
            text = self._fallback_insights(df)
            trace.append("Generated fallback narrative (no LLM available)")

        return {
            "insights": text,
            "focus": user_specification,
            "summary": f"Generated insights for {len(df)} rows, focus: {user_specification}",
            "trace": trace,
        }

    def _fallback_insights(self, df: pd.DataFrame) -> str:
        """Rule-based insights when LLM is unavailable."""
        parts = [f"Dataset contains {len(df)} rows and {len(df.columns)} columns."]

        numeric = df.select_dtypes(include=["number"])
        if len(numeric.columns) > 0:
            for col in numeric.columns[:5]:
                parts.append(
                    f"- {col}: mean={df[col].mean():.2f}, std={df[col].std():.2f}, "
                    f"min={df[col].min():.2f}, max={df[col].max():.2f}"
                )

        missing = df.isnull().sum()
        high_missing = missing[missing > 0]
        if len(high_missing) > 0:
            parts.append(f"Missing data found in {len(high_missing)} columns.")

        return "\n".join(parts)
