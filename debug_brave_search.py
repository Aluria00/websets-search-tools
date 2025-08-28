#!/usr/bin/env python3
"""
Debug script to see what Brave Search is returning
"""

import os
import asyncio
from dotenv import load_dotenv
load_dotenv()

from autonomous_search_brave import BraveAutonomousSearch

async def debug_search():
    search_system = BraveAutonomousSearch()
    await search_system.brave.connect()
    
    # Test search
    query = "israeli b2b saas companies"
    print(f"🔍 Testing query: {query}")
    
    results = await search_system.brave.web_search(
        query=query,
        country="ALL",
        count=10
    )
    
    print(f"\n📊 Found {len(results)} results:")
    
    for i, result in enumerate(results[:5], 1):
        print(f"\n{i}. {result.get('title', 'No title')}")
        print(f"   URL: {result.get('url', 'No URL')}")
        print(f"   Description: {result.get('description', 'No description')[:100]}...")
    
    # Test AI extraction
    print(f"\n🤖 Testing AI extraction...")
    
    extracted = await search_system._ai_extract_from_snippets(results, query)
    print(f"   AI extracted {len(extracted)} companies:")
    
    for company in extracted:
        print(f"   - {company.get('name')}: {company.get('description', '')[:60]}...")
    
    await search_system.brave.disconnect()

if __name__ == "__main__":
    asyncio.run(debug_search())