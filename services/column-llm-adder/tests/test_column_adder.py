import sys
import os
import pandas as pd
import pytest
from unittest.mock import MagicMock

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from app.core.service import ColumnLLMService

class TestColumnAdder:
    def setup_method(self):
        self.service = ColumnLLMService()
        # Mock external dependencies
        self.service._download_dataset = MagicMock()
        # Mock external dependencies
        self.service._download_dataset = MagicMock()
        
        def mock_upload(df, user_id, column_added):
            return {
                'dataset_id': 'test_id', 
                'dataset_url': 'test_url', 
                'column_added': column_added,
                'message': 'test_msg'
            }
        self.service._upload_result = MagicMock(side_effect=mock_upload)
        # Determine if we have LLM or not, tests should pass either way
        # fallbacks are used if no LLM
        
    def test_add_column_basic(self):
        """Test adding a column with explicit name"""
        df = pd.DataFrame({'A': [1, 2, 3], 'B': [4, 5, 6]})
        self.service._download_dataset.return_value = df.copy()
        
        result = self.service.add_column(
            dataset_url="mock_url",
            user_id="user",
            user_specification="add summary",
            new_column_name="summary_col"
        )
        
        assert result['column_added'] == "summary_col"
        assert "summary" in result
        assert "trace" in result
        assert "rows_generated" in result
        
        # Verify upload called with new column
        args = self.service._upload_result.call_args
        df_uploaded = args[0][0] # First arg of first call
        assert "summary_col" in df_uploaded.columns
        assert len(df_uploaded) == 3

    def test_add_column_sanitize(self):
        """Test sanitization (empty cols)"""
        df = pd.DataFrame({'A': [1, 2], 'Empty': [None, None]})
        self.service._download_dataset.return_value = df.copy()
        
        result = self.service.add_column(
            dataset_url="mock_url",
            user_id="user",
            user_specification="add tag",
            new_column_name="tag"
        )
        
        # Verify Empty dropped
        args = self.service._upload_result.call_args
        df_uploaded = args[0][0]
        assert "Empty" not in df_uploaded.columns
        assert "A" in df_uploaded.columns
        assert "tag" in df_uploaded.columns

    def test_infer_name_fallback(self):
        """Test inference fallback (heuristic)"""
        # Force no LLM
        self.service.llm = None
        
        df = pd.DataFrame({'A': [1]})
        self.service._download_dataset.return_value = df
        
        result = self.service.add_column(
            dataset_url="mock",
            user_id="u",
            user_specification="add a funny joke column",
            new_column_name=None 
        )
        
        # Heuristic filters stop words. "funny joke column" -> funny_joke
        # Logic: [w for w in words if w not in STOP] -> funny, joke (column is stop word probably? check logic)
        # Stop words in service: "add", "create", "new", "column", "the", "a", "an", "for", "generate"
        # "funny", "joke" remain.
        inferred = result['column_added']
        assert "funny" in inferred or "joke" in inferred

if __name__ == "__main__":
    t = TestColumnAdder()
    t.setup_method()
    t.test_add_column_basic()
    t.test_add_column_sanitize()
    t.test_infer_name_fallback()
    print("All tests passed!")
