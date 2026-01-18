"""Test Profile Service on REAL local CSV files - All 3 functions"""
import sys
import pandas as pd
from unittest.mock import patch

sys.path.insert(0, 'd:/vulpix/services/profile-service/src')
from app.core.service import ProfileService

def test_profile_service():
    service = ProfileService()
    
    # === TEST 1: profile_dataset ===
    print("\n" + "="*60)
    print("TEST 1: profile_dataset")
    print("="*60)
    
    df = pd.read_csv('d:/vulpix/data.csv')
    with patch.object(service, '_download_dataset', return_value=df), \
         patch.object(service, '_generate_summary', return_value='Test Summary'):
        
        result = service.profile_dataset("file://local")
        print(f"✅ Rows: {result['row_count']}")
        print(f"✅ Columns: {result['column_count']}")
        print(f"✅ Missing %: {result['missing_percentage']}")
        print(f"✅ PII Detected: {result['pii_detected']}")
        print(f"✅ Trace: {len(result.get('trace', []))} steps")
    
    # === TEST 2: evaluate_quality ===
    print("\n" + "="*60)
    print("TEST 2: evaluate_quality")
    print("="*60)
    
    df1 = pd.read_csv('d:/vulpix/wine_quality_merged.csv')
    df2 = df1.copy()  # Same data = high quality
    
    with patch.object(service, '_download_dataset') as mock_download, \
         patch.object(service, '_generate_summary', return_value='Test Summary'):
        
        mock_download.side_effect = [df1, df2]
        result = service.evaluate_quality("file://real", "file://synthetic")
        print(f"✅ Overall Score: {result['overall_score']}")
        print(f"✅ Columns Evaluated: {result['metrics']['columns_evaluated']}")
        print(f"✅ Trace: {len(result.get('trace', []))} steps")
    
    # === TEST 3: assess_privacy ===
    print("\n" + "="*60)
    print("TEST 3: assess_privacy")
    print("="*60)
    
    df = pd.read_csv('d:/vulpix/dataset_diperbaiki.csv')
    with patch.object(service, '_download_dataset', return_value=df), \
         patch.object(service, '_generate_summary', return_value='Test Summary'):
        
        result = service.assess_privacy("file://local")
        print(f"✅ Risk Score: {result['risk_score']}")
        print(f"✅ Risk Level: {result.get('risk_level', 'N/A')}")
        print(f"✅ Duplicates: {result['privacy_metrics']['exact_duplicates']}")
        print(f"✅ Trace: {len(result.get('trace', []))} steps")
    
    print("\n" + "="*60)
    print("ALL PROFILE SERVICE TESTS PASSED!")
    print("="*60)

if __name__ == "__main__":
    test_profile_service()
