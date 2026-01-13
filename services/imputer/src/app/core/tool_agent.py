import os
import sys
from pathlib import Path
from typing import Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.tool_agent import BaseToolAgent

class ImputerToolAgent(BaseToolAgent):
    """Intelligent agent for Imputer Service"""
    
    def analyze_and_decide(self, dataset_id: str, user_specification: str) -> Dict[str, Any]:
        """Analyze dataset and decide imputation strategy using full dataset context"""
        
        prompt = f"""
Based on the dataset provided above, decide the best imputation strategy for missing values.

User Request: {user_specification}

Available strategies:
- "mean": Replace missing numeric values with column mean. Fast, simple.
- "median": Replace missing numeric values with column median. Better for skewed distributions.
- "mode": Replace missing values with most frequent value. Best for categorical data.
- "ml": Use machine learning (iterative imputation) for complex dependencies. Higher quality, slower.
- "auto": Let the system decide per-column based on data type.

Consider:
1. Look at which columns have missing values
2. Look at the data types (numeric vs categorical)
3. Look at the missing percentage
4. If user wants "best" or "accurate", use "ml"
5. If data is categorical-heavy, "mode" might be appropriate

Return JSON only:
{{
    "strategy": str
}}
"""
        
        try:
            return self.get_decision_with_data(dataset_id, prompt)
        except Exception:
            return {"strategy": "auto"}

