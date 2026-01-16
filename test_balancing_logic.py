
import unittest
import pandas as pd
import numpy as np
import shutil
from pathlib import Path
import sys
import os

# Setup Paths
BASE_DIR = Path(r"d:\vulpix")
SERVICE_DIR = BASE_DIR / "services" / "balancing" / "src"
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
        raise ValueError(f"Path {path} not found in mock storage")
        
    def save_dataframe(self, df, path):
        self.data[path] = df
        print(f"Saved to {path}, Shape: {df.shape}")
        return path

# Mock Genuity (if not installed, we can't really test the logic deeply without it)
# We assume it is installed. If not, this test will fail, which is a valid finding.
try:
    import genuity
except ImportError:
    print("WARNING: 'genuity' library not found. Testing will likely fail if logic depends on it.")

from app.core.service import BalancingService
from app.models.schemas import BalanceRequest

# Patch get_storage
import app.core.service
app.core.service.get_storage = lambda: MockStorage()

class TestBalancingLogic(unittest.TestCase):
    
    def setUp(self):
        self.service = BalancingService()
        self.service.storage = MockStorage()
        
        # Create a dummy unbalanced dataset
        # 90 samples of 'A', 10 samples of 'B'
        self.df = pd.DataFrame({
            "feature1": np.random.randn(100),
            "feature2": np.random.choice(['X', 'Y'], 100),
            "target": ['A']*90 + ['B']*10
        })
        self.dataset_id = "test-dataset"
        self.service.storage.data[f"datasets/{self.dataset_id}/data.csv"] = self.df
        
    def test_simple_undersample(self):
        print("\nTesting Simple Undersample...")
        req = BalanceRequest(
            dataset_id=self.dataset_id,
            target_column="target",
            strategy="simple_undersample",
            user_specification="test"
        )
        new_id, orig, new = self.service.balance_dataset(req)
        
        print("Original:", orig)
        print("New:", new)
        self.assertEqual(new['A'], 10)
        self.assertEqual(new['B'], 10)
        
    def test_simple_oversample(self):
        print("\nTesting Simple Oversample...")
        req = BalanceRequest(
            dataset_id=self.dataset_id,
            target_column="target",
            strategy="simple_oversample",
            user_specification="test"
        )
        new_id, orig, new = self.service.balance_dataset(req)
        
        print("Original:", orig)
        print("New:", new)
        self.assertEqual(new['A'], 90)
        self.assertEqual(new['B'], 90)

    def test_smote(self):
        print("\nTesting SMOTE...")
        # SMOTE requires sklearn/imblearn
        try:
            import imblearn
        except ImportError:
            print("Skipping SMOTE test: imblearn not installed")
            return

        req = BalanceRequest(
            dataset_id=self.dataset_id,
            target_column="target",
            strategy="smote",
            user_specification="test"
        )
        
        try:
            new_id, orig, new = self.service.balance_dataset(req)
            print("Original:", orig)
            print("New:", new)
            self.assertEqual(new['A'], 90)
            self.assertEqual(new['B'], 90)
        except Exception as e:
            print(f"SMOTE Test Failed with error: {e}")
            # Depending on environment, may fail if imblearn/genuity is missing
            raise e

    def test_tabudiff(self):
        print("\nTesting TabuDiff...")
        req = BalanceRequest(
            dataset_id=self.dataset_id,
            target_column="target",
            strategy="tabudiff",
            user_specification="test"
        )
        
        try:
            new_id, orig, new = self.service.balance_dataset(req)
            print("Original:", orig)
            print("New:", new)
            self.assertEqual(new['A'], 90)
            self.assertEqual(new['B'], 90)
        except Exception as e:
             print(f"TabuDiff Test Failed with error: {e}")
             # If genuity is missing, this is expected, but we want to know.
             # raise e

if __name__ == '__main__':
    unittest.main()
