import os
import sys
from pathlib import Path
from typing import Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.tool_agent import BaseToolAgent

class ModelingToolAgent(BaseToolAgent):
    """Intelligent agent for Modeling Service"""
    
    def analyze_and_decide(self, dataset_id: str, target_column: str, user_specification: str) -> Dict[str, Any]:
        """Analyze dataset and decide modeling parameters using full dataset context"""
        
        prompt = f"""
Based on the dataset provided above, decide the best ML modeling configuration for target column '{target_column}'.

User Request: {user_specification}

Available options:
1. task_type: "classification" | "regression"
   - "classification": Target is categorical (classes, labels)
   - "regression": Target is continuous numeric (prices, scores)

2. model_type: "xgboost" | "random_forest" | "lightgbm"
   - "xgboost": Best for most tabular data, great accuracy
   - "random_forest": Good interpretability, handles missing values
   - "lightgbm": Fastest, good for large datasets

Consider:
1. Look at the target column values - are they discrete classes or continuous numbers?
2. Look at the dataset size to pick appropriate model
3. Consider what the user requested (speed vs accuracy)

Return JSON only:
{{
    "task_type": str,
    "model_type": str
}}
"""
        
        try:
            return self.get_decision_with_data(dataset_id, prompt)
        except Exception:
            return {"task_type": "classification", "model_type": "xgboost"}

