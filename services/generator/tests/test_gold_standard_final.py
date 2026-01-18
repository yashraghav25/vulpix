import sys
import os
import io
import pandas as pd
import pytest
from unittest.mock import MagicMock, patch, ANY

# Mock GENUITY modules structure to avoid import errors
sys.modules["genuity"] = MagicMock()
sys.modules["genuity.core_generator"] = MagicMock()
sys.modules["genuity.core_generator.ctgan"] = MagicMock()
sys.modules["genuity.core_generator.tvae"] = MagicMock()
sys.modules["genuity.core_generator.copula"] = MagicMock()
sys.modules["genuity.data_processor"] = MagicMock()

# Add service path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from app.core import service # Import module to patch globals if needed
from app.core.service import GeneratorService, _generators, _models

class TestGeneratorGoldStandardFinal:
    
    def setup_method(self):
        self.service = GeneratorService()
        _generators.clear()
        
        # Mocks
        self.mock_req_patcher = patch('app.core.service.requests.request')
        self.mock_req = self.mock_req_patcher.start()
        
        self.sleep_patcher = patch('time.sleep')
        self.mock_sleep = self.sleep_patcher.start()
        
        # License mock
        self.env_patcher = patch('app.core.service.os.getenv', return_value="fake_key")
        self.env_patcher.start()

    def teardown_method(self):
        self.mock_req_patcher.stop()
        self.sleep_patcher.stop()
        self.env_patcher.stop()

    def test_sanitization_memory_guard(self):
        """Feature: Memory Safety Guard (>1M rows)"""
        gid = self.service.start_training("url", "uid", "ctgan")
        
        # Mock 1.1M rows CSV
        # We don't need real 1M rows, just mock len(df) result or read_csv
        with patch('app.core.service.pd.read_csv') as mock_read:
            mock_df = MagicMock()
            mock_df.__len__.return_value = 1_100_000
            # Ensure dropna works
            mock_df.columns = ['A']
            mock_read.return_value = mock_df
            
            # Request returns dummy
            self.mock_req.return_value = MagicMock(status_code=200, text="dummy")
            
            with patch.object(self.service, '_train_implementation') as mock_train:
                self.service.train_model(gid)
                
                meta = _generators[gid]
                trace = str(meta["trace"])
                
                # Check Guard Log
                assert "Dataset large (1100000)" in trace or "Training might be slow" in trace

    def test_sanitization_drop_empty(self):
        """Feature: Drop Empty Columns"""
        gid = self.service.start_training("url", "uid", "ctgan")
        
        # Real DF with empty col
        df = pd.DataFrame({'A': [1, 2], 'B': [None, None]})
        
        with patch('app.core.service.pd.read_csv', return_value=df):
             self.mock_req.return_value = MagicMock(status_code=200, text="dummy")
             
             with patch.object(self.service, '_train_implementation') as mock_train:
                 self.service.train_model(gid)
                 
                 # Verify passed DF to train has only col A
                 args, _ = mock_train.call_args
                 df_passed = args[1] # model_type, df, meta, id
                 assert 'B' not in df_passed.columns
                 assert 'A' in df_passed.columns

    def test_performance_caps_downgrade(self):
        """Feature: Performance Caps (Downgrade CTGAN -> TVAE)"""
        gid = self.service.start_training("url", "uid", "ctgan")
        
        # Mock 25k rows
        mock_df = MagicMock()
        mock_df.__len__.return_value = 25_000
        mock_df.dropna.return_value = None # inplace
        
        with patch('app.core.service.pd.read_csv', return_value=mock_df):
             self.mock_req.return_value = MagicMock(status_code=200, text="dummy")
             
             with patch.object(self.service, '_train_implementation') as mock_train:
                 self.service.train_model(gid)
                 
                 # Verify called with TVAE
                 args, _ = mock_train.call_args
                 assert args[0] == "tvae"
                 
                 meta = _generators[gid]
                 assert meta["model_type"] == "tvae"
                 assert "Downgraded CTGAN to TVAE" in str(meta["trace"])

    def test_fallback_chain(self):
        """Feature: Never Fail Fallback (TVAE -> Copula)"""
        gid = self.service.start_training("url", "uid", "tvae")
        
        # Mock 1k rows
        mock_df = MagicMock()
        mock_df.__len__.return_value = 1000
        
        with patch('app.core.service.pd.read_csv', return_value=mock_df):
             self.mock_req.return_value = MagicMock(status_code=200, text="dummy")
             
             # Mock _train_implementation to FAIL on tvae, SUCCEED on copula
             with patch.object(self.service, '_train_implementation') as mock_train:
                 def side_effect(model_type, *args):
                     if model_type == "tvae":
                         raise ValueError("TVAE Exploded")
                     return # Success for others
                 
                 mock_train.side_effect = side_effect
                 
                 self.service.train_model(gid)
                 
                 meta = _generators[gid]
                 trace = str(meta["trace"])
                 
                 # Should have tried TVAE, Failed, Tried Copula, Succeeded
                 assert "Primary model 'tvae' failed" in trace
                 assert "Attempting fallback: copula" in trace
                 assert "Fallback 'copula' successful" in trace
                 assert meta["status"] == "ready"
                 assert meta["model_type"] == "copula"

    @patch('app.core.service.GeneratorService._generate_summary')
    def test_llm_summary_integration(self, mock_summary):
        """Feature: LLM Summary"""
        gid = self.service.start_training("url", "uid", "ctgan")
        mock_summary.return_value = "LLM Summary Text"
        
        with patch('app.core.service.pd.read_csv', return_value=pd.DataFrame({'A':[1]})):
            self.mock_req.return_value = MagicMock(status_code=200, text="dummy")
            with patch.object(self.service, '_train_implementation'):
                self.service.train_model(gid)
                
                meta = _generators[gid]
                assert meta["summary"] == "LLM Summary Text"
                mock_summary.assert_called()

if __name__ == "__main__":
    # Manually run tests
    t = TestGeneratorGoldStandardFinal()
    try:
        print("Running test_sanitization_memory_guard...")
        t.setup_method()
        t.test_sanitization_memory_guard()
        t.teardown_method()
        
        print("Running test_sanitization_drop_empty...")
        t.setup_method()
        t.test_sanitization_drop_empty()
        t.teardown_method()
        
        print("Running test_performance_caps_downgrade...")
        t.setup_method()
        t.test_performance_caps_downgrade()
        t.teardown_method()
        
        print("Running test_fallback_chain...")
        t.setup_method()
        t.test_fallback_chain()
        t.teardown_method()
        
        print("Running test_llm_summary_integration...")
        t.setup_method()
        t.test_llm_summary_integration()
        t.teardown_method()
        
        print("ALL GOLD STANDARD TESTS PASSED")
    except Exception as e:
        print(f"FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
