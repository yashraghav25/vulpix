
import unittest
import pandas as pd
import numpy as np
import shutil
from pathlib import Path
import sys
import os
from unittest.mock import MagicMock, patch

# Setup Paths
BASE_DIR = Path(r"d:\vulpix")
SERVICE_DIR = BASE_DIR / "services" / "ingestion" / "src"
COMMON_DIR = BASE_DIR / "libs" / "common" / "src"

sys.path.append(str(SERVICE_DIR))
sys.path.append(str(COMMON_DIR))

# Mock Storage
class MockStorage:
    def __init__(self):
        self.data = {}
        
    def save_dataframe(self, df, path):
        self.data[path] = df
        print(f"Saved DF to {path}")
        return path
    
    def save_file(self, tmp_path, dest_path):
        self.data[dest_path] = "MOCK_FILE_CONTENT"
        print(f"Saved File to {dest_path}")
        return dest_path
        
    def load_dataframe(self, path):
        return self.data.get(path)

# Mock Genuity Preprocessor
class MockPreprocessor:
    def __init__(self, **kwargs):
        self.column_info = {
            'continuous_columns': ['feature'],
            'categorical_columns': ['category']
        }
        
    def fit_transform(self, df):
        return {'preprocessed': df}
        
    def get_column_info(self):
        return self.column_info
        
    def save_preprocessor(self, path):
        with open(path, 'w') as f:
            f.write("mock_preprocessor")

import genuity
genuity.TabularPreprocessor = MockPreprocessor
genuity.activate_license = MagicMock()

from app.core.service import IngestionService

# Patch get_storage
import app.core.service
app.core.service.get_storage = lambda: MockStorage()

class TestIngestionLogic(unittest.TestCase):
    
    def setUp(self):
        os.environ["GENUITY_LICENSE_KEY"] = "mock_license_key"
        self.service = IngestionService()
        self.storage = self.service.storage
        
        # Create dummy file
        self.test_file_path = "test_upload.csv"
        self.df = pd.DataFrame({
            "feature": [1.0, 2.0, 3.0],
            "category": ["A", "B", "A"]
        })
        self.df.to_csv(self.test_file_path, index=False)
        
    def tearDown(self):
        if os.path.exists(self.test_file_path):
            os.remove(self.test_file_path)

    @patch('app.core.service.requests.post')
    def test_process_upload(self, mock_post):
        print("\nTesting Process Upload...")
        
        # Mock Catalog Response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_post.return_value = mock_response
        
        metadata = self.service.process_upload(
            file_path=self.test_file_path,
            filename="test_upload.csv",
            user_id="test_user"
        )
        
        print("Metadata:", metadata)
        
        # Verify
        self.assertEqual(metadata.row_count, 3)
        self.assertEqual(metadata.column_count, 2)
        self.assertTrue(any(c.name == 'feature' for c in metadata.columns))
        
        # Verify Storage
        self.assertIn(f"datasets/{metadata.dataset_id}/data.csv", self.storage.data)
        self.assertIn(f"datasets/{metadata.dataset_id}/preprocessor.joblib", self.storage.data)
        
        # Verify Catalog Call
        mock_post.assert_called_once()
        print("Catalog called successfully")

if __name__ == '__main__':
    unittest.main()
