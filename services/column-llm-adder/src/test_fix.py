
import unittest
from unittest.mock import MagicMock, patch
import pandas as pd
import sys
import os

# Add app to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from app.core.service import ColumnLLMService

class TestColumnLLMService(unittest.TestCase):
    def setUp(self):
        self.service = ColumnLLMService()
        # Mock LLM
        self.service.llm = MagicMock()
        self.service.llm.invoke.return_value.content = '["val1", "val2", "val3", "val4", "val5"]'

    @patch('app.core.service.requests')
    def test_add_column_flow(self, mock_requests):
        # Mock GCS Download
        mock_response_gcs = MagicMock()
        mock_response_gcs.text = "col1,col2\nval1,val1\nval2,val2\nval3,val3\nval4,val4\nval5,val5\nval6,val6"
        mock_response_gcs.status_code = 200
        
        # Mock Data Service Upload
        mock_response_upload = MagicMock()
        mock_response_upload.json.return_value = {
            "dataset_id": "test_id", 
            "dataset_url": "http://gcs/test.csv"
        }
        mock_response_upload.status_code = 200

        mock_requests.request.side_effect = [mock_response_gcs, mock_response_upload]

        # Execute
        result = self.service.add_column(
            dataset_url="http://fake-gcs/data.csv",
            user_id="user123",
            user_specification="add a funny column",
            new_column_name="funny_col",
            context_columns=["col1"]
        )

        # Verify
        print("\nTest Result:", result)
        self.assertEqual(result['column_added'], "funny_col")
        self.assertIn("Successfully added column", result['summary'])
        self.assertEqual(result['rows_generated'], 5)

if __name__ == '__main__':
    unittest.main()
