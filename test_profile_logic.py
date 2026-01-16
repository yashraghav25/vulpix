
import unittest
import pandas as pd
import numpy as np
from pathlib import Path
import sys
import os
from unittest.mock import MagicMock, patch

# Setup Paths
BASE_DIR = Path(r"d:\vulpix")
SERVICE_DIR = BASE_DIR / "services" / "profile-service" / "src"
COMMON_DIR = BASE_DIR / "libs" / "common" / "src"

sys.path.append(str(SERVICE_DIR))
sys.path.append(str(COMMON_DIR))

# Mock Storage
class MockStorage:
    def __init__(self):
        self.data = {}
    def load_dataframe(self, path):
        if path in self.data:
            return self.data[path]
        raise ValueError(f"Path {path} not found")

# Mock Genuity
import genuity
genuity.activate_license = MagicMock()

from app.core.service import ProfileService

# Patch get_storage
import app.core.service
app.core.service.get_storage = lambda: MockStorage()

class TestProfileLogic(unittest.TestCase):
    
    def setUp(self):
        self.service = ProfileService()
        self.storage = self.service.storage
        
        # Create dummy datasets
        self.ds_id = "dataset-1"
        self.synth_id = "dataset-synth"
        
        self.df = pd.DataFrame({
            "age": [25, 30, 35, 40],
            "city": ["NY", "SF", "LA", "NY"],
            "email": ["a@b.com", "c@d.com", "e@f.com", "g@h.com"]
        })
        self.df_synth = pd.DataFrame({
            "age": [26, 29, 36, 41],
            "city": ["NY", "SF", "LA", "SF"],
            "email": ["x@y.com", "z@w.com", "u@v.com", "i@j.com"]
        })
        
        self.storage.data[f"datasets/{self.ds_id}/data.csv"] = self.df
        self.storage.data[f"datasets/{self.synth_id}/data.csv"] = self.df_synth
        
    def test_profile_dataset(self):
        print("\nTesting Profile Dataset...")
        result = self.service.profile_dataset(self.ds_id)
        print("Profile Result:", result)
        
        self.assertEqual(result['row_count'], 4)
        self.assertTrue(result['pii_detected']) # "email" col
        self.assertIn("email", result['pii_columns'])
        
    def test_evaluate_quality(self):
        print("\nTesting Evaluate Quality...")
        metrics = ["ks", "tvd"]
        result = self.service.evaluate_quality(self.ds_id, self.synth_id, metrics)
        print("Evaluate Result:", result)
        
        self.assertIn("overall_score", result)
        self.assertIn("metrics", result)
        
    def test_assess_privacy(self):
        print("\nTesting Assess Privacy...")
        result = self.service.assess_privacy(self.ds_id)
        print("Privacy Result:", result)
        
        self.assertEqual(result['risk_score'], 0.0) # No duplicates in mock data

if __name__ == '__main__':
    unittest.main()
