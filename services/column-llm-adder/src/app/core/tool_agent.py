import os
import sys
from pathlib import Path
from typing import Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.tool_agent import BaseToolAgent

class ColumnLLMToolAgent(BaseToolAgent):
    """Intelligent agent for Column LLM Adder Service"""
    
    def analyze_and_decide(self, dataset_id: str, new_column_name: str, user_specification: str) -> Dict[str, Any]:
        """Analyze dataset and decide column generation parameters using full dataset context"""
        
        prompt = f"""
Based on the dataset provided above, decide how to add a new column '{new_column_name}'.

User Request: {user_specification}

Available options:
1. column_type: "text" | "numeric" | "categorical"
   - "text": Free-form text (descriptions, summaries)
   - "numeric": Numbers (scores, calculations, derived metrics)
   - "categorical": One of a set of categories (labels, classifications)

2. generation_method: "llm" | "formula" | "mapping"
   - "llm": Use LLM for complex reasoning (e.g., sentiment, risk assessment)
   - "formula": Simple math/logic on existing columns (e.g., age * 2, concat names)
   - "mapping": Lookup/conditional mapping (e.g., if status='A' then 'Active')

Consider:
1. Look at existing columns to understand what data is available
2. Look at sample values to understand the data types
3. Determine if the new column needs complex reasoning (llm) or simple rules (formula/mapping)

Return JSON only:
{{
    "column_type": str,
    "generation_method": str
}}
"""
        
        try:
            return self.get_decision_with_data(dataset_id, prompt)
        except Exception:
            return {"column_type": "text", "generation_method": "llm"}


