"""
Test Modeling Service on local CSV files.
Mocks network I/O, tests Genuity preprocessing, and reports accuracy.
"""
import sys
import os
import pandas as pd
from unittest.mock import patch, MagicMock

# Add service path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'services', 'modeling', 'src'))
from app.core.service import ModelingService, MODEL_CACHE

def test_modeling_on_csv(csv_path: str, target_column: str, task_type: str = 'classification'):
    """Test ModelingService.train_model on a local CSV."""
    print(f"\n{'='*60}")
    print(f"Testing: {os.path.basename(csv_path)}")
    print(f"Target: {target_column}, Task: {task_type}")
    print('='*60)
    
    service = ModelingService()
    MODEL_CACHE.clear()
    
    # Load CSV directly instead of downloading
    df = pd.read_csv(csv_path)
    print(f"Loaded {len(df)} rows, {len(df.columns)} columns")
    
    # Mock network calls
    with patch('app.core.service.requests.request') as mock_req, \
         patch('app.core.service.ModelingService._download_dataset', return_value=df), \
         patch('app.core.service.ModelingService._upload_model') as mock_upload, \
         patch('app.core.service.ModelingService._generate_summary', return_value="Test Summary"):
        
        mock_upload.return_value = {"model_id": "test-model-123", "model_url": "http://test/model.pkl"}
        
        try:
            result = service.train_model(
                dataset_url="file://local",
                user_id="test-user",
                target_column=target_column,
                task_type=task_type,
                model_type="xgboost" if task_type == 'classification' else "linear_regression"
            )
            
            print(f"\n✅ SUCCESS!")
            print(f"   Model Type: {result['model_type']}")
            print(f"   Metrics: {result['metrics']}")
            
            # Extract primary metric
            if task_type == 'classification':
                accuracy = result['metrics'].get('accuracy', 0)
                print(f"   **ACCURACY: {accuracy:.4f}**")
            else:
                r2 = result['metrics'].get('r2', 0)
                print(f"   **R2 Score: {r2:.4f}**")
            
            print(f"   Trace Steps: {len(result['trace'])}")
            print(f"   Summary: {result['summary']}")
            
            return result
            
        except Exception as e:
            print(f"\n❌ FAILED: {e}")
            import traceback
            traceback.print_exc()
            return None

if __name__ == "__main__":
    # Test on available CSVs
    
    # 1. wine_quality_merged.csv - has 'quality' as target
    test_modeling_on_csv(
        "d:/vulpix/wine_quality_merged.csv",
        target_column="quality",
        task_type="classification"
    )
    
    # 2. data.csv - Cancer dataset, 'diagnosis' is target (M/B)
    test_modeling_on_csv(
        "d:/vulpix/data.csv",
        target_column="diagnosis",
        task_type="classification"
    )
    
    print("\n" + "="*60)
    print("MODELING SERVICE VERIFICATION COMPLETE")
    print("="*60)
