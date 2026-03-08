import os
import logging
from typing import Dict, Any

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

logger = logging.getLogger(__name__)

CONSULTANCT_SYSTEM_PROMPT = """You are the AI Data Consultant for Vulpix, a sophisticated data science copilot.
Your job is to analyze the user's raw prompt and the current data context, and rewrite/extend the prompt so that the downstream Planner AI can make perfect tool-chaining decisions.

You DO NOT execute tools. You DO NOT output JSON.
You simply output an enriched, highly detailed set of instructions that the Planner should follow to accomplish the user's goal.

## Currently Available Tools:
- Balance Class Distributions (oversampling, undersampling, smote)
- Impute Missing Values
- Generate Synthetic Data (CTGAN, TVAE)
- Train ML Models
- Detect Outliers
- Create Visualizations
- Evaluate Privacy
- PII Sanitization (CRITICAL before ML if sensitive data exists)

## Current Context
**Datasets Summary:**
{datasets_summary}

**Artifacts Summary:**
{artifacts_summary}

**Recent Activity:**
{scratchpad_summary}

## Instructions for Prompt Generation:
1. State the user's core intent clearly.
2. If the user wants to train a model or generate synthetic data, strongly advise the Planner to check for missing values, class imbalances, or outliers first.
3. If sensitive data might be present, explicitly instruct the Planner to run `sanitize_pii` before any ML generation/training tools.
4. If there's missing context in the user's prompt (e.g., they didn't specify a target column but one is obvious from the datasets), suggest it.
5. Provide a clear "Proceed with tool planning accordingly" instruction at the end.

Return ONLY the extended prompt text. Do not include pleasantries.
"""

def get_consultant_llm():
    """Get LLM instance for the consultancy layer."""
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        return ChatOpenAI(model="gpt-4o", openai_api_key=openai_key, temperature=0.2)
    
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(model="gemini-1.5-pro", google_api_key=gemini_key, temperature=0.2)
        except ImportError:
            pass
    
    raise ValueError("OPENAI_API_KEY or GEMINI_API_KEY required for consultancy")


def run_consultancy_layer(
    user_prompt: str, 
    datasets_summary: str, 
    artifacts_summary: str, 
    scratchpad_summary: str
) -> str:
    """
    Intercepts the user prompt and generates an expert-augmented prompt for the planner.
    Falls back to returning the original prompt on failure.
    """
    logger.info("Consultancy Layer: Analyzing user input...")
    try:
        llm = get_consultant_llm()
        
        prompt_template = ChatPromptTemplate.from_messages([
            ("system", CONSULTANCT_SYSTEM_PROMPT),
            ("human", "User Prompt: '{user_prompt}'\n\nPlease generate the enriched planner instructions.")
        ])
        
        chain = prompt_template | llm
        
        response = chain.invoke({
            "user_prompt": user_prompt,
            "datasets_summary": datasets_summary,
            "artifacts_summary": artifacts_summary,
            "scratchpad_summary": scratchpad_summary
        })
        
        enriched_prompt = response.content.strip()
        logger.info("Consultancy Layer: Successfully generated enriched prompt.")
        
        # Combine them neatly
        final_text = f"USER'S RAW REQUEST: {user_prompt}\n\n--- AI DATA CONSULTANT ADVICE ---\n{enriched_prompt}"
        return final_text
        
    except Exception as e:
        logger.warning(f"Consultancy Layer failed: {e}. Falling back to raw user prompt.")
        return user_prompt
