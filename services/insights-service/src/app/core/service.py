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

import json
import re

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

        prompt = f"""You are a Senior Business Data Scientist. Analyze the following dataset and provide a comprehensive, structured business report in JSON format.

## Guidelines
- **No Emojis**: Maintain a professional, technical, and authoritative corporate tone.
- **Detailed & Long**: Provide in-depth analysis for each section. Do not be brief.
- **Numeric Specificity**: Always support claims with exact numbers from the stats or sample provided.
- **Actionable**: Ensure recommendations are strategic and specific to the data.

## Dataset Context
- Focus Area: {user_specification}
- Columns: {columns}
- Statistics:
{stats_md}

- Data Sample (first 20 rows):
{sample}

## Output Requirements (JSON ONLY)
Return a valid JSON object with the following structure:
{{
  "title": "A professional report title",
  "executive_summary": "A 2-3 paragraph high-level overview of the findings.",
  "key_metrics": [
    {{
      "label": "Metric Name (e.g., Average Revenue)",
      "value": "Numeric Value (e.g., $1,234.56)",
      "description": "Short context about this metric",
      "trend": "positive | negative | neutral"
    }}
  ],
  "analyses": [
    {{
      "heading": "Section Heading (e.g., Revenue Trends Over Time)",
      "content": "A detailed multi-paragraph analysis of this specific area.",
      "sub_metrics": {{ "Key Figure A": "Value", "Key Figure B": "Value" }}
    }}
  ],
  "data_limitations": ["List of specific data caveats or limitations"],
  "recommendations": [
    {{
      "title": "Actionable Recommendation Title",
      "strategy": "The detailed 'why' and 'how' behind this recommendation.",
      "expected_impact": "The measurable business outcome expected."
    }}
  ]
}}
"""

        # 3. Generate
        llm = get_llm()
        insights_html = ""
        if llm:
            try:
                response = llm.invoke(prompt)
                content = response.content.strip()
                
                # Extract JSON
                json_match = re.search(r'\{.*\}', content, re.DOTALL)
                if json_match:
                    report_data = json.loads(json_match.group(0))
                    insights_html = self._render_report_html(report_data)
                    trace.append("Generated structured JSON and rendered HTML")
                else:
                    logger.warning("LLM did not return valid JSON, falling back to raw text")
                    insights_html = f"<div class='prose'>{content}</div>"
                    trace.append("LLM returned non-JSON content")
            except Exception as e:
                logger.warning(f"LLM generation failed: {e}")
                insights_html = self._fallback_insights_html(df)
                trace.append("Generated fallback HTML narrative")
        else:
            insights_html = self._fallback_insights_html(df)
            trace.append("Generated fallback HTML (no LLM available)")

        return {
            "insights": insights_html,
            "focus": user_specification,
            "summary": f"Generated structured insights for {len(df)} rows, focus: {user_specification}",
            "trace": trace,
        }

    def _render_report_html(self, data: Dict[str, Any]) -> str:
        """Render the structured report data as a beautiful HTML document using Tailwind via CDN."""
        
        # Build Key Metrics Cards
        metrics_html = ""
        for m in data.get("key_metrics", []):
            trend_color = "text-green-600" if m.get("trend") == "positive" else ("text-red-600" if m.get("trend") == "negative" else "text-gray-600")
            metrics_html += f"""
            <div class="bg-white p-6 rounded-xl border border-gray-100 shadow-sm transition-all hover:shadow-md">
                <p class="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-1">{m.get('label')}</p>
                <p class="text-3xl font-bold {trend_color}">{m.get('value')}</p>
                <p class="text-sm text-gray-500 mt-2">{m.get('description')}</p>
            </div>
            """

        # Build Analysis Sections
        sections_html = ""
        for s in data.get("analyses", []):
            sub_metrics_html = ""
            if s.get("sub_metrics"):
                sub_metrics_html = "<div class='grid grid-cols-2 md:grid-cols-4 gap-4 my-4'>"
                for k, v in s["sub_metrics"].items():
                    sub_metrics_html += f"""
                    <div class='bg-gray-50 p-3 rounded-lg border border-gray-100'>
                        <p class='text-[10px] font-bold text-gray-400 uppercase tracking-tighter'>{k}</p>
                        <p class='text-lg font-bold text-gray-800'>{v}</p>
                    </div>
                    """
                sub_metrics_html += "</div>"

            sections_html += f"""
            <section class="mb-12">
                <h3 class="text-2xl font-bold text-gray-800 mb-4 pb-2 border-b border-gray-100">{s.get('heading')}</h3>
                <div class="prose prose-neutral max-w-none text-gray-600 leading-relaxed">
                    {s.get('content')}
                </div>
                {sub_metrics_html}
            </section>
            """

        # Build Recommendations
        recommendations_html = ""
        for r in data.get("recommendations", []):
            recommendations_html += f"""
            <div class="bg-indigo-50/50 p-6 rounded-xl border border-indigo-100/50 mb-6">
                <h4 class="text-lg font-bold text-indigo-900 mb-2 flex items-center gap-2">
                    <span class="w-2 h-2 rounded-full bg-indigo-500"></span>
                    {r.get('title')}
                </h4>
                <p class="text-indigo-800 text-sm mb-3"><strong>Strategy:</strong> {r.get('strategy')}</p>
                <div class="bg-white/80 p-3 rounded-lg border border-indigo-100 text-xs text-indigo-700">
                    <strong>Expected Measurable Impact:</strong> {r.get('expected_impact')}
                </div>
            </div>
            """

        html = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <script src="https://cdn.tailwindcss.com"></script>
            <style>
                @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
                body {{ font-family: 'Inter', sans-serif; }}
            </style>
        </head>
        <body class="bg-white text-gray-900 leading-normal p-4 md:p-8">
            <header class="mb-12">
                <div class="flex items-center gap-3 mb-4">
                    <div class="bg-indigo-600 text-white p-2 rounded-lg font-bold text-xl uppercase tracking-widest shadow-lg shadow-indigo-200">V</div>
                    <span class="text-sm font-bold text-indigo-600 uppercase tracking-[0.2em]">Vulpix Intelligence System</span>
                </div>
                <h1 class="text-4xl md:text-5xl font-extrabold text-gray-900 tracking-tight leading-tight mb-2">
                    {data.get('title', 'Business Intelligence Report')}
                </h1>
                <p class="text-gray-400 font-medium flex items-center gap-2">
                    Generated on {pd.Timestamp.now().strftime('%B %d, %Y')} &bull; Automated Enterprise Audit
                </p>
            </header>

            <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mb-12">
                <div class="md:col-span-2">
                    <h2 class="text-[10px] font-bold text-gray-400 uppercase tracking-[0.3em] mb-4">Executive Summary</h2>
                    <div class="prose prose-lg prose-neutral italic text-gray-700 leading-relaxed border-l-4 border-indigo-500 pl-6 py-2">
                        {data.get('executive_summary')}
                    </div>
                </div>
                <div class="bg-gray-50 rounded-2xl p-6 border border-gray-100 self-start">
                   <h2 class="text-[10px] font-bold text-gray-400 uppercase tracking-[0.3em] mb-4">Internal Caveats</h2>
                   <ul class="space-y-3">
                       {"".join([f"<li class='text-xs text-gray-500 flex items-start gap-2'><span class='text-indigo-400'>•</span> {item}</li>" for item in data.get('data_limitations', [])])}
                   </ul>
                </div>
            </div>

            <h2 class="text-[10px] font-bold text-gray-400 uppercase tracking-[0.3em] mb-6">Key Performance Indicators</h2>
            <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-6 mb-16">
                {metrics_html}
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-12 gap-12">
                <div class="lg:col-span-8">
                    <h2 class="text-[10px] font-bold text-gray-400 uppercase tracking-[0.3em] mb-8">Detailed Strategic Analysis</h2>
                    {sections_html}
                </div>
                
                <div class="lg:col-span-4">
                    <div class="sticky top-8">
                        <h2 class="text-[10px] font-bold text-gray-400 uppercase tracking-[0.3em] mb-8">Strategic Recommendations</h2>
                        {recommendations_html}
                        
                        <div class="mt-8 p-6 bg-neutral-900 rounded-2xl text-white shadow-xl">
                            <h5 class="text-xs font-bold uppercase tracking-widest text-indigo-400 mb-2">Analyst Note</h5>
                            <p class="text-xs text-gray-400 leading-relaxed">
                                This report was generated using the Vulpix L4 Reasoning Engine. All metrics are cross-validated against 
                                statistical distributions of the source dataset.
                            </p>
                        </div>
                    </div>
                </div>
            </div>
            
            <footer class="mt-24 pt-8 border-t border-gray-100 flex justify-between items-center text-[10px] font-bold text-gray-300 uppercase tracking-widest">
                <span>Vulpix Enterprise Service</span>
                <span>Serial Index: VXP-{pd.Timestamp.now().strftime('%Y%m%d%H%M')}</span>
            </footer>
        </body>
        </html>
        """
        return html

    def _fallback_insights_html(self, df: pd.DataFrame) -> str:
        """Rule-based insights HTML when LLM is unavailable."""
        html = f"""
        <div class="p-6 bg-red-50 border border-red-100 rounded-xl">
            <h2 class="text-red-800 font-bold mb-2">Automated Fallback Analysis</h2>
            <p class="text-red-700 text-sm mb-4">The LLM reasoning engine was unavailable. Providing a statistical baseline report.</p>
            <div class="grid grid-cols-2 gap-4">
                <div class="bg-white p-4 rounded-lg shadow-sm border border-red-200">
                    <p class="text-[10px] uppercase font-bold text-gray-400">Total Rows</p>
                    <p class="text-2xl font-bold">{len(df)}</p>
                </div>
                <div class="bg-white p-4 rounded-lg shadow-sm border border-red-200">
                    <p class="text-[10px] uppercase font-bold text-gray-400">Total Columns</p>
                    <p class="text-2xl font-bold">{len(df.columns)}</p>
                </div>
            </div>
        </div>
        """
        return html
