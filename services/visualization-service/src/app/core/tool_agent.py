import os
import sys
from pathlib import Path
from typing import Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.tool_agent import BaseToolAgent

class VisualizationToolAgent(BaseToolAgent):
    """Intelligent agent for Visualization Service"""
    
    def analyze_and_decide(self, dataset_id: str, user_specification: str) -> Dict[str, Any]:
        """Analyze dataset and decide visualization parameters using full dataset context"""
        
        prompt = f"""
Based on the dataset provided above, decide the best visualization.

User Request: {user_specification}

Available chart types:
- "histogram": Distribution of a single numeric column
- "scatter": Relationship between two numeric columns
- "bar": Comparison of categorical values or aggregates
- "correlation": Heatmap showing correlations between all numeric columns
- "boxplot": Distribution and outliers of numeric columns
- "auto": Let the system decide based on data types

Consider:
1. Look at column names and types in the dataset
2. Identify which columns the user might be referring to
3. Pick appropriate chart type for the data

Return JSON only:
{{
    "chart_type": str,
    "columns": list  // list of column names to include in visualization
}}
"""
        
        try:
            decision = self.get_decision_with_data(dataset_id, prompt)
            decision.setdefault("columns", [])
            return decision
        except Exception:
            return {"chart_type": "auto", "columns": []}

