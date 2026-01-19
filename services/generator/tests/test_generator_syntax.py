import sys
import os
import pandas as pd
import numpy as np
import pytest
from unittest.mock import MagicMock, patch

# MOCK GENUITY BEFORE IMPORT
sys.modules["genuity"] = MagicMock()
sys.modules["genuity.core_generator"] = MagicMock()
sys.modules["genuity.core_generator.ctgan"] = MagicMock()
sys.modules["genuity.core_generator.tvae"] = MagicMock()
sys.modules["genuity.core_generator.copula"] = MagicMock()
sys.modules["genuity.core_generator.tabudiff"] = MagicMock()
sys.modules["genuity.data_processor"] = MagicMock()

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from app.core.service import GeneratorService, _generators, _models

class TestGeneratorSyntax:
    def setup_method(self):
        self.service = GeneratorService()
        self.mock_req_patcher = patch('app.core.service.requests.request')
        self.mock_req = self.mock_req_patcher.start()
        
        # Mock Preprocessor behavior
        self.mock_preprocessor = MagicMock()
        sys.modules["genuity.data_processor"].TabularPreprocessor.return_value = self.mock_preprocessor
        
        # Mock fit_transform return
        # Needs to return a dict with "preprocessed" DF, "continuous" DF, etc.
        self.mock_proc_res = {
            "preprocessed": pd.DataFrame(np.random.rand(10, 5), columns=['c1','c2','o1','o2','meta']),
            "continuous": pd.DataFrame(np.random.rand(10, 2), columns=['c1','c2']),
            "categorical": pd.DataFrame(np.random.rand(10, 2), columns=['o1','o2']) # one-hot
        }
        self.mock_preprocessor.fit_transform.return_value = self.mock_proc_res
        self.mock_preprocessor.get_output_info.return_value = [{'start_idx':2, 'end_idx':4}] # for cat cols o1,o2

    def teardown_method(self):
        self.mock_req_patcher.stop()
        _generators.clear()
        _models.clear()

    def test_ctgan_uses_preprocessor(self):
        """Verify CTGAN pipeline uses TabularPreprocessor"""
        gid = self.service.start_training("url", "uid", "ctgan")
        
        # Mock download
        df = pd.DataFrame({'A': range(10), 'B': ['x']*10})
        csv_txt = df.to_csv(index=False)
        self.mock_req.return_value = MagicMock(status_code=200, text=csv_txt)
        
        self.service.train_model(gid)
        
        # Verify Preprocessor called
        self.mock_preprocessor.fit_transform.assert_called()
        
        # Verify CTGAN fit called with NUMPY array (not DataFrame)
        # Because we constructed it from cont+cat dfs in service
        mock_ctgan_cls = sys.modules["genuity.core_generator.ctgan"].CTGANAPI
        mock_ctgan = mock_ctgan_cls.return_value
        
        # Check args
        fit_call = mock_ctgan.fit.call_args
        assert fit_call, "CTGAN fit not called"
        
        data_arg = fit_call.kwargs.get('data')
        assert isinstance(data_arg, np.ndarray), "CTGAN fit received non-numpy data"
        assert 'output_info' in fit_call.kwargs

    def test_tvae_raw_dataframe(self):
        """Verify TVAE uses Raw DataFrame directly"""
        gid = self.service.start_training("url", "uid", "tvae")
        
        df = pd.DataFrame({'A': range(10), 'B': ['x']*10})
        csv_txt = df.to_csv(index=False)
        self.mock_req.return_value = MagicMock(status_code=200, text=csv_txt)
        
        self.service.train_model(gid)
        
        # Verify Preprocessor NOT called (except if used for downgrading? No, downgrading logic is manual check)
        # Note: If logic downgrades CTGAN->TVAE it might, but direct TVAE shouldn't
        # Actually our mock returns small data so no downgrade.
        
        # But wait, did we impact TVAE logic?
        # Code: elif model_type == "tvae": model.fit(df, ...)
        
        mock_tvae_cls = sys.modules["genuity.core_generator.tvae"].TVAEAPI
        mock_tvae = mock_tvae_cls.return_value
        
        fit_call = mock_tvae.fit.call_args
        assert fit_call
        # Arg 0 should be DataFrame
        assert isinstance(fit_call.args[0], pd.DataFrame)

if __name__ == "__main__":
    t = TestGeneratorSyntax()
    
    print("Running test_ctgan_uses_preprocessor...")
    t.setup_method()
    t.test_ctgan_uses_preprocessor()
    t.teardown_method()
    
    print("Running test_tvae_raw_dataframe...")
    t.setup_method()
    t.test_tvae_raw_dataframe()
    t.teardown_method()
    
    print("Passed")
