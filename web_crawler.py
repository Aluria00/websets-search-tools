#!/usr/bin/env python3
"""
Web Crawler for Company Extraction
Fetches and parses company listing pages to extract actual company data
"""

import os
import re
import json
import time
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
from langchain_groq import ChatGroq

# Import Playwright crawler
try:
    from playwright_crawler import crawl_with_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    print("⚠️ Playwright not available - using requests-only crawling")

class CompanyWebCrawler:
    """Crawls web pages to extract company information"""
    
    def __init__(self):
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        if self.groq_api_key:
            self.llm = ChatGroq(
                model="llama3-8b-8192",
                api_key=self.groq_api_key,
                temperature=0.1
            )
        else:
            self.llm = None
            
        # Request headers to avoid being blocked
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        
    def should_crawl_url(self, url: str, title: str, snippet: str, query: str) -> Dict[str, Any]:
        """Determine if a URL is worth crawling for company data"""
        
        # High-value indicators
        high_value_indicators = [
            'top', 'best', 'list', 'companies', 'directory', 
            'startups', 'businesses', 'rankings', 'database'
        ]
        
        # Low-value indicators
        low_value_indicators = [
            'wikipedia', 'definition', 'what is', 'tutorial',
            'course', 'pdf', 'download', 'book'
        ]
        
        title_lower = title.lower()
        snippet_lower = snippet.lower()
        combined = f"{title_lower} {snippet_lower}"
        
        # Calculate score
        score = 0.0
        reasons = []
        
        # Check high-value indicators
        for indicator in high_value_indicators:
            if indicator in combined:
                score += 0.2
                reasons.append(f"Contains '{indicator}'")
                
        # Check low-value indicators
        for indicator in low_value_indicators:
            if indicator in combined:
                score -= 0.3
                reasons.append(f"Warning: Contains '{indicator}'")
                
        # Check domain reputation
        domain = urlparse(url).netloc
        trusted_domains = ['builtin.com', 'crunchbase.com', 'linkedin.com', 'angellist.com', 'f6s.com']
        if any(trusted in domain for trusted in trusted_domains):
            score += 0.5
            reasons.append(f"Trusted domain: {domain}")
            
        should_crawl = score > 0.3
        
        return {
            'should_crawl': should_crawl,
            'score': score,
            'reasons': reasons,
            'url': url,
            'title': title
        }
    
    def fetch_page_content(self, url: str) -> Optional[str]:
        """Fetch the HTML content of a page"""
        
        try:
            print(f"   🌐 Fetching: {url[:80]}...")
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            return response.text
            
        except requests.exceptions.RequestException as e:
            print(f"   ⚠️ Failed to fetch {url[:50]}: {str(e)[:50]}")
            return None
            
    def extract_companies_from_html(self, html: str, url: str, query: str) -> List[Dict[str, Any]]:
        """Extract company information from HTML content"""
        
        soup = BeautifulSoup(html, 'html.parser')
        companies = []
        
        # Strategy 1: Look for structured lists
        companies.extend(self._extract_from_lists(soup))
        
        # Strategy 2: Look for cards/articles
        companies.extend(self._extract_from_cards(soup))
        
        # Strategy 3: Use AI to extract if available
        if self.llm and len(companies) < 5:
            ai_companies = self._ai_extract_companies(html[:10000], query)  # Limit HTML size
            companies.extend(ai_companies)
        
        # Deduplicate by name
        seen_names = set()
        unique_companies = []
        for company in companies:
            name = company.get('name', '').strip()
            if name and name not in seen_names:
                seen_names.add(name)
                company['source_url'] = url
                unique_companies.append(company)
                
        return unique_companies[:20]  # Limit to top 20 companies
        
    def _extract_from_lists(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Extract companies from list structures"""
        
        companies = []
        
        # Look for lists with company-like content
        for list_elem in soup.find_all(['ul', 'ol', 'div'], class_=re.compile('list|companies|directory', re.I)):
            items = list_elem.find_all(['li', 'article', 'div'], limit=20)
            
            for item in items:
                # Look for company names in headings
                heading = item.find(['h1', 'h2', 'h3', 'h4', 'h5', 'a'])
                if heading:
                    name = heading.get_text(strip=True)
                    
                    # Basic validation
                    if self._is_valid_company_name(name):
                        company = {
                            'name': name,
                            'description': item.get_text(strip=True)[:200],
                            'extraction_method': 'list_structure'
                        }
                        
                        # Try to find website
                        link = item.find('a', href=re.compile('^https?://'))
                        if link:
                            company['website'] = link.get('href')
                            
                        companies.append(company)
                        
        return companies
        
    def _extract_from_cards(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Extract companies from card-like structures"""
        
        companies = []
        
        # Look for card patterns
        cards = soup.find_all(['div', 'article'], class_=re.compile('card|company|business|item', re.I))
        
        for card in cards[:20]:
            # Find the company name
            name_elem = card.find(['h2', 'h3', 'h4', 'a'], class_=re.compile('name|title|heading', re.I))
            
            if name_elem:
                name = name_elem.get_text(strip=True)
                
                if self._is_valid_company_name(name):
                    company = {
                        'name': name,
                        'description': card.get_text(strip=True)[:200],
                        'extraction_method': 'card_structure'
                    }
                    
                    # Look for location
                    location_elem = card.find(text=re.compile(r'\b(San Diego|Austin|New York|CA|TX|NY)\b', re.I))
                    if location_elem:
                        company['location'] = location_elem.strip()
                        
                    companies.append(company)
                    
        return companies
        
    def _ai_extract_companies(self, html_snippet: str, query: str) -> List[Dict[str, Any]]:
        """Use AI to extract companies from HTML with detailed information"""
        
        if not self.llm:
            return []
            
        # Clean HTML for AI processing
        soup = BeautifulSoup(html_snippet, 'html.parser')
        
        # Remove scripts and styles
        for script in soup(['script', 'style']):
            script.decompose()
            
        text_content = soup.get_text(separator='\n', strip=True)
        
        prompt = f"""Extract DETAILED company/organization information from this web page content:

Original Query: "{query}"

Web Page Content:
{text_content[:5000]}

EXTRACT COMPREHENSIVE INFORMATION about companies/organizations mentioned. Look for:
1. Company/fund names
2. Founder names and contact emails (look for patterns like name@domain.com)
3. Founding year or establishment date
4. Location/headquarters
5. Contact information (emails, phone numbers)
6. Key personnel (CEO, CTO, Managing Partners, etc.)
7. Investment focus or business model
8. Website URLs
9. Company descriptions and what they do

Return JSON array of organizations found:
[{{
    "name": "company/fund name",
    "description": "detailed description of what they do",
    "website": "company website URL if found",
    "location": "location/headquarters if mentioned",
    "founded_year": "founding year if mentioned or empty string",
    "founders": ["founder names if mentioned"],
    "founder_emails": ["founder emails if found - look for email patterns"],
    "key_personnel": {{"role": "name", "title": "position"}},
    "contact_info": {{"email": "contact@company.com", "phone": "if mentioned"}},
    "investment_focus": "investment areas if VC fund or business focus",
    "extraction_method": "ai_full_page"
}}]

IMPORTANT: 
- Extract ALL organizations mentioned in the content
- Look carefully for email addresses (patterns like founder@company.com)
- Search for founding dates, establishment years
- If this is about VC funds, extract investment focus and fund details
- For contact info, look for email patterns and phone numbers
- Include website URLs found in the content
- Return empty array [] if no organizations found
- Limit to 15 organizations maximum
"""
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            # Extract JSON array
            import re
            json_match = re.search(r'\[.*\]', content, re.DOTALL)
            if json_match:
                companies_data = json.loads(json_match.group())
                
                # Validate and clean data
                validated_companies = []
                for company in companies_data:
                    if (company.get('name') and 
                        len(company['name'].strip()) > 2 and
                        self._is_valid_company_name(company['name'])):
                        
                        # Clean and validate the data
                        company['extraction_method'] = 'ai_full_page'
                        company['name'] = company['name'].strip()
                        company['description'] = company.get('description', '').strip()[:500]
                        
                        # Ensure lists are actually lists
                        if not isinstance(company.get('founders', []), list):
                            company['founders'] = []
                        if not isinstance(company.get('founder_emails', []), list):
                            company['founder_emails'] = []
                        
                        # Ensure dicts are actually dicts
                        if not isinstance(company.get('key_personnel', {}), dict):
                            company['key_personnel'] = {}
                        if not isinstance(company.get('contact_info', {}), dict):
                            company['contact_info'] = {}
                        
                        validated_companies.append(company)
                        
                return validated_companies[:15]
                
        except json.JSONDecodeError as e:
            print(f"   ⚠️ AI extraction JSON error: {str(e)[:50]}")
        except Exception as e:
            print(f"   ⚠️ AI extraction failed: {str(e)[:50]}")
            
        return []
        
    def _is_valid_company_name(self, name: str) -> bool:
        """Check if a string is likely a company name"""
        
        if not name or len(name) < 2 or len(name) > 100:
            return False
            
        # Filter out navigation/generic terms - expanded list
        invalid_terms = [
            'home', 'about', 'contact', 'blog', 'news', 'search',
            'login', 'sign up', 'menu', 'navigation', 'footer',
            'previous', 'next', 'more', 'view all', 'see more',
            'jobs', 'companies', 'articles', 'tracker', 'remote',
            'benefits', 'employees', 'offices', 'add company',
            'add company profile', 'tech jobs', 'see our teams',
            'hiring now', 'top', 'list', 'directory', 'all',
            'network', 'investing', 'advisory', 'new page', 'loginaccount',
            'predicted', 'hacktrends', 'there', 'later', 'comments',
            'privacy', 'terms', 'cookies', 'subscribe', 'newsletter',
            'explore', 'discover', 'learn', 'resources', 'help',
            'support', 'faq', 'documentation', 'api', 'pricing'
        ]
        
        name_lower = name.lower().strip()
        
        # Check exact matches
        if name_lower in invalid_terms:
            return False
            
        # Check if it's just a number
        if name.strip().isdigit():
            return False
            
        # Check if it starts with common non-company patterns
        if any(name_lower.startswith(term) for term in ['top ', 'best ', 'list of ', 'directory of ']):
            return False
            
        # Should contain at least one letter
        if not re.search(r'[a-zA-Z]', name):
            return False
            
        # Should not be just a single common word
        single_word_rejects = ['software', 'technology', 'companies', 'startups', 'business']
        if name_lower in single_word_rejects:
            return False
            
        return True
        
    def crawl_search_results(self, search_results: List[Dict], query: str, max_pages: int = 3) -> List[Dict[str, Any]]:
        """Crawl search results and extract companies - enhanced with Playwright"""
        
        print(f"\n🕷️ WEB CRAWLER: Analyzing {len(search_results)} search results")
        
        # Check if we need JavaScript rendering for any results
        needs_js = self._check_for_js_sites(search_results)
        
        if PLAYWRIGHT_AVAILABLE and needs_js:
            print("   🎭 Detected JavaScript-heavy sites - using Playwright crawler")
            return crawl_with_playwright(search_results, query, max_pages)
        else:
            print("   📡 Using standard requests-based crawling")
            return self._crawl_with_requests(search_results, query, max_pages)
    
    def _check_for_js_sites(self, search_results: List[Dict]) -> bool:
        """Check if any results are from JavaScript-heavy sites"""
        
        js_domains = ['builtin.com', 'crunchbase.com', 'angellist.com', 'linkedin.com']
        
        for result in search_results:
            url = result.get('href', '') or result.get('url', '')
            if url:
                domain = urlparse(url).netloc
                if any(js_domain in domain for js_domain in js_domains):
                    return True
        return False
    
    def _crawl_with_requests(self, search_results: List[Dict], query: str, max_pages: int = 3) -> List[Dict[str, Any]]:
        """Original requests-based crawling method"""
        
        all_companies = []
        pages_crawled = 0
        
        # Evaluate each search result
        crawl_candidates = []
        for result in search_results:
            # Handle different formats from search results
            url = result.get('href', '') or result.get('url', '') or result.get('link', '')
            title = result.get('title', '')
            snippet = result.get('body', '') or result.get('snippet', '') or result.get('description', '')
            
            evaluation = self.should_crawl_url(url, title, snippet, query)
            if evaluation['should_crawl']:
                crawl_candidates.append(evaluation)
                
        # Sort by score
        crawl_candidates.sort(key=lambda x: x['score'], reverse=True)
        
        print(f"   📊 Found {len(crawl_candidates)} pages worth crawling")
        
        # Crawl top candidates
        for candidate in crawl_candidates[:max_pages]:
            url = candidate['url']
            title = candidate['title']
            
            print(f"\n   🔍 Crawling: {title[:60]}...")
            print(f"      Score: {candidate['score']:.2f}")
            print(f"      Reasons: {', '.join(candidate['reasons'][:3])}")
            
            # Fetch page content
            html = self.fetch_page_content(url)
            if html:
                # Extract companies
                companies = self.extract_companies_from_html(html, url, query)
                
                if companies:
                    print(f"      ✅ Extracted {len(companies)} companies")
                    for company in companies[:5]:  # Show first 5
                        print(f"         • {company['name']}")
                    
                    all_companies.extend(companies)
                else:
                    print(f"      ❌ No companies extracted")
                    
                pages_crawled += 1
                
                # Rate limiting
                time.sleep(1)
            
        print(f"\n📊 CRAWLER SUMMARY:")
        print(f"   Pages crawled: {pages_crawled}")
        print(f"   Total companies extracted: {len(all_companies)}")
        
        return all_companies


def test_crawler():
    """Test the web crawler with sample search results"""
    
    # Sample search results (as would come from DuckDuckGo)
    search_results = [
        {
            'title': 'Top San Diego, CA Software Companies 2025 | Built In',
            'href': 'https://builtin.com/san-diego/software',
            'body': 'Check out this list of the top Software companies in San Diego, CA.'
        },
        {
            'title': 'Top 10 Software Development Companies in San Diego',
            'href': 'https://example.com/software-companies',
            'body': 'Best software companies and startups in San Diego.'
        }
    ]
    
    query = "software companies san diego"
    
    # Create crawler
    crawler = CompanyWebCrawler()
    
    # Crawl and extract companies
    companies = crawler.crawl_search_results(search_results, query, max_pages=2)
    
    # Display results
    print("\n🏢 EXTRACTED COMPANIES:")
    for i, company in enumerate(companies[:10], 1):
        print(f"\n{i}. {company['name']}")
        if 'description' in company:
            print(f"   {company['description'][:100]}...")
        if 'website' in company:
            print(f"   🌐 {company['website']}")
        print(f"   📍 Extraction: {company['extraction_method']}")
        
    return companies


if __name__ == "__main__":
    test_crawler()