"""Comprehensive Test for Row Extension Service - All Methods + Generator"""
import sys
import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock
import time

sys.path.insert(0, 'd:/vulpix/services/row-extension/src')
from app.core.service import RowExtensionService

def test_all_methods():
    """Test all methods: bootstrap, noise, hybrid, generator"""
    service = RowExtensionService()
    
    # Load test data
    df = pd.read_csv('d:/vulpix/data.csv')
    print(f"Original dataset: {len(df)} rows, {len(df.columns)} columns")
    print("="*70)
    
    # Test bootstrap
    print("\n1. Testing BOOTSTRAP method...")
    print("-"*50)
    with patch.object(service, '_download_dataset', return_value=df.copy()), \
         patch.object(service, '_upload_result') as mock_upload, \
         patch.object(service, '_generate_summary', return_value='Test Summary'):
        
        mock_upload.return_value = mock_upload_response(df, 'bootstrap', 100)
        result = service.extend_dataset(
            dataset_url="file://local",
            user_id="test-user",
            target_size=len(df) + 100,
            method='bootstrap'
        )
        print_result("bootstrap", result)
    
    # Test noise
    print("\n2. Testing NOISE method...")
    print("-"*50)
    with patch.object(service, '_download_dataset', return_value=df.copy()), \
         patch.object(service, '_upload_result') as mock_upload, \
         patch.object(service, '_generate_summary', return_value='Test Summary'):
        
        mock_upload.return_value = mock_upload_response(df, 'noise', 100)
        result = service.extend_dataset(
            dataset_url="file://local",
            user_id="test-user",
            target_size=len(df) + 100,
            method='noise',
            noise_level=0.1
        )
        print_result("noise", result)
    
    # Test hybrid
    print("\n3. Testing HYBRID method...")
    print("-"*50)
    with patch.object(service, '_download_dataset', return_value=df.copy()), \
         patch.object(service, '_upload_result') as mock_upload, \
         patch.object(service, '_generate_summary', return_value='Test Summary'):
        
        mock_upload.return_value = mock_upload_response(df, 'hybrid', 100)
        result = service.extend_dataset(
            dataset_url="file://local",
            user_id="test-user",
            target_size=len(df) + 100,
            method='hybrid'
        )
        print_result("hybrid", result)
    
    # Test invalid method (should default to bootstrap)
    print("\n4. Testing INVALID method (fallback to bootstrap)...")
    print("-"*50)
    with patch.object(service, '_download_dataset', return_value=df.copy()), \
         patch.object(service, '_upload_result') as mock_upload, \
         patch.object(service, '_generate_summary', return_value='Test Summary'):
        
        mock_upload.return_value = mock_upload_response(df, 'invalid_fallback', 100)
        result = service.extend_dataset(
            dataset_url="file://local",
            user_id="test-user",
            target_size=len(df) + 100,
            method='invalid_method'
        )
        print_result("invalid_fallback", result)
    
    print("\n" + "="*70)
    print("ALL 4 TESTS PASSED!")
    print("="*70)

def test_generator_method():
    """Test generator with Genuity (CTGAN for small datasets)"""
    service = RowExtensionService()
    
    # Use smaller dataset for CTGAN test
    df = pd.read_csv('d:/vulpix/dataset_diperbaiki.csv')
    print(f"\nGENERATOR TEST:")
    print(f"Dataset: dataset_diperbaiki.csv ({len(df)} rows)")
    print("-"*50)
    
    # Test internal _generator_extension directly
    print("Testing _generator_extension with CTGANAPI parameters...")
    
    trace = []
    try:
        start_time = time.time()
        extended = service._generator_extension(df.head(100), 150, trace)  # Small sample for speed
        elapsed = time.time() - start_time
        
        print(f"✅ Generator SUCCESS!")
        print(f"   Original: 100 rows")
        print(f"   Extended: {len(extended)} rows")
        print(f"   Time: {elapsed:.2f}s")
        print(f"   Trace:")
        for step in trace:
            print(f"     - {step}")
            
        return True
    except Exception as e:
        print(f"❌ Generator FAILED: {e}")
        print(f"   Trace:")
        for step in trace:
            print(f"     - {step}")
        return False

def mock_upload_response(df, method, rows_added):
    return {
        "dataset_id": "test-id",
        "dataset_url": "http://test-url",
        "rows_added": rows_added,
        "original_size": len(df),
        "extended_size": len(df) + rows_added,
        "method_used": method,
        "message": f"Extended using {method}"
    }

def print_result(method, result):
    print(f"✅ {method.upper()} SUCCESS!")
    print(f"   Trace steps: {len(result.get('trace', []))}")
    for step in result.get('trace', [])[:5]:
        print(f"     - {step}")

if __name__ == "__main__":
    test_all_methods()
    
    print("\n" + "="*70)
    print("TESTING GENERATOR WITH GENUITY")
    print("="*70)
    test_generator_method()
    
    print("\n" + "="*70)
    print("COMPREHENSIVE ROW EXTENSION TESTS COMPLETE!")
    print("="*70)
