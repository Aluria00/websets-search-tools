#!/usr/bin/env python3
"""
BRAVE-POWERED AUTONOMOUS SEARCH SYSTEM
Replaces DuckDuckGo scraping with Brave Search MCP API
Adds news search for funding tracking and local search for HQ verification
"""

import os
import sys
import json
import asyncio
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
import logging
import subprocess
from dataclasses import dataclass, field

# Set environment variables
os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
os.environ['TOKENIZERS_PARALLELISM'] = 'false'

from dotenv import load_dotenv
load_dotenv()

# Import web crawler for actual company extraction
from web_crawler import CompanyWebCrawler

@dataclass
class CompanyResult:
    name: str
    description: str
    website: str = ""
    location: str = ""
    founded_year: str = ""
    founders: List[str] = field(default_factory=list)
    founder_emails: List[str] = field(default_factory=list)
    key_personnel: Dict[str, str] = field(default_factory=dict)
    contact_info: Dict[str, str] = field(default_factory=dict)
    investment_focus: str = ""
    hq_verified: bool = False
    funding_info: List[str] = field(default_factory=list)
    news_mentions: List[str] = field(default_factory=list)
    validation_score: float = 0.0
    source_url: str = ""

@dataclass 
class SearchResults:
    companies: List[CompanyResult]
    news_articles: List[Dict[str, Any]]
    search_time: float
    total_sources: int
    success: bool = True
    error: str = ""

class BraveSearchClient:
    """MCP client for Brave Search API"""
    
    def __init__(self):
        self.api_key = os.getenv("BRAVE_API_KEY")
        if not self.api_key:
            raise ValueError("BRAVE_API_KEY environment variable required. Get one at https://api.search.brave.com/app/keys")
        
        self.process = None
        self.logger = logging.getLogger(__name__)
        
    async def connect(self):
        """Connect to Brave Search MCP server"""
        
        env = os.environ.copy()
        env["BRAVE_API_KEY"] = self.api_key
        
        try:
            # Use STDIO transport mode for MCP integration
            cmd = ["npx", "@brave/brave-search-mcp-server", "--transport", "stdio", "--brave-api-key", self.api_key]
            
            self.process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env
            )
            
            self.logger.info("🦁 Connected to Brave Search MCP server")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect to Brave Search: {e}")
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
        
        try:
            # Send request
            request_json = json.dumps(request) + "\n"
            self.process.stdin.write(request_json.encode())
            await self.process.stdin.drain()
            
            # Read response
            response_line = await self.process.stdout.readline()
            if not response_line:
                return {"error": "No response from MCP server"}
            
            response_text = response_line.decode().strip()
            if not response_text:
                return {"error": "Empty response from MCP server"}
            
            response = json.loads(response_text)
            
            if "error" in response:
                self.logger.error(f"MCP tool error: {response['error']}")
                return {"error": response["error"]}
            
            return response.get("result", {})
            
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON decode error: {e}, response: {response_text[:100] if 'response_text' in locals() else 'None'}")
            return {"error": f"JSON decode error: {e}"}
        except Exception as e:
            self.logger.error(f"MCP call error: {e}")
            return {"error": f"MCP call error: {e}"}
    
    async def web_search(
        self,
        query: str,
        country: str = "ALL",
        count: int = 20,
        extra_snippets: bool = True
    ) -> List[Dict[str, Any]]:
        """Enhanced web search with Brave API"""
        
        result = await self._call_tool("brave_web_search", {
            "query": query,
            "country": country,
            "count": count,
            "extra_snippets": extra_snippets,
            "search_lang": "en"
        })
        
        # Parse the MCP result format
        if "content" in result:
            results = []
            for content_item in result["content"]:
                if content_item.get("type") == "text":
                    try:
                        # Each text item contains a JSON string with search result
                        result_data = json.loads(content_item["text"])
                        results.append(result_data)
                    except json.JSONDecodeError:
                        continue
            return results
        
        # Fallback for direct API format
        return result.get("web", {}).get("results", [])
    
    async def news_search(
        self,
        query: str,
        country: str = "ALL",
        freshness: str = "month",
        count: int = 20
    ) -> List[Dict[str, Any]]:
        """Search news for funding announcements"""
        
        result = await self._call_tool("brave_news_search", {
            "query": query,
            "country": country,
            "freshness": freshness,
            "count": count
        })
        
        # Parse the MCP result format
        if "content" in result:
            results = []
            for content_item in result["content"]:
                if content_item.get("type") == "text":
                    try:
                        result_data = json.loads(content_item["text"])
                        results.append(result_data)
                    except json.JSONDecodeError:
                        continue
            return results
        
        return result.get("results", [])
    
    async def local_search(
        self,
        query: str,
        country: str = "IL"
    ) -> List[Dict[str, Any]]:
        """Search local businesses for HQ verification"""
        
        result = await self._call_tool("brave_local_search", {
            "query": query,
            "country": country
        })
        
        # Parse the MCP result format
        if "content" in result:
            results = []
            for content_item in result["content"]:
                if content_item.get("type") == "text":
                    try:
                        result_data = json.loads(content_item["text"])
                        results.append(result_data)
                    except json.JSONDecodeError:
                        continue
            return results
        
        return result.get("results", [])

