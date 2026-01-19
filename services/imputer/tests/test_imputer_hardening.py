import sys
import os
import pandas as pd
import pytest
from unittest.mock import MagicMock, patch

# MOCK GENUITY BEFORE IMPORT
sys.modules["genuity"] = MagicMock()
sys.modules["genuity.data_processor"] = MagicMock()

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from app.core.service import ImputerService

class TestImputerHardening:
    def setup_method(self):
        self.service = ImputerService()
        self.mock_req_patcher = patch('app.core.service.requests.request')
        self.mock_req = self.mock_req_patcher.start()
        
        # Mock requests download response
        # Create DF with one empty column and some missing values
        df = pd.DataFrame({
            'A': [1, 2, None, 4],
            'B': ['x', None, 'z', 'w'],
            'Empty': [None, None, None, None] 
        })
        csv_txt = df.to_csv(index=False)
        
        # Mock responses: 1. Download (GET), 2. Upload (POST)
        mock_resp_get = MagicMock()
        mock_resp_get.status_code = 200
        mock_resp_get.text = csv_txt
        
        mock_resp_post = MagicMock()
        mock_resp_post.status_code = 200
        mock_resp_post.json.return_value = {"dataset_id": "test_id", "dataset_url": "new_url"}
        
        self.mock_req.side_effect = [mock_resp_get, mock_resp_post]

        # Mock Preprocessor
        self.mock_preprocessor = MagicMock()
        sys.modules["genuity"].TabularPreprocessor.return_value = self.mock_preprocessor
        
        # Mock Postprocessor
        self.mock_postprocessor = MagicMock()
        sys.modules["genuity"].TabularPostprocessor.return_value = self.mock_postprocessor

    def teardown_method(self):
        self.mock_req_patcher.stop()

    @patch('app.core.service.ImputerService._generate_summary')
    def test_end_to_end_hardening(self, mock_summary):
        """Verify Trace, Sanitization, and Summary"""
        mock_summary.return_value = "Summary"
        
        # Mock successful Genuity run
        # Preprocessor returns 'preprocessed'
        self.mock_preprocessor.fit_transform.return_value = {'preprocessed': MagicMock()}
        # Postprocessor returns cleaned DF
        cleaned_df = pd.DataFrame({'A': [1,2,3,4], 'B': ['x','y','z','w']}) # 'Empty' gone
        self.mock_postprocessor.inverse_transform_modified_data.return_value = cleaned_df
        
        res = self.service.impute_missing_values("url", "uid", "ml")
        
        trace = str(res["trace"])
        
        # 1. Check Sanitization (Empty column dropped)
        assert "Dropped 1 empty columns" in trace
        
        # 2. Check Trace Logging
        assert "Downloaded" in trace or "Downloading" in trace
        assert "Genuity imputation successful" in trace
        
        # 3. Check Response Structure
        assert "summary" in res
        assert "trace" in res
        assert res["cells_imputed"] == 2 # 1 in A, 1 in B

    @patch('app.core.service.ImputerService._simple_impute')
    @patch('app.core.service.ImputerService._generate_summary')
    def test_fallback_logic(self, mock_summary, mock_simple):
        """Verify Fallback to Simple Imputation"""
        mock_summary.return_value = "Summary"
        mock_simple.return_value = pd.DataFrame({'A': [1], 'B': ['x']})
        
        # Force Genuity Failure
        self.mock_preprocessor.fit_transform.side_effect = Exception("Genuity DLL Error")
        
        res = self.service.impute_missing_values("url", "uid", "ml")
        
        trace = str(res["trace"])
        assert "Primary imputation failed" in trace
        assert "Fallback to Simple Imputation" in trace
        
        # Ensure simple impute was called
        mock_simple.assert_called()

if __name__ == "__main__":
    t = TestImputerHardening()
    
    print("Running test_end_to_end_hardening...")
    t.setup_method()
    t.test_end_to_end_hardening()
    t.teardown_method()
    
    print("Running test_fallback_logic...")
    t.setup_method()
    t.test_fallback_logic()
    t.teardown_method()
    
    print("Passed")
