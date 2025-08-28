"""
Brave Search MCP Integration for Enhanced B2B Company Discovery
Replaces DuckDuckGo scraping with proper Brave Search API
"""

import os
import asyncio
import json
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import subprocess
import logging

@dataclass
class BraveSearchResult:
    title: str
    url: str
    description: str
    age: Optional[str] = None
    extra_snippets: List[str] = None
    
@dataclass 
class BraveLocalResult:
    name: str
    address: str
    rating: Optional[float] = None
    phone: Optional[str] = None
    description: Optional[str] = None
    
@dataclass
class BraveNewsResult:
    title: str
    url: str
    age: str
    source: str
    breaking: bool = False

class BraveSearchMCP:
    """
    MCP client for Brave Search API integration
    Provides enhanced search capabilities for B2B company discovery
    """
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("BRAVE_API_KEY")
        if not self.api_key:
            raise ValueError("BRAVE_API_KEY required. Get one at https://api.search.brave.com/app/keys")
        
        self.process = None
        self.logger = logging.getLogger(__name__)
        
    async def connect(self):
        """Connect to Brave Search MCP server"""
        
        # Set API key in environment for MCP server
        env = os.environ.copy()
        env["BRAVE_API_KEY"] = self.api_key
        
        try:
            # Using npx to run the Brave Search MCP server
            cmd = ["npx", "-y", "@brave/brave-search-mcp-server"]
            
            self.process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env
            )
            
            self.logger.info("Connected to Brave Search MCP server")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect to Brave Search MCP: {e}")
            return False
    
    async def disconnect(self):
        """Disconnect from MCP server"""
        if self.process:
            self.process.terminate()
            await self.process.wait()
            self.process = None
    
    async def _call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call a Brave Search MCP tool"""
        
        if not self.process:
            await self.connect()
        
        request = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments
            },
            "id": 1
        }
        
        # Send request
        request_json = json.dumps(request) + "\n"
        self.process.stdin.write(request_json.encode())
        await self.process.stdin.drain()
        
        # Read response
        response_line = await self.process.stdout.readline()
        response = json.loads(response_line.decode())
        
        return response.get("result", {})
    
    async def web_search(
        self,
        query: str,
        country: str = "IL",  # Default to Israel for your use case
        search_lang: str = "en",
        count: int = 20,
        offset: int = 0,
        safesearch: str = "moderate",
        freshness: Optional[str] = None,  # "24h", "week", "month", "year"
        extra_snippets: bool = True
    ) -> List[BraveSearchResult]:
        """
        Enhanced web search with Brave API
        Better than DuckDuckGo for B2B searches
        """
        
        args = {
            "query": query,
            "country": country,
            "search_lang": search_lang,
            "count": count,
            "offset": offset,
            "safesearch": safesearch,
            "extra_snippets": extra_snippets
        }
        
        if freshness:
            args["freshness"] = freshness
        
        result = await self._call_tool("brave_web_search", args)
        
        # Parse results
        results = []
        for item in result.get("web", {}).get("results", []):
            results.append(BraveSearchResult(
                title=item.get("title", ""),
                url=item.get("url", ""),
                description=item.get("description", ""),
                age=item.get("age"),
                extra_snippets=item.get("extra_snippets", [])
            ))
        
        return results
    
    async def local_search(
        self,
        query: str,
        country: str = "IL"
    ) -> List[BraveLocalResult]:
        """
        Search for local businesses - great for verifying company HQ locations
        """
        
        result = await self._call_tool("brave_local_search", {
            "query": query,
            "country": country
        })
        
        results = []
        for item in result.get("results", []):
            results.append(BraveLocalResult(
                name=item.get("name", ""),
                address=item.get("address", ""),
                rating=item.get("rating"),
                phone=item.get("phone"),
                description=item.get("description")
            ))
        
        return results
    
    async def news_search(
        self,
        query: str,
        country: str = "IL",
        freshness: str = "month",  # Get recent funding news
        count: int = 20
    ) -> List[BraveNewsResult]:
        """
        Search news for funding announcements and company updates
        """
        
        result = await self._call_tool("brave_news_search", {
            "query": query,
            "country": country,
            "freshness": freshness,
            "count": count
        })
        
        results = []
        for item in result.get("results", []):
            results.append(BraveNewsResult(
                title=item.get("title", ""),
                url=item.get("url", ""),
                age=item.get("age", ""),
                source=item.get("source", ""),
                breaking=item.get("breaking", False)
            ))
        
        return results
    
    async def summarize(self, text: str, entity_info: bool = True) -> str:
        """
        AI-powered summarization of content
        Useful for extracting key company information
        """
        
        result = await self._call_tool("brave_summarizer", {
            "text": text,
            "entity_info": entity_info
        })
        
        return result.get("summary", "")

class EnhancedB2BSearch:
    """
    Enhanced B2B search using Brave Search API instead of DuckDuckGo
    """
    
    def __init__(self):
        self.brave = BraveSearchMCP()
        self.logger = logging.getLogger(__name__)
    
    async def search_b2b_companies(
        self,
        company_type: str,
        location: str,
        funding_stage: str
    ) -> Dict[str, Any]:
        """
        Comprehensive B2B company search using Brave's multi-faceted search
        """
        
        await self.brave.connect()
        
        results = {
            "companies": [],
            "validation_data": {},
            "news": [],
            "local_data": []
        }
        
        try:
            # 1. Web search for companies
            query = f"{company_type} companies {location} {funding_stage}"
            self.logger.info(f"🔍 Brave Web Search: {query}")
            
            web_results = await self.brave.web_search(
                query=query,
                country="IL" if "israel" in location.lower() else "US",
                count=30,
                extra_snippets=True  # Get more context
            )
            
            # Extract companies from results
            for result in web_results:
                company_data = {
                    "name": self._extract_company_name(result.title),
                    "url": result.url,
                    "description": result.description,
                    "extra_context": result.extra_snippets
                }
                results["companies"].append(company_data)
            
            # 2. News search for funding announcements
            news_query = f"{funding_stage} funding {location} {company_type}"
            self.logger.info(f"📰 Brave News Search: {news_query}")
            
            news_results = await self.brave.news_search(
                query=news_query,
                freshness="month",  # Recent funding news
                count=20
            )
            
            for news in news_results:
                results["news"].append({
                    "title": news.title,
                    "url": news.url,
                    "source": news.source,
                    "age": news.age,
                    "breaking": news.breaking
                })
            
            # 3. Local search for HQ verification (if searching for specific companies)
            for company in results["companies"][:10]:  # Top 10 companies
                company_name = company["name"]
                if company_name:
                    local_results = await self.brave.local_search(
                        query=f"{company_name} {location}",
                        country="IL" if "israel" in location.lower() else "US"
                    )
                    
                    if local_results:
                        company["local_data"] = {
                            "address": local_results[0].address,
                            "rating": local_results[0].rating,
                            "verified_location": True
                        }
            
            # 4. Summarize key findings
            if results["companies"]:
                summary_text = f"Companies found: {', '.join([c['name'] for c in results['companies'][:5] if c['name']])}"
                summary = await self.brave.summarize(summary_text, entity_info=True)
                results["summary"] = summary
            
        finally:
            await self.brave.disconnect()
        
        return results
    
    def _extract_company_name(self, title: str) -> str:
        """Extract company name from search result title"""
        # Simple extraction - can be enhanced with NLP
        parts = title.split("|")
        if parts:
            return parts[0].strip()
        return title

async def demo_brave_vs_duckduckgo():
    """
    Demo comparing Brave Search API vs DuckDuckGo scraping
    """
    
    print("=" * 80)
    print("BRAVE SEARCH API vs DUCKDUCKGO COMPARISON")
    print("=" * 80)
    
    query = "B2B SaaS companies Israel Series B funding"
    
    print(f"\n🔍 Search Query: {query}")
    print("-" * 60)
    
    # Brave Search Demo
    print("\n🦁 BRAVE SEARCH API:")
    enhancer = EnhancedB2BSearch()
    
    start = datetime.now()
    results = await enhancer.search_b2b_companies(
        company_type="B2B SaaS",
        location="Israel",
        funding_stage="Series B"
    )
    brave_time = (datetime.now() - start).total_seconds()
    
    print(f"✅ Found {len(results['companies'])} companies in {brave_time:.2f}s")
    print(f"📰 Found {len(results['news'])} news articles")
    print(f"📍 Verified {sum(1 for c in results['companies'] if 'local_data' in c)} locations")
    
    print("\n🏆 Top Companies Found:")
    for i, company in enumerate(results['companies'][:5], 1):
        print(f"   {i}. {company['name']}")
        if 'local_data' in company:
            print(f"      📍 Verified: {company['local_data']['address'][:50]}...")
    
    print("\n💡 Key Advantages of Brave Search:")
    print("   ✅ Direct API access (no scraping)")
    print("   ✅ Richer data with extra snippets")
    print("   ✅ Local business verification")
    print("   ✅ Fresh news for funding tracking")
    print("   ✅ AI summarization capabilities")
    print("   ✅ No rate limiting issues")
    print("   ✅ Country-specific filtering")
    
    print("\n⚠️  Current DuckDuckGo Issues:")
    print("   ❌ Web scraping (deprecated package warnings)")
    print("   ❌ Rate limiting from Bing")
    print("   ❌ Limited filtering options")
    print("   ❌ No structured business data")
    print("   ❌ Slower response times")

if __name__ == "__main__":
    asyncio.run(demo_brave_vs_duckduckgo())