class BraveAutonomousSearch:
    """Autonomous search powered by Brave Search API"""
    
    def __init__(self):
        self.brave = BraveSearchClient()
        
        # Import AI components for analysis
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY required for AI analysis")
        
        from langchain_groq import ChatGroq
        self.llm = ChatGroq(
            model="llama3-8b-8192",
            api_key=self.groq_api_key,
            temperature=0.1
        )
        
        # Initialize web crawler for extracting companies from pages
        self.crawler = CompanyWebCrawler()
        
        self.logger = logging.getLogger(__name__)
        
    async def search(self, query: str) -> SearchResults:
        """Main search function using Brave API + AI analysis"""
        
        start_time = datetime.now()
        self.logger.info(f"🚀 Starting Brave-powered search for: '{query}'")
        
        try:
            await self.brave.connect()
            
            # Parse the query with AI
            parsed_query = self._parse_query_ai(query)
            self.logger.info(f"🧠 Parsed query: {parsed_query}")
            
            # 1. Web search for relevant pages (Brave API)
            search_results = await self._get_search_results(parsed_query)
            
            # 2. Web crawl those pages to extract actual companies  
            companies = await self._crawl_and_extract_companies(search_results, query)
            
            # 3. News search for funding information
            news_articles = await self._search_funding_news(parsed_query)
            
            # 4. Verify company locations (for top companies)
            await self._verify_locations(companies[:10], parsed_query.get("location", ""))
            
            # 5. Enhance companies with news data
            self._enhance_with_news(companies, news_articles)
            
            # 6. Validate and score companies
            await self._validate_companies(companies, parsed_query)
            
            # Sort by validation score
            companies.sort(key=lambda x: x.validation_score, reverse=True)
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            return SearchResults(
                companies=companies,
                news_articles=news_articles,
                search_time=processing_time,
                total_sources=len(companies) + len(news_articles),
                success=True
            )
            
        except Exception as e:
            self.logger.error(f"Search failed: {e}")
            return SearchResults(
                companies=[],
                news_articles=[],
                search_time=0,
                total_sources=0,
                success=False,
                error=str(e)
            )
            
        finally:
            await self.brave.disconnect()
    
    def _parse_query_ai(self, query: str) -> Dict[str, Any]:
        """Parse query with AI to identify key components"""
        
        prompt = f"""Parse this B2B search query and extract key information:

Query: "{query}"

Extract:
1. Company type/industry (e.g., "B2B SaaS", "fintech", "AI companies")
2. Location requirements (e.g., "Israel", "San Francisco", "Europe")
3. Funding stage (e.g., "Series A", "Series B", "seed funding")
4. Additional criteria (e.g., "enterprise", "B2B", specific tech)

Return as JSON:
{{
    "company_type": "extracted company type",
    "location": "location requirements",
    "funding_stage": "funding requirements", 
    "additional_criteria": ["list", "of", "other", "criteria"],
    "search_terms": ["optimized", "search", "terms", "for", "brave"]
}}
"""
        
        try:
            response = self.llm.invoke(prompt)
            return json.loads(response.content.strip())
        except:
            # Fallback parsing
            return {
                "company_type": "companies",
                "location": "",
                "funding_stage": "",
                "additional_criteria": [],
                "search_terms": [query]
            }
    
    async def _get_search_results(self, parsed_query: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Get search results from Brave API without extracting companies yet"""
        
        search_results = []
        search_terms = parsed_query.get("search_terms", [parsed_query.get("company_type", "companies")])
        
        for search_term in search_terms[:3]:  # Limit to top 3 search variations
            self.logger.info(f"🔍 Brave search: {search_term}")
            
            # Determine country code for location-specific search  
            # Note: Israel is not in Brave's country list, so use ALL for better coverage
            location = parsed_query.get("location", "").lower()
            country = "ALL"  # Use ALL since IL not supported by Brave API
            
            results = await self.brave.web_search(
                query=search_term,
                country=country,
                count=15,
                extra_snippets=True
            )
            
            # Add search results with metadata
            for result in results:
                result["search_query"] = search_term
                search_results.append(result)
        
        self.logger.info(f"🌐 Found {len(search_results)} search results to crawl")
        return search_results
    
    async def _crawl_and_extract_companies(self, search_results: List[Dict[str, Any]], original_query: str) -> List[CompanyResult]:
        """Crawl the search result pages and extract actual companies"""
        
        self.logger.info(f"🕷️ WEB CRAWLING & COMPANY EXTRACTION")
        self.logger.info(f"   Crawling {len(search_results)} pages to find companies...")
        
        # Convert to format expected by web crawler
        crawler_results = []
        for result in search_results:
            crawler_results.append({
                'title': result.get('title', ''),
                'url': result.get('url', ''),
                'href': result.get('url', ''),  # Alternative field name
                'snippet': result.get('description', ''),
                'body': result.get('description', ''),  # Alternative field name
                'search_query': result.get('search_query', original_query)
            })
        
        # Use web crawler to extract companies from full pages
        self.logger.info(f"   Running full web crawler to extract detailed company data...")
        try:
            # Run crawler in thread pool to handle sync/async compatibility
            import concurrent.futures
            import asyncio
            
            def run_crawler():
                return self.crawler.crawl_search_results(crawler_results, original_query, max_pages=5)
            
            # Execute crawler in thread pool
            loop = asyncio.get_event_loop()
            with concurrent.futures.ThreadPoolExecutor() as executor:
                extracted_companies_raw = await loop.run_in_executor(executor, run_crawler)
            
            # Convert raw crawler results to CompanyResult format
            companies = []
            for company_data in extracted_companies_raw:
                companies.append(CompanyResult(
                    name=company_data.get('name', ''),
                    description=company_data.get('description', ''),
                    website=company_data.get('website', ''),
                    location=company_data.get('location', ''),
                    founded_year=company_data.get('founded_year', ''),
                    founders=company_data.get('founders', []),
                    founder_emails=company_data.get('founder_emails', []),
                    key_personnel=company_data.get('key_personnel', {}),
                    contact_info=company_data.get('contact_info', {}),
                    investment_focus=company_data.get('investment_focus', ''),
                    source_url=company_data.get('source_url', company_data.get('website', ''))
                ))
            
            self.logger.info(f"✅ Web crawler extracted {len(companies)} companies from full pages")
            
            # If web crawler didn't find much, supplement with AI snippet extraction
            if len(companies) < 3:
                self.logger.info(f"   📝 Supplementing with AI extraction from search snippets...")
                snippet_companies = await self._ai_extract_from_snippets(crawler_results, original_query)
                
                for company_data in snippet_companies:
                    companies.append(CompanyResult(
                        name=company_data.get('name', ''),
                        description=company_data.get('description', ''),
                        website=company_data.get('website', ''),
                        location=company_data.get('location', ''),
                        founded_year=company_data.get('founded_year', ''),
                        founders=company_data.get('founders', []),
                        founder_emails=company_data.get('founder_emails', []),
                        key_personnel=company_data.get('key_personnel', {}),
                        contact_info=company_data.get('contact_info', {}),
                        investment_focus=company_data.get('investment_focus', ''),
                        source_url=company_data.get('source_url', '')
                    ))
            
        except Exception as e:
            self.logger.warning(f"Web crawler failed: {e}. Falling back to AI snippet extraction...")
            # Fallback to snippet extraction
            extracted_companies = await self._ai_extract_from_snippets(crawler_results, original_query)
            
            companies = []
            for company_data in extracted_companies:
                companies.append(CompanyResult(
                    name=company_data.get('name', ''),
                    description=company_data.get('description', ''),
                    website=company_data.get('website', ''),
                    location=company_data.get('location', ''),
                    founded_year=company_data.get('founded_year', ''),
                    founders=company_data.get('founders', []),
                    founder_emails=company_data.get('founder_emails', []),
                    key_personnel=company_data.get('key_personnel', {}),
                    contact_info=company_data.get('contact_info', {}),
                    investment_focus=company_data.get('investment_focus', ''),
                    source_url=company_data.get('source_url', '')
                ))
        
        self.logger.info(f"✅ Total extracted: {len(companies)} companies")
        return companies
    
    async def _ai_extract_from_snippets(self, search_results: List[Dict[str, Any]], original_query: str) -> List[Dict[str, Any]]:
        """Fallback: Extract companies from search snippets using AI"""
        
        self.logger.info(f"🤖 AI extraction from {len(search_results)} search snippets")
        
        companies = []
        
        for result in search_results[:5]:  # Process top 5 results
            title = result.get('title', '')
            snippet = result.get('snippet', '')
            url = result.get('url', '')
            
            # Process all results, including directory/listing sites 
            # (they often mention the actual companies we want)
            
            prompt = f"""Extract detailed company/organization information from this search result:

Original Query: "{original_query}"

Search Result:
Title: {title}
URL: {url}
Description: {snippet}

EXTRACT DETAILED INFORMATION about companies/organizations mentioned. Look for:
1. Company/fund names
2. Founder names and emails (if mentioned)
3. Founding year or establishment date
4. Location/headquarters
5. Contact information
6. Key personnel (CEO, CTO, partners, etc.)
7. Investment focus or business model

Return JSON array of organizations found:
[{{
    "name": "company/fund name",
    "description": "what they do based on snippet",
    "website": "company website URL",
    "location": "location/headquarters if mentioned",
    "founded_year": "founding year if mentioned or empty string",
    "founders": ["founder names if mentioned"],
    "founder_emails": ["founder emails if mentioned"],
    "key_personnel": {{"title": "name", "role": "position"}},
    "contact_info": {{"email": "contact@company.com", "phone": "if mentioned"}},
    "investment_focus": "investment areas if VC fund",
    "mentioned_in": "where this info was found in the snippet"
}}]

IMPORTANT: 
- Extract ALL organizations mentioned, even from directory pages
- Look for specific details like emails, years, founder names
- If this is about VC funds, extract investment focus and fund details
- For contact info, look for email patterns like name@domain.com
- Return empty array [] if no organizations found
"""
            
            try:
                response = self.llm.invoke(prompt)
                content = response.content.strip()
                
                # Try to extract JSON array
                import re
                json_match = re.search(r'\[.*\]', content, re.DOTALL)
                if json_match:
                    company_list = json.loads(json_match.group())
                    
                    for company_data in company_list:
                        if (company_data.get('name') and 
                            len(company_data['name'].strip()) > 2):
                            
                            company_data['source_url'] = url
                            companies.append(company_data)
                        
            except Exception as e:
                self.logger.debug(f"AI extraction failed for result: {e}")
                continue
        
        self.logger.info(f"🧠 AI extracted {len(companies)} companies from snippets")
        return companies
    
    async def _search_companies_old(self, parsed_query: Dict[str, Any]) -> List[CompanyResult]:
        """Search for companies using Brave web search"""
        
        companies = []
        search_terms = parsed_query.get("search_terms", [parsed_query.get("company_type", "companies")])
        
        for search_term in search_terms[:3]:  # Limit to top 3 search variations
            self.logger.info(f"🔍 Web search: {search_term}")
            
            # Determine country code for location-specific search  
            # Note: Israel is not in Brave's country list, so use ALL for better coverage
            location = parsed_query.get("location", "").lower()
            country = "ALL"  # Use ALL since IL not supported by Brave API
            
            results = await self.brave.web_search(
                query=search_term,
                country=country,
                count=20,
                extra_snippets=True
            )
            
            for result in results:
                # Extract company information with AI
                company_data = self._extract_company_ai(result)
                if company_data:
                    companies.append(CompanyResult(
                        name=company_data.get("name", ""),
                        description=company_data.get("description", ""),
                        website=result.get("url", ""),
                        source_url=result.get("url", "")
                    ))
        
        # Remove duplicates
        unique_companies = []
        seen_names = set()
        
        for company in companies:
            if company.name.lower() not in seen_names and company.name:
                unique_companies.append(company)
                seen_names.add(company.name.lower())
        
        self.logger.info(f"✅ Found {len(unique_companies)} unique companies")
        return unique_companies[:50]  # Limit to top 50
    
    def _extract_company_ai(self, search_result: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Extract company information from search result using AI or simple parsing"""
        
        title = search_result.get("title", "")
        description = search_result.get("description", "")
        url = search_result.get("url", "")
        
        # Simple extraction first - look for company indicators
        company_indicators = ["company", "corp", "inc", "ltd", "saas", "platform", "software", "startup"]
        title_lower = title.lower()
        desc_lower = description.lower()
        
        if any(indicator in title_lower or indicator in desc_lower for indicator in company_indicators):
            # Try to extract company name from title
            company_name = self._extract_company_name_simple(title, url)
            if company_name:
                return {
                    "name": company_name,
                    "description": description,
                    "is_company": True
                }
        
        # AI extraction if available
        if self.llm:
            content = f"Title: {title}\nDescription: {description}"
            
            prompt = f"""Extract company information from this search result:

{content}

If this contains information about a company, extract:
- Company name
- Brief description

Return JSON:
{{
    "name": "company name or empty if no company found",
    "description": "brief description",
    "is_company": true/false
}}
"""
            
            try:
                response = self.llm.invoke(prompt)
                data = json.loads(response.content.strip())
                return data if data.get("is_company") else None
            except:
                pass
        
        return None
    
    def _extract_company_name_simple(self, title: str, url: str) -> Optional[str]:
        """Simple company name extraction from title and URL"""
        
        # Clean up title
        title = title.strip()
        
        # Remove common prefixes
        prefixes = ["Top", "Best", "Leading", "About", "List of", "10", "25", "100"]
        for prefix in prefixes:
            if title.startswith(prefix):
                title = title[len(prefix):].strip()
        
        # Try to extract from URL
        if url:
            domain_parts = url.split("//")[-1].split("/")[0].split(".")
            if len(domain_parts) >= 2 and domain_parts[-2] not in ["com", "org", "net", "co"]:
                potential_name = domain_parts[-2].replace("-", " ").title()
                if len(potential_name) > 2:
                    return potential_name
        
        # Split title and take first meaningful part
        parts = title.split("|")
        if parts:
            name = parts[0].strip()
            if len(name) > 2 and len(name) < 100:
                return name
        
        return None
    
    async def _search_funding_news(self, parsed_query: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Search news for funding announcements"""
        
        funding_stage = parsed_query.get("funding_stage", "")
        location = parsed_query.get("location", "")
        company_type = parsed_query.get("company_type", "")
        
        # Build news search query
        news_query = f"{funding_stage} funding {company_type} {location}".strip()
        
        self.logger.info(f"📰 News search: {news_query}")
        
        country = "IL" if "israel" in location.lower() else "ALL"
        
        news_results = await self.brave.news_search(
            query=news_query,
            country=country,
            freshness="month",  # Recent funding news
            count=30
        )
        
        self.logger.info(f"📈 Found {len(news_results)} news articles")
        return news_results
    
    async def _verify_locations(self, companies: List[CompanyResult], location: str):
        """Verify company headquarters using local search"""
        
        if not location:
            return
        
        self.logger.info(f"📍 Verifying locations for top {len(companies)} companies")
        
        country = "IL" if "israel" in location.lower() else "ALL"
        
        for company in companies:
            if company.name:
                local_results = await self.brave.local_search(
                    query=f"{company.name} {location}",
                    country=country
                )
                
                if local_results:
                    # Found local business data
                    local_data = local_results[0]
                    company.location = local_data.get("address", "")
                    company.hq_verified = True
                    self.logger.debug(f"✅ Verified location for {company.name}")
    
    def _enhance_with_news(self, companies: List[CompanyResult], news_articles: List[Dict[str, Any]]):
        """Enhance company data with relevant news"""
        
        self.logger.info(f"🔗 Enhancing {len(companies)} companies with news data")
        
        for company in companies:
            relevant_news = []
            
            for article in news_articles:
                title = article.get("title", "").lower()
                if company.name.lower() in title:
                    relevant_news.append(f"{article.get('title')} ({article.get('source')})")
                    
                    # Extract funding information
                    if any(word in title for word in ["funding", "raises", "investment", "round"]):
                        company.funding_info.append(article.get("title", ""))
            
            company.news_mentions = relevant_news[:3]  # Keep top 3 mentions
    
    async def _validate_companies(self, companies: List[CompanyResult], parsed_query: Dict[str, Any]):
        """Validate companies against search criteria"""
        
        self.logger.info(f"🔬 Validating {len(companies)} companies")
        
        location_req = parsed_query.get("location", "").lower()
        funding_req = parsed_query.get("funding_stage", "").lower()
        
        for company in companies:
            score = 0.0
            
            # Base score for having a name and description
            if company.name and company.description:
                score += 0.3
            
            # Location verification bonus
            if location_req:
                if company.hq_verified:
                    score += 0.4  # Strong location match
                elif location_req in company.description.lower():
                    score += 0.2  # Mentioned in description
            else:
                score += 0.2  # No location requirement
            
            # Funding information bonus
            if funding_req:
                if company.funding_info:
                    score += 0.3  # Has funding news
                elif funding_req in company.description.lower():
                    score += 0.1  # Mentioned in description
            else:
                score += 0.2  # No funding requirement
            
            # News mentions bonus
            if company.news_mentions:
                score += 0.1 * len(company.news_mentions[:3])  # Up to 0.3 bonus
            
            company.validation_score = min(score, 1.0)  # Cap at 1.0

def format_brave_results(results: SearchResults) -> str:
    """Format results for display"""
    
    if not results.success:
        return f"❌ Search failed: {results.error}"
    
    output = []
    output.append("🦁 BRAVE SEARCH RESULTS")
    output.append("=" * 60)
    
    # Summary
    output.append(f"⏱️  Processing time: {results.search_time:.2f}s")
    output.append(f"🏢 Companies found: {len(results.companies)}")
    output.append(f"📰 News articles: {len(results.news_articles)}")
    output.append(f"📊 Total sources: {results.total_sources}")
    output.append("")
    
    # Top companies
    validated_companies = [c for c in results.companies if c.validation_score > 0.5]
    output.append(f"🏆 TOP VALIDATED COMPANIES ({len(validated_companies)}):")
    output.append("-" * 40)
    
    for i, company in enumerate(validated_companies[:10], 1):
        output.append(f"{i}. {company.name} (score: {company.validation_score:.2f})")
        output.append(f"   🌐 {company.website}")
        
        if company.location:
            status = "✅ HQ Verified" if company.hq_verified else "📍 Location"
            output.append(f"   {status}: {company.location}")
        
        if company.founded_year:
            output.append(f"   📅 Founded: {company.founded_year}")
        
        if company.founders:
            output.append(f"   👥 Founders: {', '.join(company.founders[:2])}")
        
        if company.founder_emails:
            output.append(f"   ✉️  Founder Emails: {', '.join(company.founder_emails[:2])}")
        
        if company.contact_info.get('email'):
            output.append(f"   📧 Contact: {company.contact_info['email']}")
        
        if company.investment_focus:
            output.append(f"   🎯 Focus: {company.investment_focus}")
        
        if company.key_personnel:
            personnel = [f"{role}: {name}" for role, name in list(company.key_personnel.items())[:2]]
            output.append(f"   👔 Personnel: {', '.join(personnel)}")
        
        if company.funding_info:
            output.append(f"   💰 Funding: {company.funding_info[0][:60]}...")
        
        if company.news_mentions:
            output.append(f"   📰 News: {len(company.news_mentions)} mentions")
        
        output.append(f"   📝 {company.description[:100]}...")
        output.append("")
    
    # Recent funding news
    if results.news_articles:
        output.append("📈 RECENT FUNDING NEWS:")
        output.append("-" * 40)
        
        for i, article in enumerate(results.news_articles[:5], 1):
            output.append(f"{i}. {article.get('title', '')}")
            output.append(f"   🔗 {article.get('source', '')} - {article.get('age', '')}")
            output.append("")
    
    return "\n".join(output)

async def main():
    """Test the Brave search system"""
    
    # Test query
    query = "b2b saas companies headquartered in israel and have raised series B funding"
    
    print("🦁 BRAVE-POWERED AUTONOMOUS SEARCH")
    print("=" * 60)
    print(f"Query: '{query}'")
    print("=" * 60)
    
    try:
        search_system = BraveAutonomousSearch()
        results = await search_system.search(query)
        
        # Display results
        formatted_output = format_brave_results(results)
        print(formatted_output)
        
        # Save results
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"brave_search_results_{timestamp}.json"
        
        results_dict = {
            "query": query,
            "timestamp": timestamp,
            "companies": [
                {
                    "name": c.name,
                    "description": c.description,
                    "website": c.website,
                    "location": c.location,
                    "hq_verified": c.hq_verified,
                    "funding_info": c.funding_info,
                    "news_mentions": c.news_mentions,
                    "validation_score": c.validation_score
                }
                for c in results.companies
            ],
            "news_articles": results.news_articles,
            "metadata": {
                "search_time": results.search_time,
                "total_sources": results.total_sources,
                "success": results.success
            }
        }
        
        with open(filename, 'w') as f:
            json.dump(results_dict, f, indent=2)
        
        print(f"\n💾 Results saved to: {filename}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(levelname)s:%(name)s:%(message)s'
    )
    
    asyncio.run(main())