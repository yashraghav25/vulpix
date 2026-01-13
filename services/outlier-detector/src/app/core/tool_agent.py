import os
import sys
from pathlib import Path
from typing import Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.tool_agent import BaseToolAgent

class OutlierDetectorToolAgent(BaseToolAgent):
    """Intelligent agent for Outlier Detector Service"""
    
    def analyze_and_decide(self, dataset_id: str, user_specification: str) -> Dict[str, Any]:
        """Analyze dataset and decide outlier detection method using full dataset context"""
        
        prompt = f"""
Based on the dataset provided above, decide the best outlier detection method and threshold.

User Request: {user_specification}

Available methods:
1. "iqr" (Interquartile Range): Best for non-normal distributions or small datasets.
2. "zscore": Best for normal (Gaussian) distributions.
3. "isolation_forest": Best for large, high-dimensional datasets.

Threshold guidelines:
- For "iqr": 1.5 (standard) to 3.0 (lenient). Lower = stricter.
- For "zscore": 2.0 (strict) to 3.0 (standard). Lower = stricter.
- For "isolation_forest": 0.05-0.15 (contamination fraction).

Consider:
1. Look at the numeric column distributions (min, max, mean)
2. Look at the sample data for obvious outliers
3. If user says "strict", use lower thresholds

Return JSON only:
{{
    "method": str,
    "threshold": float
}}
"""
        
        try:
            decision = self.get_decision_with_data(dataset_id, prompt)
            decision.setdefault("threshold", 1.5)
            return decision
        except Exception:
            return {"method": "zscore", "threshold": 3.0}

