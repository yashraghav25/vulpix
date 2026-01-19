"""Test all balancing service functions with different CSV types and parameters"""
import pandas as pd
import numpy as np
import sys
import os

# Add service path
sys.path.insert(0, r'd:\vulpix\services\balancing\src')

from app.core.service import BalancingService

# Mock the upload to avoid needing Data Service running
import unittest
from unittest.mock import patch, MagicMock


class TestBalancingService(unittest.TestCase):
    """Test balancing functions with different CSV types"""
    
    def setUp(self):
        self.service = BalancingService()
    
    # ==========================================================================
    # Test Data Generators
    # ==========================================================================
    
    def create_binary_balanced(self) -> pd.DataFrame:
        """CSV Type 1: Binary classification, balanced"""
        return pd.DataFrame({
            'feature1': np.random.randn(100),
            'feature2': np.random.randn(100),
            'target': ['A'] * 50 + ['B'] * 50
        })
    
    def create_binary_imbalanced(self) -> pd.DataFrame:
        """CSV Type 2: Binary classification, highly imbalanced (90/10)"""
        return pd.DataFrame({
            'feature1': np.random.randn(100),
            'feature2': np.random.randn(100),
            'target': ['majority'] * 90 + ['minority'] * 10
        })
    
    def create_multiclass_imbalanced(self) -> pd.DataFrame:
        """CSV Type 3: Multi-class (4 classes), imbalanced"""
        return pd.DataFrame({
            'feature1': np.random.randn(100),
            'feature2': np.random.randn(100),
            'target': ['A'] * 50 + ['B'] * 30 + ['C'] * 15 + ['D'] * 5
        })
    
    def create_numeric_target(self) -> pd.DataFrame:
        """CSV Type 4: Numeric categorical target (0, 1, 2)"""
        return pd.DataFrame({
            'feature1': np.random.randn(100),
            'feature2': np.random.randn(100),
            'target': [0] * 60 + [1] * 30 + [2] * 10
        })
    
    def create_mixed_features(self) -> pd.DataFrame:
        """CSV Type 5: Mixed numeric and categorical features"""
        return pd.DataFrame({
            'numeric1': np.random.randn(100),
            'numeric2': np.random.uniform(0, 100, 100),
            'category1': np.random.choice(['low', 'medium', 'high'], 100),
            'category2': np.random.choice(['type_a', 'type_b'], 100),
            'target': ['positive'] * 70 + ['negative'] * 30
        })
    
    def create_extreme_imbalance(self) -> pd.DataFrame:
        """CSV Type 6: Extreme imbalance (98/2)"""
        return pd.DataFrame({
            'feature1': np.random.randn(100),
            'target': ['common'] * 98 + ['rare'] * 2
        })
    
    def create_many_classes(self) -> pd.DataFrame:
        """CSV Type 7: Many classes (10 classes)"""
        classes = [f'class_{i}' for i in range(10)]
        counts = [30, 20, 15, 10, 8, 6, 5, 3, 2, 1]  # 100 total
        targets = []
        for cls, cnt in zip(classes, counts):
            targets.extend([cls] * cnt)
        return pd.DataFrame({
            'feature1': np.random.randn(100),
            'feature2': np.random.randn(100),
            'target': targets
        })
    
    # ==========================================================================
    # Tests for _simple_oversample
    # ==========================================================================
    
    def test_simple_oversample_binary_imbalanced(self):
        """Test simple oversample on binary imbalanced data"""
        df = self.create_binary_imbalanced()
        result = self.service._simple_oversample(df, 'target', 90)
        
        # Should have 180 rows (90 majority + 90 minority after oversample)
        self.assertEqual(len(result), 180)
        # Check balance
        counts = result['target'].value_counts()
        self.assertEqual(counts['majority'], 90)
        self.assertEqual(counts['minority'], 90)
        print("✅ _simple_oversample: binary imbalanced - PASSED")
    
    def test_simple_oversample_multiclass(self):
        """Test simple oversample on multiclass data"""
        df = self.create_multiclass_imbalanced()
        result = self.service._simple_oversample(df, 'target', 50)
        
        # All classes should have 50 samples
        counts = result['target'].value_counts()
        for cls in ['A', 'B', 'C', 'D']:
            self.assertEqual(counts[cls], 50)
        print("✅ _simple_oversample: multiclass - PASSED")
    
    def test_simple_oversample_extreme(self):
        """Test simple oversample with extreme imbalance"""
        df = self.create_extreme_imbalance()
        result = self.service._simple_oversample(df, 'target', 98)
        
        counts = result['target'].value_counts()
        self.assertEqual(counts['common'], 98)
        self.assertEqual(counts['rare'], 98)
        print("✅ _simple_oversample: extreme imbalance - PASSED")
    
    # ==========================================================================
    # Tests for _simple_undersample
    # ==========================================================================
    
    def test_simple_undersample_binary(self):
        """Test simple undersample on binary data"""
        df = self.create_binary_imbalanced()
        result = self.service._simple_undersample(df, 'target')
        
        # Should have 20 rows (10 + 10)
        self.assertEqual(len(result), 20)
        counts = result['target'].value_counts()
        self.assertEqual(counts['majority'], 10)
        self.assertEqual(counts['minority'], 10)
        print("✅ _simple_undersample: binary - PASSED")
    
    def test_simple_undersample_multiclass(self):
        """Test simple undersample on multiclass data"""
        df = self.create_multiclass_imbalanced()
        result = self.service._simple_undersample(df, 'target')
        
        # All classes should have 5 samples (min)
        counts = result['target'].value_counts()
        for cls in ['A', 'B', 'C', 'D']:
            self.assertEqual(counts[cls], 5)
        print("✅ _simple_undersample: multiclass - PASSED")
    
    # ==========================================================================
    # Tests for _hybrid_balance
    # ==========================================================================
    
    def test_hybrid_balance_binary(self):
        """Test hybrid balance on binary data"""
        df = self.create_binary_imbalanced()
        result = self.service._hybrid_balance(df, 'target')
        
        # Should be around median (50)
        counts = result['target'].value_counts()
        # Both classes should have same count (median)
        self.assertEqual(counts['majority'], counts['minority'])
        print("✅ _hybrid_balance: binary - PASSED")
    
    def test_hybrid_balance_multiclass(self):
        """Test hybrid balance on multiclass data"""
        df = self.create_multiclass_imbalanced()
        result = self.service._hybrid_balance(df, 'target')
        
        counts = result['target'].value_counts()
        # All classes should have same median count
        unique_counts = counts.unique()
        self.assertEqual(len(unique_counts), 1)  # All same
        print("✅ _hybrid_balance: multiclass - PASSED")
    
    # ==========================================================================
    # Tests for _smote_balance
    # ==========================================================================
    
    def test_smote_numeric_features(self):
        """Test SMOTE on purely numeric features"""
        df = self.create_binary_imbalanced()
        result = self.service._smote_balance(df, 'target', 90)
        
        # Should have balanced classes
        counts = result['target'].value_counts()
        self.assertEqual(counts['majority'], counts['minority'])
        print("✅ _smote_balance: numeric features - PASSED")
    
    def test_smote_mixed_features(self):
        """Test SMOTE on mixed features (encodes categoricals)"""
        df = self.create_mixed_features()
        result = self.service._smote_balance(df, 'target', 70)
        
        # Should work with mixed features
        self.assertGreater(len(result), 0)
        print("✅ _smote_balance: mixed features - PASSED")
    
    def test_smote_extreme_imbalance_fallback(self):
        """Test SMOTE falls back when too few samples"""
        df = self.create_extreme_imbalance()
        result = self.service._smote_balance(df, 'target', 98)
        
        # Should fallback to simple oversample but still produce balanced result
        counts = result['target'].value_counts()
        self.assertEqual(counts['common'], counts['rare'])
        print("✅ _smote_balance: fallback for extreme imbalance - PASSED")
    
    # ==========================================================================
    # Tests for numeric target
    # ==========================================================================
    
    def test_oversample_numeric_target(self):
        """Test with numeric (int) target"""
        df = self.create_numeric_target()
        result = self.service._simple_oversample(df, 'target', 60)
        
        counts = result['target'].value_counts()
        self.assertEqual(counts[0], 60)
        self.assertEqual(counts[1], 60)
        self.assertEqual(counts[2], 60)
        print("✅ _simple_oversample: numeric target - PASSED")
    
    # ==========================================================================
    # Tests for many classes
    # ==========================================================================
    
    def test_oversample_many_classes(self):
        """Test with 10 classes"""
        df = self.create_many_classes()
        max_count = df['target'].value_counts().max()
        result = self.service._simple_oversample(df, 'target', max_count)
        
        counts = result['target'].value_counts()
        # All 10 classes should have same count
        self.assertEqual(len(counts.unique()), 1)
        print("✅ _simple_oversample: many classes (10) - PASSED")


def run_all_tests():
    """Run all tests and print summary"""
    print("=" * 60)
    print("BALANCING SERVICE FUNCTION TESTS")
    print("=" * 60)
    print()
    
    # Create test suite
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestBalancingService)
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    print()
    print("=" * 60)
    print(f"SUMMARY: {result.testsRun} tests run")
    print(f"  ✅ Passed: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"  ❌ Failed: {len(result.failures)}")
    print(f"  💥 Errors: {len(result.errors)}")
    print("=" * 60)
    
    return result


if __name__ == "__main__":
    run_all_tests()
