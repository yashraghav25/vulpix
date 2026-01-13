import os
import sys
from pathlib import Path
from typing import Dict, Any, List

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.tool_agent import BaseToolAgent

class ComposerToolAgent(BaseToolAgent):
    """Intelligent agent for Composer Service"""
    
    def analyze_and_decide(self, dataset_ids: List[str], user_specification: str) -> Dict[str, Any]:
        """Analyze datasets and decide composition strategy"""
        
        # Analyze first two datasets if available
        analyses = []
        for ds_id in dataset_ids[:2]:
            analyses.append(self.analyze_dataset(ds_id))

        prompt = f"""
        Analyze these datasets and user request to decide the best composition strategy.

        Datasets Analysis:
        {analyses}

        User Request: {user_specification}

        Decide:
        1. operation_type: "join" | "concat"
        2. join_config: (if join) {{ "how": "inner"|"left"|"right"|"outer", "on": ["col1", "col2"] }}
        3. concat_config: (if concat) {{ "axis": 0|1 }}

        Return JSON only:
        {{
            "operation_type": str,
            "join_config": dict,
            "concat_config": dict
        }}
        """
        
        try:
            return self.get_decision(prompt)
        except Exception:
            return {"operation_type": "concat", "concat_config": {"axis": 0}}
