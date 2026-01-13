import os
import sys
from pathlib import Path
from typing import Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.tool_agent import BaseToolAgent

class BalancingToolAgent(BaseToolAgent):
    """Intelligent agent for Balancing Service"""
    
    def analyze_and_decide(self, dataset_id: str, target_column: str, user_specification: str) -> Dict[str, Any]:
        """Analyze dataset and decide balancing strategy using full dataset context"""
        
        prompt = f"""
Based on the dataset provided above, decide the best class balancing strategy for target column '{target_column}'.

User Request: {user_specification}

Available strategies:
- "smote": Best for numeric-heavy data. Creates synthetic samples by interpolating between existing minority class samples.
- "ctgan": Best for complex categorical data or when high fidelity is needed. Uses deep learning to generate realistic synthetic samples.
- "simple_oversample": Best for small datasets. Random duplication of minority class samples.
- "simple_undersample": Best when dataset is very large and majority class is redundant. Randomly removes majority class samples.
- "hybrid": Combination of oversampling and undersampling.

Consider:
1. Look at the class distribution in the data
2. Look at column types (numeric vs categorical)
3. Look at dataset size
4. Consider what the user specifically requested

Return JSON only:
{{
    "strategy": str
}}
"""
        
        try:
            return self.get_decision_with_data(dataset_id, prompt)
        except Exception:
            return {"strategy": "simple_oversample"}

