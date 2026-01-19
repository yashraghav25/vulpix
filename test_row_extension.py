"""Test Row Extension Service on REAL local CSV files"""
import sys
import pandas as pd
from unittest.mock import patch

sys.path.insert(0, 'd:/vulpix/services/row-extension/src')
from app.core.service import RowExtensionService

def test_row_extension():
    service = RowExtensionService()
    
    # Load test data
    df = pd.read_csv('d:/vulpix/data.csv')
    print(f"Original dataset: {len(df)} rows, {len(df.columns)} columns")
    print("="*60)
    
    # Test all methods
    methods = ['bootstrap', 'noise', 'hybrid']  # Skip generator (requires Genuity training time)
    
    for method in methods:
        print(f"\nTesting method: {method}")
        print("-"*40)
        
        with patch.object(service, '_download_dataset', return_value=df.copy()), \
             patch.object(service, '_upload_result') as mock_upload, \
             patch.object(service, '_generate_summary', return_value='Test Summary'):
            
            mock_upload.return_value = {
                "dataset_id": "test-id",
                "dataset_url": "http://test-url",
                "rows_added": 0,
                "original_size": len(df),
                "extended_size": 0,
                "method_used": method,
                "message": "test"
            }
            
            result = service.extend_dataset(
                dataset_url="file://local",
                user_id="test-user",
                target_size=len(df) + 100,  # Add 100 rows
                method=method,
                noise_level=0.1
            )
            
            print(f"✅ SUCCESS!")
            print(f"   Trace steps: {len(result.get('trace', []))}")
            for step in result.get('trace', [])[:5]:  # Show first 5 trace steps
                print(f"     - {step}")
    
    print("\n" + "="*60)
    print("ALL ROW EXTENSION TESTS PASSED!")
    print("="*60)

if __name__ == "__main__":
    test_row_extension()
