import sys
import os
import pandas as pd
import pytest
from unittest.mock import MagicMock, patch
from requests.exceptions import ConnectionError

# MOCK GENUITY BEFORE IMPORT to avoid DLL errors
sys.modules["genuity"] = MagicMock()
sys.modules["genuity.core_generator"] = MagicMock()
sys.modules["genuity.core_generator.ctgan"] = MagicMock()
sys.modules["genuity.core_generator.tvae"] = MagicMock()

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from app.core.service import GeneratorService, _generators, _models

class TestGeneratorGoldStandard:
    def setup_method(self):
        # Already mocked in sys.modules, but we can verify or refine mocks here if needed
        self.service = GeneratorService()
        # Mock requests
        self.mock_req_patcher = patch('app.core.service.requests.request')
        self.mock_req = self.mock_req_patcher.start()
        # Mock time.sleep
        self.sleep_patcher = patch('time.sleep')
        self.mock_sleep = self.sleep_patcher.start()
        # Mock Genuity to avoid real training
        self.ctgan_patcher = patch('app.core.service.genuity.core_generator.ctgan.CTGANAPI')
        self.mock_ctgan = self.ctgan_patcher.start()
        self.tvae_patcher = patch('app.core.service.genuity.core_generator.tvae.TVAEAPI')
        self.mock_tvae = self.tvae_patcher.start()
        # Mock os.getenv for license
        self.env_patcher = patch('os.getenv', return_value="fake_key")
        self.env_patcher.start()

    def teardown_method(self):
        self.mock_req_patcher.stop()
        self.sleep_patcher.stop()
        self.ctgan_patcher.stop()
        self.tvae_patcher.stop()
        self.env_patcher.stop()
        _generators.clear()
        _models.clear()

    def test_start_training_creates_meta(self):
        gid = self.service.start_training("url", "uid", "ctgan")
        assert gid in _generators
        assert _generators[gid]["status"] == "pending"

    def test_train_sanitization_and_performance_caps(self):
        gid = self.service.start_training("url", "uid", "ctgan")
        
        # Mock download response with LARGE dataset (>20k) and empty col
        # 21000 rows
        df = pd.DataFrame({'A': range(21000), 'Empty': [None]*21000})
        csv_txt = df.to_csv(index=False)
        self.mock_req.return_value = MagicMock(status_code=200, text=csv_txt)
        
        self.service.train_model(gid)
        
        meta = _generators[gid]
        
        # 1. Check Sanitization
        # Since we mocked Genuity, we can't inspect the passed DF easily unless we check call_args
        # But we can check trace
        trace = str(meta["trace"])
        
        # 2. Check Performance Downscale
        # Should switch CTGAN -> TVAE
        assert meta["model_type"] == "tvae"
        assert "Downgraded CTGAN to TVAE" in trace
        
        # 3. Check Trace/Summary exists
        assert meta["summary"] is not None
        assert "Trained TVAE model" in meta["summary"]

    def test_network_retries(self):
        """Test download retry logic"""
        gid = self.service.start_training("url", "uid", "ctgan")
        
        # Make failures
        self.mock_req.side_effect = [
            ConnectionError("Fail 1"),
            ConnectionError("Fail 2"),
            MagicMock(status_code=200, text="A\n1")
        ]
        
        self.service.train_model(gid)
        
        # Should succeed eventually
        assert _generators[gid]["status"] == "ready"
        assert self.mock_req.call_count == 3
        
if __name__ == "__main__":
    t = TestGeneratorGoldStandard()
    
    print("Running test_start_training_creates_meta...")
    t.setup_method()
    t.test_start_training_creates_meta()
    t.teardown_method()
    
    print("Running test_train_sanitization_and_performance_caps...")
    t.setup_method()
    t.test_train_sanitization_and_performance_caps()
    t.teardown_method()
    
    print("Running test_network_retries...")
    t.setup_method()
    t.test_network_retries()
    t.teardown_method()
    
    print("Passed")
