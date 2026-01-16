import os
import sys
from pathlib import Path
from typing import Dict, Any

# Add libs/common/src to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.tool_agent import BaseToolAgent

class GeneratorToolAgent(BaseToolAgent):
    """Intelligent agent for Generator Service"""
    
    def analyze_and_decide(self, dataset_id: str, user_specification: str) -> Dict[str, Any]:
        """Analyze dataset and decide training hyperparameters using full dataset context"""
        
        # Read technical documentation for context
        try:
            doc_path = Path(r"d:\vulpix\TECHNICAL_DOCUMENTATION.md")
            tech_doc = doc_path.read_text(encoding='utf-8')
        except Exception:
            tech_doc = "No technical documentation available."

        prompt = f"""
Context:
{tech_doc}

Based on the dataset provided above, decide optimal synthetic data generation parameters.

User Request: {user_specification}

Available model types:
- "ctgan": Best for general tabular data with mixed types. Good balance of quality and speed.
- "tvae": Best for high dimensional data or when speed is needed. Variational autoencoder based.
- "copula": Best for simple, mostly numeric data. Statistical approach, very fast.
- "tabudiff": Best for complex distributions. Diffusion model based, highest quality but slower.
- "masked_predictor": Best for data with strong feature dependencies.

Hyperparameter guidelines:
1. epochs: Based on dataset size:
   - <500 rows → 200-300 epochs
   - 500-2000 rows → 100-200 epochs
   - 2000-10000 rows → 50-100 epochs
   - >10000 rows → 10-50 epochs
2. batch_size: Based on row count and columns:
   - Generally 100-500
   - Smaller datasets → smaller batch (100-200)
   - Larger datasets → larger batch (300-500)
3. num_rows: Extract from user request, default to dataset size or 1000

Consider:
1. Look at the mix of numeric vs categorical columns
2. Look at the data complexity from the sample
3. Look at what the user specifically requested (fast, quality, specific model)

Return JSON only:
{{
    "model_type": str,
    "epochs": int,
    "batch_size": int,
    "num_rows": int
}}
"""
        
        try:
            decision = self.get_decision_with_data(dataset_id, prompt)
            # Ensure defaults if LLM misses something
            decision.setdefault("model_type", "ctgan")
            decision.setdefault("epochs", 50)
            decision.setdefault("batch_size", 500)
            decision.setdefault("num_rows", 1000)
            return decision
        except Exception:
            return {
                "model_type": "ctgan",
                "epochs": 50,
                "batch_size": 500,
                "num_rows": 1000
            }

