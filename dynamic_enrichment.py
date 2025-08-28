#!/usr/bin/env python3
"""
DYNAMIC DATA ENRICHMENT SYSTEM
Extracts any user-requested information from company websites and articles
No hardcoded fields - fully dynamic based on natural language queries
"""

import os
import re
import json
import asyncio
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from langchain_groq import ChatGroq
from duckduckgo_search import DDGS

class DynamicDataExtractor:
    """Dynamic data extraction system that can extract any information requested by the user"""
    
    def __init__(self):
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY environment variable is required")
        
        self.llm = ChatGroq(
            model="llama3-8b-8192",
            api_key=self.groq_api_key,
            temperature=0.1
        )
        
        # Request headers
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        
        # Cache for performance
        self._extraction_cache = {}
    
    def parse_dynamic_fields_from_query(self, user_query: str) -> List[Dict[str, Any]]:
        """Parse user query to identify what dynamic data fields they want"""
        
        prompt = f"""
        Analyze this user query to identify what specific data fields they want extracted about companies:
        
        Query: "{user_query}"
        
        Look for any requests for specific information like:
        - CEO name, CTO name, founder names
        - Revenue, valuation, funding amount
        - Employee count, company size
        - Founded year, founding date
        - Headquarters location, office locations
        - Key clients, major customers
        - Product names, main products
        - Technology stack, programming languages
        - Industry focus, market sector
        - Recent news, press releases
        - Partnerships, acquisitions
        - Contact information
        - Any other specific data mentioned
        
        Return a JSON array of dynamic fields to extract:
        [
            {{
                "field_name": "ceo_name",
                "description": "Name of the CEO or founder",
                "search_keywords": ["CEO", "chief executive officer", "founder", "co-founder"],
                "expected_format": "text"
            }},
            {{
                "field_name": "revenue",
                "description": "Annual revenue or valuation",
                "search_keywords": ["revenue", "valuation", "sales", "earnings", "ARR"],
                "expected_format": "number_with_currency"
            }}
        ]
        
        IMPORTANT: Only extract fields that are actually requested in the query.
        Be specific about field names and make them searchable.
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            json_match = re.search(r'\[.*\]', content, re.DOTALL)
            if json_match:
                fields = json.loads(json_match.group())
                print(f"📊 Dynamic fields identified: {[f.get('field_name') for f in fields]}")
                return fields
            else:
                print("⚠️ No dynamic fields found in query")
                return []
                
        except Exception as e:
            print(f"⚠️ Dynamic field parsing failed: {str(e)[:50]}")
            return []
    
    def extract_dynamic_data_for_company(self, company_name: str, dynamic_fields: List[Dict[str, Any]], 
                                       company_website: str = None) -> Dict[str, Any]:
        """Extract dynamic data for a single company"""
        
        print(f"🔍 Extracting dynamic data for: {company_name}")
        
        extracted_data = {}
        extraction_success = {}
        
        for field in dynamic_fields:
            field_name = field.get('field_name', '')
            description = field.get('description', '')
            search_keywords = field.get('search_keywords', [])
            
            print(f"   📋 Extracting: {field_name}")
            
            try:
                # Multi-source extraction strategy
                field_data = self._extract_field_multi_source(
                    company_name, field_name, description, search_keywords, company_website
                )
                
                if field_data.get('found', False):
                    extracted_data[field_name] = field_data['value']
                    extraction_success[field_name] = True
                    print(f"      ✅ Found: {field_data['value']}")
                else:
                    extracted_data[field_name] = None
                    extraction_success[field_name] = False
                    print(f"      ❌ Not found")
                    
            except Exception as e:
                extracted_data[field_name] = None
                extraction_success[field_name] = False
                print(f"      ⚠️ Error: {str(e)[:50]}")
        
        # Calculate completeness score
        total_fields = len(dynamic_fields)
        successful_fields = sum(extraction_success.values())
        completeness_score = successful_fields / total_fields if total_fields > 0 else 0.0
        
        return {
            'company_name': company_name,
            'extracted_data': extracted_data,
            'extraction_success': extraction_success,
            'completeness_score': completeness_score,
            'successful_fields': successful_fields,
            'total_fields': total_fields
        }
    
    def _extract_field_multi_source(self, company_name: str, field_name: str, 
                                   description: str, search_keywords: List[str], 
                                   company_website: str = None) -> Dict[str, Any]:
        """Extract a single field using multiple sources and strategies"""
        
        cache_key = f"{company_name}_{field_name}"
        if cache_key in self._extraction_cache:
            return self._extraction_cache[cache_key]
        
        extraction_strategies = [
            self._strategy_company_website_crawl,
            self._strategy_targeted_search,
            self._strategy_news_and_articles,
            self._strategy_business_databases
        ]
        
        for strategy in extraction_strategies:
            try:
                result = strategy(company_name, field_name, description, search_keywords, company_website)
                if result.get('found', False):
                    self._extraction_cache[cache_key] = result
                    return result
            except Exception as e:
                print(f"         Strategy failed: {str(e)[:30]}")
                continue
        
        # No strategy succeeded
        no_data_result = {'found': False, 'value': None, 'source': 'none', 'confidence': 0.0}
        self._extraction_cache[cache_key] = no_data_result
        return no_data_result
    
    def _strategy_company_website_crawl(self, company_name: str, field_name: str, 
                                      description: str, search_keywords: List[str], 
                                      company_website: str = None) -> Dict[str, Any]:
        """Strategy 1: Crawl the company's official website"""
        
        if not company_website:
            # Try to find company website
            website = self._find_company_website(company_name)
            if not website:
                return {'found': False, 'value': None}
        else:
            website = company_website
        
        print(f"         🌐 Crawling website: {website[:50]}...")
        
        # Crawl the website
        website_content = self._crawl_website_content(website)
        if not website_content:
            return {'found': False, 'value': None}
        
        # Extract field from website content
        return self._ai_extract_field_from_content(
            website_content, company_name, field_name, description, search_keywords, 
            f"company website: {website}"
        )
    
    def _strategy_targeted_search(self, company_name: str, field_name: str, 
                                description: str, search_keywords: List[str], 
                                company_website: str = None) -> Dict[str, Any]:
        """Strategy 2: Targeted search for specific information"""
        
        # Create targeted search query
        search_query = f'"{company_name}" {" OR ".join(search_keywords[:3])}'
        
        print(f"         🔍 Targeted search: {search_query}")
        
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(search_query, max_results=5))
                
                if not results:
                    return {'found': False, 'value': None}
                
                # Extract field from search results
                combined_content = self._combine_search_results(results)
                return self._ai_extract_field_from_content(
                    combined_content, company_name, field_name, description, search_keywords,
                    f"targeted search results for: {search_query}"
                )
                
        except Exception:
            return {'found': False, 'value': None}
    
    def _strategy_news_and_articles(self, company_name: str, field_name: str, 
                                  description: str, search_keywords: List[str], 
                                  company_website: str = None) -> Dict[str, Any]:
        """Strategy 3: Search news articles and press releases"""
        
        # Create news-focused search query
        news_query = f'"{company_name}" {search_keywords[0] if search_keywords else field_name} news OR press release OR announcement'
        
        print(f"         📰 News search: {news_query[:50]}...")
        
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(news_query, max_results=5))
                
                if not results:
                    return {'found': False, 'value': None}
                
                # Filter for news/press release sources
                news_results = [r for r in results if self._is_news_source(r.get('href', ''))]
                
                if news_results:
                    combined_content = self._combine_search_results(news_results)
                    return self._ai_extract_field_from_content(
                        combined_content, company_name, field_name, description, search_keywords,
                        f"news articles and press releases"
                    )
                else:
                    return {'found': False, 'value': None}
                    
        except Exception:
            return {'found': False, 'value': None}
    
    def _strategy_business_databases(self, company_name: str, field_name: str, 
                                   description: str, search_keywords: List[str], 
                                   company_website: str = None) -> Dict[str, Any]:
        """Strategy 4: Search business databases and directories"""
        
        # Search in business databases
        database_query = f'site:crunchbase.com OR site:linkedin.com/company "{company_name}" {search_keywords[0] if search_keywords else field_name}'
        
        print(f"         🗃️ Database search: {database_query[:50]}...")
        
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(database_query, max_results=3))
                
                if not results:
                    return {'found': False, 'value': None}
                
                combined_content = self._combine_search_results(results)
                return self._ai_extract_field_from_content(
                    combined_content, company_name, field_name, description, search_keywords,
                    f"business database results"
                )
                
        except Exception:
            return {'found': False, 'value': None}
    
    def _find_company_website(self, company_name: str) -> Optional[str]:
        """Find company's official website"""
        
        try:
            search_query = f'"{company_name}" official website'
            
            with DDGS() as ddgs:
                results = list(ddgs.text(search_query, max_results=3))
                
                for result in results:
                    url = result.get('href', '')
                    if url and self._looks_like_company_website(url, company_name):
                        return url
                        
        except Exception:
            pass
            
        return None
    
    def _looks_like_company_website(self, url: str, company_name: str) -> bool:
        """Check if URL looks like the company's official website"""
        
        domain = urlparse(url).netloc.lower()
        company_lower = company_name.lower().replace(' ', '').replace('.', '')
        
        # Skip obvious non-company sites
        skip_domains = ['wikipedia', 'crunchbase', 'linkedin', 'facebook', 'twitter', 'instagram']
        if any(skip in domain for skip in skip_domains):
            return False
        
        # Check if company name appears in domain
        return company_lower in domain.replace('.', '').replace('-', '')
    
    def _crawl_website_content(self, website_url: str) -> Optional[str]:
        """Crawl website content, handling both static and dynamic sites"""
        
        try:
            # First try with requests (faster)
            response = requests.get(website_url, headers=self.headers, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Remove scripts, styles, etc.
            for element in soup(['script', 'style', 'nav', 'header', 'footer']):
                element.decompose()
            
            # Get clean text content
            content = soup.get_text(separator=' ', strip=True)
            
            # If content is too short or looks like JavaScript placeholder, try Playwright
            if len(content) < 500 or 'javascript' in content.lower() or 'loading' in content.lower():
                return self._crawl_with_playwright(website_url)
            
            return content[:10000]  # Limit content length
            
        except Exception:
            # Fallback to Playwright for JavaScript-heavy sites
            return self._crawl_with_playwright(website_url)
    
    def _crawl_with_playwright(self, website_url: str) -> Optional[str]:
        """Crawl website using Playwright for JavaScript sites"""
        
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            async def crawl():
                async with async_playwright() as p:
                    browser = await p.chromium.launch(headless=True)
                    context = await browser.new_context(
                        user_agent=self.headers['User-Agent']
                    )
                    
                    page = await context.new_page()
                    await page.goto(website_url, wait_until='networkidle', timeout=15000)
                    await page.wait_for_timeout(2000)
                    
                    content = await page.content()
                    await browser.close()
                    
                    soup = BeautifulSoup(content, 'html.parser')
                    
                    # Remove scripts, styles, etc.
                    for element in soup(['script', 'style', 'nav', 'header', 'footer']):
                        element.decompose()
                    
                    return soup.get_text(separator=' ', strip=True)[:10000]
            
            content = loop.run_until_complete(crawl())
            loop.close()
            return content
            
        except Exception:
            return None
    
    def _combine_search_results(self, results: List[Dict]) -> str:
        """Combine search results into a single content string"""
        
        combined_content = []
        
        for result in results[:5]:  # Limit to 5 results
            title = result.get('title', '')
            snippet = result.get('body', '')
            
            if title and snippet:
                combined_content.append(f"Title: {title}\nContent: {snippet}\n")
        
        return '\n'.join(combined_content)
    
    def _is_news_source(self, url: str) -> bool:
        """Check if URL is from a news source"""
        
        news_domains = [
            'techcrunch.com', 'venturebeat.com', 'businesswire.com', 'prnewswire.com',
            'reuters.com', 'bloomberg.com', 'wsj.com', 'forbes.com', 'fortune.com',
            'businessinsider.com', 'cnbc.com', 'marketwatch.com', 'yahoo.com/news',
            'google.com/news', 'news.yahoo.com'
        ]
        
        domain = urlparse(url).netloc.lower()
        return any(news_domain in domain for news_domain in news_domains)
    
    def _ai_extract_field_from_content(self, content: str, company_name: str, 
                                     field_name: str, description: str, 
                                     search_keywords: List[str], source: str) -> Dict[str, Any]:
        """Use AI to extract specific field from content"""
        
        prompt = f"""
        Extract specific information about a company from the provided content.
        
        Company: {company_name}
        Field to extract: {field_name}
        Description: {description}
        Keywords to look for: {', '.join(search_keywords)}
        Source: {source}
        
        Content (first 3000 chars):
        {content[:3000]}
        
        Find and extract the requested information. Be precise and factual.
        
        Return JSON:
        {{
            "found": true/false,
            "value": "extracted information or null if not found",
            "confidence": 0.0-1.0,
            "reasoning": "explanation of how you found this information",
            "context": "surrounding context where the information was found"
        }}
        
        IMPORTANT:
        - Only return found:true if you find specific, relevant information
        - Be precise with the extracted value
        - Include context to verify the information
        - If multiple values are found, choose the most recent or reliable one
        """
        
        try:
            response = self.llm.invoke(prompt)
            content_response = response.content if hasattr(response, 'content') else str(response)
            
            json_match = re.search(r'\{.*\}', content_response, re.DOTALL)
            if json_match:
                extraction_result = json.loads(json_match.group())
                extraction_result['source'] = source
                return extraction_result
            else:
                return {'found': False, 'value': None, 'source': source}
                
        except Exception as e:
            return {'found': False, 'value': None, 'source': source, 'error': str(e)}
    
    def generate_dynamic_table_columns(self, dynamic_fields: List[Dict[str, Any]]) -> List[str]:
        """Generate table column names based on dynamic fields"""
        
        base_columns = ['company_name', 'description', 'website', 'location']
        dynamic_columns = [field.get('field_name', '') for field in dynamic_fields if field.get('field_name')]
        
        return base_columns + dynamic_columns
    
    def format_company_for_table(self, company: Dict[str, Any], 
                                enrichment_result: Dict[str, Any] = None) -> Dict[str, Any]:
        """Format company data for dynamic table output"""
        
        table_row = {
            'company_name': company.get('name', ''),
            'description': company.get('description', '')[:100] + ('...' if len(company.get('description', '')) > 100 else ''),
            'website': company.get('website', ''),
            'location': company.get('location', '')
        }
        
        # Add dynamic fields
        if enrichment_result:
            extracted_data = enrichment_result.get('extracted_data', {})
            for field_name, value in extracted_data.items():
                table_row[field_name] = value if value is not None else ''
        
        return table_row


async def test_dynamic_extraction():
    """Test the dynamic data extraction system"""
    
    print("🧪 TESTING DYNAMIC DATA EXTRACTION SYSTEM")
    print("=" * 60)
    
    # Test query with specific data requests
    test_query = "Find Tel Aviv B2B SaaS companies and get their CEO names and revenue"
    
    extractor = DynamicDataExtractor()
    
    # Parse dynamic fields from query
    dynamic_fields = extractor.parse_dynamic_fields_from_query(test_query)
    
    if not dynamic_fields:
        print("❌ No dynamic fields parsed")
        return
    
    # Test with a known company
    test_company = "Monday.com"
    test_website = "https://monday.com"
    
    print(f"\n🔍 Testing extraction for: {test_company}")
    
    result = extractor.extract_dynamic_data_for_company(
        test_company, dynamic_fields, test_website
    )
    
    print(f"\n📊 EXTRACTION RESULTS:")
    print(f"   Company: {result['company_name']}")
    print(f"   Completeness: {result['completeness_score']:.2f}")
    print(f"   Successful fields: {result['successful_fields']}/{result['total_fields']}")
    
    for field_name, value in result['extracted_data'].items():
        status = "✅" if result['extraction_success'][field_name] else "❌"
        print(f"   {status} {field_name}: {value}")
    
    return result


if __name__ == "__main__":
    asyncio.run(test_dynamic_extraction())