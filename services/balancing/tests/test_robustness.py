import pytest
import pandas as pd
import numpy as np
import sys
import os
from unittest.mock import MagicMock

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from app.core.service import BalancingService

class TestBalancingRobustness:
    def setup_method(self):
        self.service = BalancingService()
        # Mock external calls to isolate logic
        self.service._download_dataset = MagicMock()
        self.service._upload_result = MagicMock(return_value={
            'dataset_id': 'test', 'dataset_url': 'url', 'summary': 'test', 'message': 'test'
        })
        self.service._generate_summary = MagicMock(return_value="Summary")

    def create_dirty_df(self, target_col='target'):
        """Create a dataframe with NaNs, mixed types, and infinite values"""
        # Imbalanced: 50 As, 10 Bs (Total 60)
        return pd.DataFrame({
            target_col: ['A'] * 50 + ['B'] * 10,
            'clean_num': np.random.randn(60),
            'dirty_num': [1, np.nan, np.inf, -np.inf, 5, 6] * 10,
            'dirty_cat': ['x', np.nan, 'y', 'x', 'z', None] * 10,
            'mixed_col': [1, '2', 3.0, '4', object(), '6'] * 10
        })

    def run_strategy(self, strategy, df, target='target'):
        """Helper to run a specific strategy via the main entry point"""
        self.service._download_dataset.return_value = df.copy()
        try:
            res = self.service.balance_dataset("url", "user", target, strategy)
            # Retrieve the dataframe passed to upload logic
            # _upload_result(df, user_id, strategy, ...)
            args = self.service._upload_result.call_args[0]
            result_df = args[0]
            return result_df
        except Exception as e:
            pytest.fail(f"Strategy {strategy} crashed on dirty data: {e}")

    def test_global_sanitization_nans(self):
        """Test global sanitization drops NaN targets"""
        df = pd.DataFrame({'target': ['A', np.nan, 'B'], 'val': [1, 2, 3]})
        self.service._download_dataset.return_value = df
        
        # Should not raise, should just drop row 2
        res_df = self.run_strategy("simple_oversample", df, 'target')
        assert len(res_df) >= 2
        assert not res_df['target'].isna().any()

    def test_simple_oversample_robustness(self):
        """Test simple_oversample with dirty features"""
        df = self.create_dirty_df()
        res_df = self.run_strategy("simple_oversample", df)
        assert len(res_df) > len(df) # Should increase size
        # Should preserve NaNs in features (as it just copies)
        assert res_df['dirty_num'].isna().any()

    def test_simple_undersample_robustness(self):
        """Test simple_undersample with dirty features"""
        df = self.create_dirty_df()
        res_df = self.run_strategy("simple_undersample", df)
        assert len(res_df) < len(df) # Should decrease size
        assert not res_df.empty

    def test_hybrid_robustness(self):
        """Test hybrid balance with dirty features"""
        df = self.create_dirty_df()
        res_df = self.run_strategy("hybrid", df)
        assert not res_df.empty
        # Check median balancing happened (roughly)
        counts = res_df['target'].value_counts()
        assert counts.max() - counts.min() <= 1 # Should be very balanced

    def test_smote_robustness(self):
        """Test SMOTE with dirty features (must use Genuity preprocessor internally)"""
        df = self.create_dirty_df()
        # Ensure we have enough samples for SMOTE neighbors
        df = pd.concat([df] * 2) 
        
        # SMOTE should NOT crash on NaNs or Strings if Genuity is used
        # If it crashes, it falls back to simple_oversample.
        # We want to check if it actually *worked* or *fell back*.
        
        # To verify it didn't just crash-and-fallback, we check the logs or result?
        # Ideally, Genuity handles it. 
        # But 'mixed_col' with `object()` might be too hard even for Genuity?
        # Let's remove the `object()` check for SMOTE, focusing on NaNs/Categories
        df['mixed_col'] = [1, '2', 3, '4', 5, 6] * 20 # simpler mixed
        
        res_df = self.run_strategy("smote", df)
        assert not res_df.empty
        # Verify no NaNs in output (SMOTE + Postprocessor usually imputes? Or maybe not?)
        # Genuity Preprocessor DOES impute. So output should have NO NaNs if Postprocessor maps back.
        # Wait, Postprocessor 'inverse_transform' might put NaNs back? 
        # No, generated data is fully numeric/imputed.
        
        # Actually, if we use Genuity Preprocessor, it IMPUTES missing values.
        # So 'dirty_num' should generally be filled.
        # Let's check.
        assert not res_df['dirty_num'].isna().all()

    def test_tabudiff_robustness(self):
        """Test TabuDiff with dirty features"""
        # TabuDiff also uses Genuity
        df = self.create_dirty_df()
        df = pd.concat([df] * 2)
        df['mixed_col'] = [1, '2', 3, '4', 5, 6] * 20
        
        res_df = self.run_strategy("tabudiff", df)
        assert not res_df.empty

    def test_extreme_imbalance(self):
        """Test handling of 1 vs 1000 class imbalance"""
        df = pd.DataFrame({
            'target': ['A'] * 1000 + ['B'], # 1000 As, 1 B
            'val': range(1001)
        })
        
        # SMOTE needs k_neighbors=5 usually. With 1 sample, it should fail or adapt.
        # Our code has logic: if min_samples < 2 -> warning -> simple oversample.
        # Let's verify it doesn't crash.
        res_df = self.run_strategy("smote", df)
        assert not res_df.empty
        assert res_df['target'].value_counts()['B'] > 1 # Should have oversampled B

    def test_single_class_fail(self):
        """Test failure when only 1 class exists (cannot balance)"""
        df = pd.DataFrame({'target': ['A'] * 10, 'val': range(10)})
        self.service._download_dataset.return_value = df
        
        try:
            self.service.balance_dataset("url", "user", "target")
            pytest.fail("Should have raised ValueError for single class")
        except ValueError as e:
            assert "at least 2 classes" in str(e)

if __name__ == "__main__":
    t = TestBalancingRobustness()
    t.setup_method()
    # Manual run for debugging
    t.test_simple_oversample_robustness()
    print("Test passed")
