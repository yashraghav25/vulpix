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
        

        # Read Technical Documentation for context
        try:
             doc_path = Path(__file__).parent.parent.parent.parent.parent.parent / 'DOCUMENTATION.md'
             tech_doc = doc_path.read_text(encoding='utf-8')
        except Exception:
             tech_doc = "Documentation not available."

        prompt = f"""
Based on the dataset provided above and the Genuity v1.0.0 documentation, decide the best class balancing strategy for target column '{target_column}'.

User Request: {user_specification}

Available strategies:
- "smote": Best for numeric-heavy data with moderate imbalance. Uses SMOTE (Synthetic Minority Over-sampling Technique) with Genuity preprocessing to interpolate between minority class samples. Handles mixed data types well due to automatic one-hot encoding.
- "tabudiff": Best for complex datasets requiring high fidelity. Uses Genuity TabuDiff (diffusion models) to generate highly realistic synthetic samples. Slower but produces the highest quality results. Recommended for important production use cases.
- "simple_oversample": Best for small datasets or quick prototyping. Fast random duplication with replacement. Good baseline but may lead to overfitting.
- "simple_undersample": Best when dataset is very large (\u003e100k rows) and majority class is redundant. Reduces dataset size by removing majority samples. Results in data loss - use cautiously.
- "hybrid": Balanced approach that meets in the middle. Undersamples majority and oversamples minority to a midpoint target. Good for moderate to severe imbalance without extreme data loss.

Decision Criteria:
1. **Class Distribution**: Severe imbalance (ratio \u003e10:1) → prefer tabudiff or hybrid
2. **Data Types**: Mostly numeric → smote works well; mixed/categorical → tabudiff better
3. **Dataset Size**: Small (\u003c1000) → simple_oversample; Medium → smote/hybrid; Large → tabudiff or undersample
4. **Quality vs Speed**: Need quick results → simple_oversample; need high quality → tabudiff
5. **User Request**: Always prioritize user's specific requirements

Return JSON only:
{{
    "strategy": str
}}
"""
        
        try:
            return self.get_decision_with_data(dataset_id, prompt)
        except Exception:
            return {"strategy": "simple_oversample"}

