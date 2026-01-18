import sys
import os
import pandas as pd
import pytest
from unittest.mock import MagicMock, patch, ANY

# Add service path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from app.core import service
from app.core.service import ModelingService, MODEL_CACHE

class TestModelingGoldStandard:
    
    def setup_method(self):
        self.service = ModelingService()
        MODEL_CACHE.clear()
        
        # Mocks
        self.mock_req_patcher = patch('app.core.service.requests.request')
        self.mock_req = self.mock_req_patcher.start()
        
        self.sleep_patcher = patch('time.sleep')
        self.mock_sleep = self.sleep_patcher.start()

    def teardown_method(self):
        self.mock_req_patcher.stop()
        self.sleep_patcher.stop()

    def test_sanitization_memory_guard(self):
        """Feature: Memory Safety Guard (>1M rows)"""
        # Strategy: Mock DF with huge len, but break early to avoid training
        with patch('app.core.service.pd.read_csv') as mock_read:
            mock_df = MagicMock()
            mock_df.__len__.return_value = 1_100_000
            mock_df.columns = ['A', 'target']
            # Make dropna return self to avoid chain issues
            mock_df.dropna.return_value = mock_df
            mock_read.return_value = mock_df
            
            self.mock_req.return_value = MagicMock(status_code=200, text="dummy")
            
            # Injection: Stop at split to verify trace before training
            with patch('app.core.service.train_test_split', side_effect=RuntimeError("StopTest")):
                try:
                    self.service.train_model(
                        "url", "uid", "target", task_type="classification", model_type="logistic_regression"
                    )
                except ValueError as e:
                    # Service catches exceptions and re-raises ValueError("Training failed: StopTest")
                    # We need to inspect the trace which is local var... 
                    # Problem: trace is local to train_model, verified via return.
                    # If exception raised, we validly lose trace access unless we mock logger or something.
                    pass

        # Wait, if I can't see trace because of exception, I must mock logger?
        # Re-plan: Mock logger
        with patch('app.core.service.logger') as mock_logger:
            with patch('app.core.service.pd.read_csv') as mock_read:
                mock_df = MagicMock()
                mock_df.__len__.return_value = 1_100_000
                mock_df.columns = ['A', 'target']
                mock_df.dropna.return_value = mock_df
                mock_read.return_value = mock_df
                self.mock_req.return_value = MagicMock(status_code=200, text="dummy")

                with patch('app.core.service.train_test_split', side_effect=RuntimeError("StopTest")):
                     try:
                        self.service.train_model("url", "uid", "target")
                     except ValueError:
                        pass
            
            # Verify logger called with expected warning
            # logger.warning(msg)
            args_list = mock_logger.warning.call_args_list
            found = any("Dataset large" in str(args) for args in args_list)
            assert found, "Did not find large dataset warning in logs"

    def test_sanitization_drop_empty(self):
        """Feature: Drop Empty Columns"""
        # Use Real DF
        df = pd.DataFrame({'A': [1, 2], 'Empty': [None, None], 'target': [0, 1]})
        
        with patch('app.core.service.pd.read_csv', return_value=df):
             self.mock_req.return_value = MagicMock(status_code=200, text="dummy")
             
             # Stop at split
             with patch('app.core.service.train_test_split', side_effect=RuntimeError("StopTest")):
                 try:
                     self.service.train_model("url", "uid", "target")
                 except ValueError as e:
                     # Since we use Real DF, we can rely on trace if we could access it? 
                     # No, we rely on checking side effects on DF if passed by ref, but here X is copy.
                     # Let's check logger? No, "Dropped empty columns" is appended to trace, not always logged as warning (code check: "Dropped empty cols" -> trace only)
                     pass
        
        # We need to assert logic.
        # Let's inspect 'X' passed to get_dummies?
        with patch('app.core.service.pd.read_csv', return_value=df):
             with patch('app.core.service.pd.get_dummies') as mock_dummies:
                 with patch('app.core.service.train_test_split', side_effect=RuntimeError("StopTest")):
                     try:
                         self.service.train_model("url", "uid", "target")
                     except:
                         pass
                 
                 # Verify get_dummies called with DF excluding 'Empty'
                 assert mock_dummies.called
                 args, _ = mock_dummies.call_args
                 df_passed = args[0]
                 assert 'Empty' not in df_passed.columns
                 assert 'A' in df_passed.columns

    def test_performance_caps_downgrade(self):
        """Feature: Performance Caps"""
        # Use Real DF (small) but Mock len() check? OR Mock initial_rows var?
        # Code: initial_rows = len(df).
        # We can't mock local var.
        # We must use MagicMock for DF to fake len.
        
        with patch('app.core.service.pd.read_csv') as mock_read:
            mock_df = MagicMock()
            mock_df.__len__.return_value = 150_000
            mock_df.columns = ['A', 'target']
            mock_df.dropna.return_value = mock_df # inplace
            mock_df.drop.return_value = mock_df # X
            
            mock_read.return_value = mock_df
            self.mock_req.return_value = MagicMock(status_code=200, text="dummy")
            
            with patch('app.core.service.logger') as mock_logger:
                with patch('app.core.service.train_test_split', side_effect=RuntimeError("StopTest")):
                     try:
                        self.service.train_model("url", "uid", "target", model_type="xgboost")
                     except:
                        pass
                
                # Check logger for downgrade warning
                args_list = mock_logger.warning.call_args_list
                found = any("Downgrading xgboost" in str(args) for args in args_list)
                assert found, "Did not find downgrade warning log"

    @patch('app.core.service.ModelingService._generate_summary')
    def test_llm_summary_integration(self, mock_summary):
        """Feature: LLM Summary"""
        mock_summary.return_value = "LLM Summary Text"
        
        # Real DF slightly larger to ensure split has classes
        df = pd.DataFrame({'A': [1, 2, 3, 4, 5, 6], 'target': [0, 1, 0, 1, 0, 1]})
        
        with patch('app.core.service.pd.read_csv', return_value=df):
            self.mock_req.return_value = MagicMock(status_code=200, text="dummy")
            
            # Need to let it finish to get return
            with patch.object(self.service, '_compute_classification_metrics', return_value={'accuracy': 1.0}):
                 res = self.service.train_model("url", "uid", "target", model_type="logistic_regression")
                 
                 assert res["summary"] == "LLM Summary Text"
                 assert "trace" in res

if __name__ == "__main__":
    t = TestModelingGoldStandard()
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
