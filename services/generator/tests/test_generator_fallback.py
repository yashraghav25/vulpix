import sys
import os
import pandas as pd
import pytest
from unittest.mock import MagicMock, patch

# MOCK GENUITY BEFORE IMPORT
sys.modules["genuity"] = MagicMock()
sys.modules["genuity.core_generator"] = MagicMock()
sys.modules["genuity.core_generator.ctgan"] = MagicMock()
sys.modules["genuity.core_generator.tvae"] = MagicMock()
sys.modules["genuity.core_generator.copula"] = MagicMock()
sys.modules["genuity.data_processor"] = MagicMock()

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from app.core.service import GeneratorService, _generators, _models

class TestGeneratorFallback:
    def setup_method(self):
        self.service = GeneratorService()
        self.mock_req_patcher = patch('app.core.service.requests.request')
        self.mock_req = self.mock_req_patcher.start()
        
        # Mock requests download response
        df = pd.DataFrame({'A': range(100), 'B': ['x']*100})
        csv_txt = df.to_csv(index=False)
        self.mock_req.return_value = MagicMock(status_code=200, text=csv_txt)
        
        # Mock Preprocessor to avoid failure there
        self.mock_preprocessor = MagicMock()
        self.mock_preprocessor.fit_transform.return_value = {
            "preprocessed": pd.DataFrame({'A': range(100)}),
             "continuous": pd.DataFrame({'A': range(100)}),
             "categorical": None
        }
        self.mock_preprocessor.get_output_info.return_value = []
        sys.modules["genuity.data_processor"].TabularPreprocessor.return_value = self.mock_preprocessor

    def teardown_method(self):
        self.mock_req_patcher.stop()
        _generators.clear()
        _models.clear()

    @patch('app.core.service.GeneratorService._generate_summary')
    def test_ctgan_fallback_to_tvae(self, mock_summary):
        """Verify CTGAN failure triggers TVAE fallback"""
        mock_summary.return_value = "Summary"
        gid = self.service.start_training("url", "uid", "ctgan")
        
        # Mock CTGAN to raise Exception
        mock_ctgan_cls = sys.modules["genuity.core_generator.ctgan"].CTGANAPI
        mock_ctgan_instance = mock_ctgan_cls.return_value
        mock_ctgan_instance.fit.side_effect = ValueError("Simulated CTGAN Failure")
        
        # Mock TVAE to succeed
        mock_tvae_cls = sys.modules["genuity.core_generator.tvae"].TVAEAPI
        mock_tvae_instance = mock_tvae_cls.return_value
        
        self.service.train_model(gid)
        
        meta = _generators[gid]
        
        # Check status
        assert meta["status"] == "ready"
        # Check model type switched
        assert meta["model_type"] == "tvae"
        # Check trace
        trace_str = str(meta["trace"])
        assert "Primary model 'ctgan' failed" in trace_str
        assert "Fallback 'tvae' successful" in trace_str
        
    @patch('app.core.tool_agent.get_llm')
    def test_llm_summary_generation(self, mock_get_llm):
        """Verify LLM summary is called"""
        gid = self.service.start_training("url", "uid", "tvae")
        
        # Mock LLM
        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = '"This is a mocked summary."'
        mock_get_llm.return_value = mock_llm
        
        self.service.train_model(gid)
        
        meta = _generators[gid]
        assert meta["summary"] == "This is a mocked summary."

if __name__ == "__main__":
    t = TestGeneratorFallback()
    
    print("Running test_ctgan_fallback_to_tvae...")
    t.setup_method()
    t.test_ctgan_fallback_to_tvae()
    t.teardown_method()
    
    print("Running test_llm_summary_generation...")
    t.setup_method()
    t.test_llm_summary_generation()
    t.teardown_method()
    
    print("Passed")
