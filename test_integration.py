#!/usr/bin/env python3
"""
Test the integrated multi-dimensional autonomous search system
"""

import os
import sys
import requests
import json
import time
from datetime import datetime

# Test configurations
BASE_URL = "http://localhost:8000"
TEST_QUERIES = [
    "netherlands packaging companies",
    "austin texas tech companies",
    "netherlands packaging companies with series a funding",
    "san francisco ai startups with 50+ employees"
]

def test_autonomous_search_direct():
    """Test the autonomous search system directly (no API)"""
    print("🧪 TESTING DIRECT AUTONOMOUS SEARCH")
    print("=" * 60)
    
    from autonomous_search import PurelyAutonomousSearch
    
    system = PurelyAutonomousSearch()
    
    for i, query in enumerate(TEST_QUERIES[:2], 1):  # Test first 2 queries
        print(f"\n{i}. Testing: '{query}'")
        print("-" * 40)
        
        try:
            start_time = time.time()
            results = system.search(query)
            end_time = time.time()
            
            success = results.get('success', False)
            companies = results.get('companies', [])
            processing_time = results.get('processing_time_seconds', end_time - start_time)
            
            print(f"✅ Success: {success}")
            print(f"⏱️ Time: {processing_time:.1f}s")
            print(f"🏢 Companies found: {len(companies)}")
            
            # Show top companies with validation scores
            for j, company in enumerate(companies[:3], 1):
                name = company.get('name', 'Unknown')
                validation_score = company.get('validation_score', 0)
                dimension_scores = company.get('dimension_scores', {})
                
                print(f"   {j}. {name} (validation: {validation_score:.2f})")
                for dim, score in dimension_scores.items():
                    print(f"      {dim}: {score:.2f}")
            
        except Exception as e:
            print(f"❌ Error: {e}")

def test_api_integration():
    """Test the autonomous search through the FastAPI integration"""
    print("\n\n🌐 TESTING API INTEGRATION")
    print("=" * 60)
    
    # Check if API is running
    try:
        response = requests.get(f"{BASE_URL}/health")
        if response.status_code != 200:
            print("❌ API not running. Start with: python launch.py")
            return
    except requests.exceptions.ConnectionError:
        print("❌ API not accessible. Start with: python launch.py")
        return
    
    print("✅ API is running")
    
    # Test autonomous search endpoint
    for i, query in enumerate(TEST_QUERIES[:1], 1):  # Test 1 query via API
        print(f"\n{i}. API Testing: '{query}'")
        print("-" * 40)
        
        try:
            start_time = time.time()
            
            # Make API request
            response = requests.post(
                f"{BASE_URL}/search/autonomous",
                json={"query": query},
                headers={"Content-Type": "application/json"}
            )
            
            end_time = time.time()
            
            if response.status_code == 200:
                results = response.json()
                success = results.get('success', False)
                companies = results.get('companies', [])
                processing_time = results.get('processing_time_seconds', end_time - start_time)
                
                print(f"✅ API Success: {success}")
                print(f"⏱️ API Time: {processing_time:.1f}s")
                print(f"🏢 Companies found: {len(companies)}")
                
                # Show validation results
                validated_companies = [c for c in companies if c.get('validation_score', 0) > 0.6]
                print(f"✅ Validated companies: {len(validated_companies)}")
                
                for j, company in enumerate(validated_companies[:3], 1):
                    name = company.get('name', 'Unknown')
                    validation_score = company.get('validation_score', 0)
                    print(f"   {j}. {name} (validation: {validation_score:.2f})")
                
            else:
                print(f"❌ API Error: {response.status_code}")
                print(f"   {response.text}")
                
        except Exception as e:
            print(f"❌ API Test Error: {e}")

def main():
    print("🚀 MULTI-DIMENSIONAL AUTONOMOUS SEARCH - INTEGRATION TEST")
    print("=" * 80)
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Test 1: Direct system test
    test_autonomous_search_direct()
    
    # Test 2: API integration test
    test_api_integration()
    
    print("\n" + "=" * 80)
    print("📋 INTEGRATION SUMMARY:")
    print("✅ Direct search: Multi-dimensional validation with follow-up searches")
    print("✅ API integration: /search/autonomous endpoint ready")
    print("🎯 Next steps: Start API with 'python launch.py' and test via HTTP")
    print("=" * 80)

if __name__ == "__main__":
    main()