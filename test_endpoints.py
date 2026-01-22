"""
Endpoint Availability Test Script
Tests all Orchestrator service endpoints to verify they are accessible
"""

import requests
import json
from typing import Dict, Any

# Service URLs (matching orchestrator configuration)
SERVICES = {
    "balancing": "http://localhost:8005/v1",
    "column-llm-adder": "http://localhost:8006/v1",
    "generator": "http://localhost:8003/v1",
    "imputer": "http://localhost:8007/v1",
    "modeling": "http://localhost:8011/v1",
    "outlier-detector": "http://localhost:8008/v1",
    "privacy-evaluator": "http://localhost:8013/v1",
    "profile-service": "http://localhost:8002/v1",
    "row-extension": "http://localhost:8012/v1",
    "visualization-service": "http://localhost:8010/v1",
}

def test_health_endpoints():
    """Test health endpoints for all services"""
    print("=" * 80)
    print("TESTING HEALTH ENDPOINTS")
    print("=" * 80)
    
    results = {}
    for service_name, base_url in SERVICES.items():
        try:
            response = requests.get(f"{base_url}/health", timeout=5)
            status = "✅ HEALTHY" if response.status_code == 200 else f"❌ Status {response.status_code}"
            results[service_name] = {
                "status": status,
                "response": response.json() if response.status_code == 200 else None
            }
            print(f"{service_name:25} {status}")
        except requests.exceptions.ConnectionError:
            results[service_name] = {"status": "❌ NOT RUNNING", "response": None}
            print(f"{service_name:25} ❌ NOT RUNNING (Connection refused)")
        except requests.exceptions.Timeout:
            results[service_name] = {"status": "❌ TIMEOUT", "response": None}
            print(f"{service_name:25} ❌ TIMEOUT")
        except Exception as e:
            results[service_name] = {"status": f"❌ ERROR: {e}", "response": None}
            print(f"{service_name:25} ❌ ERROR: {e}")
    
    print()
    return results

def test_endpoint_schemas():
    """Test endpoint schema validation (OPTIONS/HEAD requests)"""
    print("=" * 80)
    print("TESTING ENDPOINT AVAILABILITY")
    print("=" * 80)
    
    endpoints = {
        "Balancing": ("http://localhost:8005/v1/balance", "POST"),
        "Column Adder": ("http://localhost:8006/v1/add-column", "POST"),
        "Generator Train": ("http://localhost:8003/v1/train", "POST"),
        "Generator Sample": ("http://localhost:8003/v1/sample", "POST"),
        "Generator Status": ("http://localhost:8003/v1/generators/{id}", "GET"),
        "Imputer": ("http://localhost:8007/v1/impute", "POST"),
        "Modeling Train": ("http://localhost:8011/v1/train", "POST"),
        "Modeling Predict": ("http://localhost:8011/v1/predict", "POST"),
        "Outlier Detection": ("http://localhost:8008/v1/detect", "POST"),
        "Privacy Evaluator": ("http://localhost:8013/v1/evaluate", "POST"),
        "Profile Dataset": ("http://localhost:8002/v1/profile", "POST"),
        "Profile Evaluate": ("http://localhost:8002/v1/evaluate", "POST"),
        "Row Extension": ("http://localhost:8012/v1/extend", "POST"),
        "Visualization": ("http://localhost:8010/v1/visualize", "POST"),
    }
    
    results = {}
    for name, (url, method) in endpoints.items():
        # For GET endpoints with path params, just check the base
        test_url = url.replace("{id}", "test-id") if "{id}" in url else url
        
        try:
            # Try OPTIONS request to see if endpoint exists
            response = requests.options(test_url, timeout=2)
            if response.status_code in [200, 204, 405]:  # 405 means method not allowed but endpoint exists
                results[name] = "✅ AVAILABLE"
                print(f"{name:25} ✅ AVAILABLE")
            else:
                results[name] = f"⚠️  Status {response.status_code}"
                print(f"{name:25} ⚠️  Status {response.status_code}")
        except requests.exceptions.ConnectionError:
            results[name] = "❌ SERVICE DOWN"
            print(f"{name:25} ❌ SERVICE DOWN")
        except requests.exceptions.Timeout:
            results[name] = "❌ TIMEOUT"
            print(f"{name:25} ❌ TIMEOUT")
        except Exception as e:
            results[name] = f"❌ ERROR"
            print(f"{name:25} ❌ ERROR: {str(e)[:30]}")
    
    print()
    return results

def test_schema_validation():
    """Test that endpoints reject invalid requests properly (schema validation)"""
    print("=" * 80)
    print("TESTING SCHEMA VALIDATION")
    print("=" * 80)
    print("(Testing that services properly validate request schemas)")
    print()
    
    # Test with empty payload - should get 422 Unprocessable Entity
    test_cases = [
        ("Balancing", "http://localhost:8005/v1/balance", {}),
        ("Imputer", "http://localhost:8007/v1/impute", {}),
        ("Visualization", "http://localhost:8010/v1/visualize", {}),
    ]
    
    results = {}
    for name, url, payload in test_cases:
        try:
            response = requests.post(url, json=payload, timeout=5)
            # 422 = proper validation, 400 = also acceptable, 500 = bad
            if response.status_code == 422:
                results[name] = "✅ VALIDATES (422)"
                print(f"{name:25} ✅ VALIDATES - Rejects invalid requests (422)")
            elif response.status_code == 400:
                results[name] = "✅ VALIDATES (400)"
                print(f"{name:25} ✅ VALIDATES - Rejects invalid requests (400)")
            elif response.status_code == 500:
                results[name] = "❌ CRASHES ON INVALID"
                print(f"{name:25} ❌ CRASHES - Returns 500 on invalid request")
            else:
                results[name] = f"⚠️  Status {response.status_code}"
                print(f"{name:25} ⚠️  Unexpected status {response.status_code}")
        except requests.exceptions.ConnectionError:
            results[name] = "❌ SERVICE DOWN"
            print(f"{name:25} ❌ SERVICE DOWN")
        except Exception as e:
            results[name] = "❌ ERROR"
            print(f"{name:25} ❌ ERROR: {str(e)[:40]}")
    
    print()
    return results

def main():
    """Run all tests"""
    print("\n" + "="*80)
    print("SERVICE ENDPOINT VERIFICATION TEST")
    print("="*80)
    print()
    
    # Test 1: Health endpoints
    health_results = test_health_endpoints()
    
    # Test 2: Endpoint availability
    endpoint_results = test_endpoint_schemas()
    
    # Test 3: Schema validation
    validation_results = test_schema_validation()
    
    # Summary
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    
    healthy_services = sum(1 for v in health_results.values() if "✅" in v["status"])
    total_services = len(health_results)
    
    available_endpoints = sum(1 for v in endpoint_results.values() if "✅" in v)
    total_endpoints = len(endpoint_results)
    
    print(f"Health Endpoints:    {healthy_services}/{total_services} services healthy")
    print(f"Main Endpoints:      {available_endpoints}/{total_endpoints} endpoints available")
    print()
    
    if healthy_services == total_services and available_endpoints == total_endpoints:
        print("✅ ALL SERVICES AND ENDPOINTS ARE WORKING!")
    else:
        print("⚠️  Some services may not be running. Start them with:")
        print("   - Run orchestrator: python -m services.orchestrator.src.main")
        print("   - Or use docker-compose to start all services")
    
    print("=" * 80)
    print()

if __name__ == "__main__":
    main()
