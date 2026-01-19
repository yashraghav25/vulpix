"""Clean test for data.csv with full output"""
import sys
import pandas as pd
from unittest.mock import patch

sys.path.insert(0, 'd:/vulpix/services/modeling/src')
from app.core.service import ModelingService, MODEL_CACHE

service = ModelingService()
MODEL_CACHE.clear()

df = pd.read_csv('d:/vulpix/data.csv')
print(f"Dataset: data.csv ({len(df)} rows, {len(df.columns)} cols)")
print(f"Target: diagnosis [{df['diagnosis'].unique()}]")
print("-" * 50)

with patch('app.core.service.ModelingService._download_dataset', return_value=df), \
     patch('app.core.service.ModelingService._upload_model', return_value={'model_id': 'test', 'model_url': 'http://test'}), \
     patch('app.core.service.ModelingService._generate_summary', return_value='Test Summary'):
    
    result = service.train_model(
        dataset_url='file://local',
        user_id='test-user',
        target_column='diagnosis',
        task_type='classification',
        model_type='xgboost'
    )
    
    print("RESULT:")
    print(f"  Model Type: {result['model_type']}")
    print(f"  Accuracy:   {result['metrics']['accuracy']:.4f}")
    print(f"  Precision:  {result['metrics']['precision']:.4f}")
    print(f"  Recall:     {result['metrics']['recall']:.4f}")
    print(f"  F1 Score:   {result['metrics']['f1_score']:.4f}")
    print(f"  ROC-AUC:    {result['metrics'].get('roc_auc', 'N/A')}")
    print(f"  CV Mean:    {result['metrics']['cv_mean']:.4f}")
    print("-" * 50)
    print("Trace:")
    for step in result['trace']:
        print(f"  - {step}")
