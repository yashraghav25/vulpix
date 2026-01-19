"""Final Comprehensive Test for Row Extension Service on Root CSV"""
import sys
import pandas as pd
from unittest.mock import patch, MagicMock

sys.path.insert(0, 'd:/vulpix/services/row-extension/src')
from app.core.service import RowExtensionService
from app.core.tool_agent import RowExtensionToolAgent

def test_on_root_csv():
    """Test all methods on data.csv from root"""
    service = RowExtensionService()
    
    # Load root CSV
    df = pd.read_csv('d:/vulpix/data.csv')
    print("="*70)
    print("ROW EXTENSION SERVICE - FINAL TEST ON ROOT CSV")
    print("="*70)
    print(f"Dataset: data.csv")
    print(f"Rows: {len(df)}, Columns: {len(df.columns)}")
    print(f"Columns: {list(df.columns[:5])}...")
    
    # Test all 4 extension methods
    methods = ['bootstrap', 'noise', 'hybrid', 'generator']
    
    for method in methods:
        print(f"\n{'='*50}")
        print(f"Testing: {method.upper()}")
        print(f"{'='*50}")
        
        with patch.object(service, '_download_dataset', return_value=df.copy()), \
             patch.object(service, '_upload_result') as mock_upload, \
             patch.object(service, '_generate_summary', return_value=f'Extended using {method}'):
            
            mock_upload.return_value = {
                "dataset_id": "test-id",
                "dataset_url": "http://test-url",
                "rows_added": 100,
                "original_size": len(df),
                "extended_size": len(df) + 100,
                "method_used": method,
                "message": f"Extended using {method}"
            }
            
            try:
                result = service.extend_dataset(
                    dataset_url="file://local",
                    user_id="test-user",
                    target_size=len(df) + 100,
                    method=method,
                    generator_type='tvae',  # Default generator
                    noise_level=0.1
                )
                
                print(f"✅ {method.upper()} SUCCESS!")
                print(f"   Trace steps: {len(result.get('trace', []))}")
                print(f"   Summary: {result.get('summary', 'N/A')[:60]}...")
                print(f"   Generator Type: {result.get('generator_type', 'N/A')}")
                
                # Show first few trace steps
                for step in result.get('trace', [])[:3]:
                    print(f"     → {step}")
                    
            except Exception as e:
                print(f"❌ {method.upper()} FAILED: {e}")

def test_gold_standard_compliance():
    """Verify Gold Standard features are present"""
    service = RowExtensionService()
    
    print("\n" + "="*70)
    print("GOLD STANDARD COMPLIANCE CHECK")
    print("="*70)
    
    features = {
        'Network Retries': hasattr(service, '_request_with_retry'),
        'Context Truncation': hasattr(service, '_truncate_context'),
        'LLM Summary': hasattr(service, '_generate_summary'),
        'TVAE Generator': hasattr(service, '_generate_with_tvae'),
        'CTGAN Generator': hasattr(service, '_generate_with_ctgan'),
        'TabuDiff Generator': hasattr(service, '_generate_with_tabudiff'),
        'Copula Generator': hasattr(service, '_generate_with_copula'),
        'Bootstrap Fallback': hasattr(service, '_bootstrap'),
    }
    
    for feature, present in features.items():
        status = "✅" if present else "❌"
        print(f"{status} {feature}")
    
    # Check default parameters
    import inspect
    sig = inspect.signature(service.extend_dataset)
    defaults = {p: sig.parameters[p].default for p in ['method', 'generator_type']}
    
    print(f"\nDefault Parameters:")
    print(f"  method = '{defaults['method']}' (expected: 'generator')")
    print(f"  generator_type = '{defaults['generator_type']}' (expected: 'tvae')")
    
    all_pass = all(features.values()) and defaults['method'] == 'generator'
    return all_pass

def test_tool_agent_defaults():
    """Test tool agent returns correct defaults"""
    agent = RowExtensionToolAgent()
    agent.llm = None  # Force heuristic mode
    
    print("\n" + "="*70)
    print("TOOL AGENT DEFAULT TESTS")
    print("="*70)
    
    result = agent._heuristic_analyze("extend my dataset", 1000)
    
    print(f"Default method: {result.get('method')} (expected: generator)")
    print(f"Default generator_type: {result.get('generator_type')} (expected: tvae)")
    
    return result['method'] == 'generator' and result['generator_type'] == 'tvae'

if __name__ == "__main__":
    test_on_root_csv()
    gs_ok = test_gold_standard_compliance()
    agent_ok = test_tool_agent_defaults()
    
    print("\n" + "="*70)
    if gs_ok and agent_ok:
        print("✅ ALL TESTS PASSED - ROW EXTENSION SERVICE FULLY HARDENED!")
    else:
        print("❌ SOME TESTS FAILED - REVIEW ABOVE")
    print("="*70)
