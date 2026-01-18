"""Test Outlier Detection Service on REAL local CSV files"""
import sys
import pandas as pd
from unittest.mock import patch

sys.path.insert(0, 'd:/vulpix/services/outlier-detector/src')
from app.core.service import OutlierService

def test_on_csv(csv_path: str, method: str = "iqr"):
    """Test outlier detection on a real CSV file"""
    service = OutlierService()
    
    # Load real CSV
    df = pd.read_csv(csv_path)
    print(f"\n{'='*60}")
    print(f"Testing: {csv_path.split('/')[-1]}")
    print(f"Rows: {len(df)}, Columns: {len(df.columns)}")
    print(f"Method: {method}")
    print('='*60)
    
    # Mock only network calls, use real data
    # Need to mock _upload_result since it calls _request_with_retry internally
    with patch.object(service, '_download_dataset', return_value=df), \
         patch.object(service, '_upload_result') as mock_upload, \
         patch.object(service, '_generate_summary', return_value='Test Summary'):
        
        # Mock upload response to return proper dict
        mock_upload.return_value = {
            "dataset_id": "test-id",
            "dataset_url": "http://test-url",
            "outlier_count": 0,
            "total_rows": len(df),
            "outlier_percentage": 0,
            "outliers_by_column": {},
            "action_taken": "test",
            "message": "test"
        }
        
        try:
            result = service.detect_outliers(
                dataset_url="file://local",
                user_id="test-user",
                method=method,
                action="flag"
            )
            
            print(f"\n✅ SUCCESS!")
            print(f"   Outliers Found: {result.get('outlier_count', 'N/A')}")
            print(f"   Percentage: {result.get('outlier_percentage', 'N/A')}%")
            print(f"   Method Used: {method}")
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
    # Test on all CSVs in root
    csvs = [
        ("d:/vulpix/data.csv", "iqr"),
        ("d:/vulpix/wine_quality_merged.csv", "zscore"),
        ("d:/vulpix/dataset_diperbaiki.csv", "iqr"),
    ]
    
    results = []
    for csv_path, method in csvs:
        result = test_on_csv(csv_path, method)
        if result:
            results.append((csv_path.split('/')[-1], result.get('outlier_count', 0), result.get('outlier_percentage', 0)))
    
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    for name, count, pct in results:
        print(f"  {name}: {count} outliers ({pct}%)")
    print("="*60)
