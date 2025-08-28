#!/usr/bin/env python3
"""
Simple test script to verify Brave API connection
"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()

def test_brave_api():
    """Test direct Brave API connection"""
    
    api_key = os.getenv("BRAVE_API_KEY")
    if not api_key:
        print("❌ No BRAVE_API_KEY found in environment")
        return False
    
    print(f"🔑 Testing API key: {api_key[:10]}...")
    
    # Test web search endpoint
    url = "https://api.search.brave.com/res/v1/web/search"
    headers = {
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "X-Subscription-Token": api_key
    }
    params = {
        "q": "test search",
        "count": 5
    }
    
    try:
        print("🔍 Testing Brave Web Search API...")
        response = requests.get(url, headers=headers, params=params, timeout=10)
        
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            results = data.get("web", {}).get("results", [])
            print(f"✅ API works! Found {len(results)} results")
            
            if results:
                print(f"   First result: {results[0].get('title', 'No title')}")
            
            return True
        
        elif response.status_code == 401:
            print("❌ API key invalid or unauthorized")
            print("   Get a new key at: https://api.search.brave.com/app/keys")
            return False
        
        elif response.status_code == 429:
            print("⚠️  Rate limited - too many requests")
            return False
        
        else:
            print(f"❌ API error: {response.status_code}")
            print(f"Response: {response.text[:200]}...")
            return False
            
    except Exception as e:
        print(f"❌ Connection error: {e}")
        return False

def test_news_search():
    """Test Brave News Search"""
    
    api_key = os.getenv("BRAVE_API_KEY")
    
    url = "https://api.search.brave.com/res/v1/news/search"
    headers = {
        "Accept": "application/json",
        "X-Subscription-Token": api_key
    }
    params = {
        "q": "startup funding",
        "count": 3
    }
    
    try:
        print("\n📰 Testing Brave News Search API...")
        response = requests.get(url, headers=headers, params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            print(f"✅ News API works! Found {len(results)} articles")
            
            if results:
                print(f"   Latest: {results[0].get('title', 'No title')}")
            
            return True
        else:
            print(f"⚠️  News search returned {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ News search error: {e}")
        return False

if __name__ == "__main__":
    print("🦁 BRAVE API CONNECTION TEST")
    print("=" * 40)
    
    # Test web search
    web_ok = test_brave_api()
    
    # Test news search if web works
    if web_ok:
        news_ok = test_news_search()
    
    print("\n" + "=" * 40)
    if web_ok:
        print("✅ Brave API is working correctly!")
        print("   You can now use the Brave Search integration")
    else:
        print("❌ Brave API connection failed")
        print("   Check your API key and try again")