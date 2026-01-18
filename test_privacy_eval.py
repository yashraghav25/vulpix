"""Test Privacy Evaluator Service on REAL local CSV files"""
import sys
import pandas as pd
from unittest.mock import patch

sys.path.insert(0, 'd:/vulpix/services/privacy-evaluator/src')
from app.core.service import PrivacyEvaluatorService

def test_privacy_eval(real_csv: str, synthetic_csv: str):
    """Test privacy evaluation between two CSVs"""
    service = PrivacyEvaluatorService()
    
    real_df = pd.read_csv(real_csv)
    synthetic_df = pd.read_csv(synthetic_csv)
    
    print(f"\n{'='*60}")
    print(f"Real: {real_csv.split('/')[-1]} ({len(real_df)} rows)")
    print(f"Synthetic: {synthetic_csv.split('/')[-1]} ({len(synthetic_df)} rows)")
    print('='*60)
    
    # Mock only network download, use real data
    with patch.object(service, '_download_dataset') as mock_download, \
         patch.object(service, '_generate_summary', return_value='Test Summary'):
        
        # Return real then synthetic dataframes
        mock_download.side_effect = [real_df, synthetic_df]
        
        try:
            result = service.evaluate_privacy(
                real_dataset_url="file://real",
                synthetic_dataset_url="file://synthetic"
            )
            
            print(f"\n✅ SUCCESS!")
            print(f"   Privacy Score: {result['privacy_score']}")
            print(f"   Risk Level: {result['risk_level']}")
            print(f"   Recommendation: {result['recommendation']}")
            print(f"\n   Metrics:")
            for k, v in result.get('metrics', {}).items():
                print(f"     - {k}: {v:.4f}")
            print(f"\n   Trace:")
            for step in result.get('trace', []):
                print(f"     - {step}")
            
            return result
            
        except Exception as e:
            print(f"\n❌ FAILED: {e}")
            import traceback
            traceback.print_exc()
            return None

if __name__ == "__main__":
    # Test: Use wine_quality as "real" and data.csv as "synthetic" (just for testing)
    # In real scenario, synthetic would be generated from real
    
    test_privacy_eval(
        "d:/vulpix/wine_quality_merged.csv",
        "d:/vulpix/data.csv"  # Different dataset (should show HIGH privacy protection)
    )
    
    # Test: Compare same dataset to itself (should show HIGH risk - identical)
    test_privacy_eval(
        "d:/vulpix/data.csv",
        "d:/vulpix/data.csv"
    )
    
    print("\n" + "="*60)
    print("PRIVACY EVALUATOR TEST COMPLETE!")
    print("="*60)
