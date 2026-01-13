import os
import sys
from pathlib import Path
from typing import Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.tool_agent import BaseToolAgent

class RowExtensionToolAgent(BaseToolAgent):
    """Intelligent agent for Row Extension Service"""
    
    def analyze_and_decide(self, dataset_id: str, user_specification: str) -> Dict[str, Any]:
        """Analyze dataset and decide extension parameters using full dataset context"""
        
        prompt = f"""
Based on the dataset provided above, decide how to extend/augment it with more rows.

User Request: {user_specification}

Available options:
1. target_size: integer (number of rows to ADD, extract from user request)
   - If user says "double", target_size = current row count
   - If user says "add 1000", target_size = 1000

2. method: "bootstrap" | "noise" | "hybrid" | "generator"
   - "bootstrap": Simple random sampling with replacement (fastest)
   - "noise": Add Gaussian noise to numeric columns (good for numeric data)
   - "hybrid": Mix of bootstrap + noise
   - "generator": Use generative model (highest quality, slowest)

3. noise_level: float (0.01 to 0.5, only for "noise" or "hybrid")
   - 0.05-0.1: Subtle variations
   - 0.1-0.2: Moderate augmentation
   - 0.2-0.5: Heavy augmentation

Consider:
1. Look at the data types (mostly numeric → consider "noise")
2. Look at dataset size
3. Consider what quality level the user needs

Return JSON only:
{{
    "target_size": int,
    "method": str,
    "noise_level": float
}}
"""
        
        try:
            decision = self.get_decision_with_data(dataset_id, prompt)
            decision.setdefault("noise_level", 0.1)
            return decision
        except Exception:
            return {"target_size": 2000, "method": "bootstrap", "noise_level": 0.1}

