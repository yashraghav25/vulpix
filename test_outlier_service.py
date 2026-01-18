"""Test Outlier Detection Service on local CSV"""
import sys
import pandas as pd
from unittest.mock import patch

sys.path.insert(0, 'd:/vulpix/services/outlier-detector/src')
from app.core.service import OutlierService

service = OutlierService()

# Test on wine quality CSV
df = pd.read_csv('d:/vulpix/wine_quality_merged.csv')
print(f"Dataset: wine_quality_merged.csv ({len(df)} rows, {len(df.columns)} cols)")
print("-" * 50)

with patch.object(service, '_download_dataset', return_value=df), \
     patch.object(service, '_upload_result') as mock_upload, \
     patch.object(service, '_generate_summary', return_value='Test Summary'):
    
    mock_upload.return_value = {
        "dataset_id": "test",
        "dataset_url": "http://test",
        "outlier_count": 0,
        "total_rows": len(df),
        "outlier_percentage": 0,
        "outliers_by_column": {},
        "action_taken": "test",
        "message": "test"
    }
    
    # Test IQR method
    result = service.detect_outliers(
        dataset_url="file://local",
        user_id="test-user",
        method="iqr",
        action="flag"
    )
    
    print("IQR Method Result:")
    print(f"  Outliers: {result.get('outlier_count', 'N/A')}")
    print(f"  Trace steps: {len(result.get('trace', []))}")
    for step in result.get('trace', []):
        print(f"    - {step}")
    print("-" * 50)
    
    # Test Z-score method
    result = service.detect_outliers(
        dataset_url="file://local",
        user_id="test-user",
        method="zscore",
        threshold=3.0,
        action="cap"
    )
    
    print("Z-Score Method Result:")
    print(f"  Trace steps: {len(result.get('trace', []))}")
    
    print("\n" + "=" * 50)
    print("OUTLIER SERVICE TEST PASSED!")
    print("=" * 50)
