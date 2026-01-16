
import unittest
import pandas as pd
import sys
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

# Setup Paths
BASE_DIR = Path(r"d:\vulpix")
SERVICE_DIR = BASE_DIR / "services" / "generator" / "src"
COMMON_DIR = BASE_DIR / "libs" / "common" / "src"

sys.path.append(str(SERVICE_DIR))
sys.path.append(str(COMMON_DIR))

# Mock Storage
class MockStorage:
    def __init__(self):
        self.data = {}
        self.files = {}
    def load_dataframe(self, path):
        if path in self.data:
            return self.data[path]
        raise ValueError(f"Path {path} not found")
    def save_dataframe(self, df, path):
        self.data[path] = df
        return path
    def save_json(self, data, path):
        self.data[path] = data
    def load_json(self, path):
        if path in self.data:
            return self.data[path]
        raise ValueError
    def save_file(self, src, dest):
        self.files[dest] = "mock_file"
    def load_file(self, src, dest):
        with open(dest, 'w') as f:
            f.write("mock_model_content")

# Mock Genuity
import genuity
genuity.activate_license = MagicMock()
genuity.CTGAN = MagicMock()
genuity.CTGAN.return_value.fit = MagicMock()
genuity.CTGAN.return_value.sample = MagicMock(return_value=pd.DataFrame({"col": [1, 2]}))

from app.core.service import GeneratorService
from app.models.schemas import TrainRequest

# Patch get_storage
import app.core.service
app.core.service.get_storage = lambda: MockStorage()

class TestGeneratorLogic(unittest.TestCase):
    
    def setUp(self):
        self.service = GeneratorService()
        self.storage = self.service.storage
        self.dataset_id = "test-dataset"
        self.df = pd.DataFrame({"col": range(10)})
        self.storage.data[f"datasets/{self.dataset_id}/data.csv"] = self.df
        
    def test_start_training(self):
        print("\nTesting Start Training...")
        req = TrainRequest(
            dataset_id=self.dataset_id,
            user_specification="train ctgan",
            model_type="ctgan",
            epochs=10,
            batch_size=10
        )
        gen_id = self.service.start_training(req)
        self.assertIsNotNone(gen_id)
        
        # Verify metadata
        meta = self.service.get_metadata(gen_id)
        self.assertEqual(meta.status, "pending")
        
        # Test training task (synchronously)
        print("Running Training Task...")
        with patch('joblib.dump') as mock_dump:
            self.service.train_model_task(req, gen_id)
        
        meta = self.service.get_metadata(gen_id)
        self.assertEqual(meta.status, "ready")
        self.assertIn(f"generators/{gen_id}/model.pkl", self.storage.files)
        
    def test_sample(self):
        print("\nTesting Sample...")
        # Setup ready model
        gen_id = "test-gen"
        self.storage.data[f"generators/{gen_id}/metadata.json"] = {
            "generator_id": gen_id,
            "status": "ready",
            "model_type": "ctgan",
            "dataset_id": "ds1",
            "created_at": "2023-01-01T00:00:00"
        }
        self.storage.files[f"generators/{gen_id}/model.pkl"] = "mock"
        
        # Patch joblib.load
        with patch('joblib.load') as mock_load:
            mock_model = MagicMock()
            mock_model.sample.return_value = pd.DataFrame({"col": [1, 2]})
            mock_load.return_value = mock_model
            
            # Patch register with catalog
            with patch.object(self.service, '_register_with_catalog') as mock_reg:
                new_ds_id = self.service.sample(gen_id, 2)
                
                print("Sampled Dataset ID:", new_ds_id)
                self.assertIsNotNone(new_ds_id)
                self.assertIn(f"datasets/{new_ds_id}/data.csv", self.storage.data)
                mock_model.sample.assert_called_with(2)

if __name__ == '__main__':
    unittest.main()
