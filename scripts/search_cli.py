#!/usr/bin/env python3
"""
Simple CLI for testing the intelligent search engine.
Usage: python search_cli.py "your query here"
"""

import sys
import asyncio
import logging
from search.intelligent_search_engine import IntelligentSearchEngine

# Reduce logging noise for CLI
logging.getLogger('search.intelligent_search_engine').setLevel(logging.WARNING)
logging.getLogger('root').setLevel(logging.WARNING)
logging.getLogger('httpx').setLevel(logging.WARNING)
logging.getLogger('urllib3').setLevel(logging.WARNING)

async def search_query(query: str):
    """Search for a query and display results"""
    
    print(f"🔍 Searching: {query}")
    print("-" * 60)
    
    engine = IntelligentSearchEngine()
    response = await engine.search(query, limit=5)
    
    print(f"📊 Found {len(response.results)} results in {response.processing_time:.1f}s")
    print(f"🎯 Category: {response.intent.primary_category.value}")
    if response.intent.industry:
        print(f"🏭 Industry: {response.intent.industry.value}")
    if response.intent.location:
        print(f"📍 Location: {response.intent.location}")
    print()
    
    for i, result in enumerate(response.results, 1):
        print(f"{i}. {result.title}")
        print(f"   🔗 {result.url}")
        print(f"   📊 Score: {result.score:.1f} | Source: {result.source_domain}")
        
        snippet = result.snippet[:150] + "..." if len(result.snippet) > 150 else result.snippet
        print(f"   📝 {snippet}")
        
        if result.entities:
            entities = ", ".join([f"{k}({len(v)})" for k, v in result.entities.items()])
            print(f"   🏷️  Entities: {entities}")
        print()
    
    if response.suggestions:
        print("💡 Related searches:")
        for suggestion in response.suggestions[:3]:
            print(f"   - {suggestion}")

def main():
    if len(sys.argv) != 2:
        print("Usage: python search_cli.py \"your search query\"")
        print("Example: python search_cli.py \"AI startups in San Francisco\"")
        sys.exit(1)
    
    query = sys.argv[1]
    asyncio.run(search_query(query))

if __name__ == "__main__":
    main()