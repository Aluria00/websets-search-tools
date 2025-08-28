#!/usr/bin/env python3
"""
Debug the autonomous search to see what's happening
"""

import os
import sys
import json
import re
from datetime import datetime

os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
os.environ['TOKENIZERS_PARALLELISM'] = 'false'

from dotenv import load_dotenv
load_dotenv()

def debug_search():
    """Debug search results to see what we're getting"""
    print("🔍 DEBUG: Autonomous Search Results")
    print("=" * 60)
    
    try:
        from duckduckgo_search import DDGS
        
        # Test AI-generated queries like the autonomous system creates
        queries = [
            "Netherlands packaging companies list",
            "packaging companies Netherlands database", 
            "Netherlands packaging industry companies"
        ]
        
        with DDGS() as ddgs:
            for query in queries:
                print(f"\n🔎 Testing: '{query}'")
                results = list(ddgs.text(query, max_results=3))
                
                print(f"\nFound {len(results)} results:")
                
                for i, result in enumerate(results, 1):
                    title = result.get('title', '')
                    snippet = result.get('body', '')
                    url = result.get('href', '')
                    
                    print(f"\n--- Result {i} ---")
                    print(f"URL: {url}")
                    print(f"Title: {title}")
                    print(f"Snippet: {snippet[:200]}...")
                    
                    # Analyze for business content
                    combined = f"{title} {snippet}".lower()
                    
                    # Check for business indicators
                    business_terms = ['company', 'companies', 'business', 'directory', 'list', 'industry', 'manufacturer', 'supplier']
                    business_signals = [term for term in business_terms if term in combined]
                    
                    # Check for educational indicators  
                    edu_terms = ['wikipedia', 'definition', 'what is', 'britannica']
                    edu_signals = [term for term in edu_terms if term in combined]
                    
                    print(f"Business signals: {business_signals}")
                    print(f"Educational signals: {edu_signals}")
                    
                    if business_signals and not edu_signals:
                        print("✅ Should be classified as VALUABLE")
                    elif edu_signals:
                        print("❌ Should be classified as educational")
                    else:
                        print("❓ Unclear classification")
                
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    debug_search()