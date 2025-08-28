#!/usr/bin/env python3
"""
Enhanced Web Crawler with Playwright for JavaScript-heavy sites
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

class PlaywrightCrawler:
    """Enhanced crawler with JavaScript rendering capabilities"""
    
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
            
        # Request headers for fallback requests
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        
        # JavaScript-heavy sites that need Playwright
        self.js_sites = [
            'builtin.com', 'crunchbase.com', 'angellist.com', 
            'wellfound.com', 'glassdoor.com', 'linkedin.com'
        ]
        
    def needs_javascript(self, url: str) -> bool:
        """Determine if a URL needs JavaScript rendering"""
        domain = urlparse(url).netloc
        return any(js_site in domain for js_site in self.js_sites)
        
    async def fetch_with_playwright(self, url: str) -> Optional[str]:
        """Fetch page content with JavaScript rendering"""
        
        try:
            print(f"   🎭 Playwright: {url[:60]}...")
            
            async with async_playwright() as p:
                # Launch browser
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context(
                    user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
                )
                
                page = await context.new_page()
                
                # Navigate and wait for content
                await page.goto(url, wait_until='networkidle', timeout=15000)
                
                # Wait for potential dynamic content to load
                await page.wait_for_timeout(2000)
                
                # Get the rendered HTML
                html = await page.content()
                
                await browser.close()
                return html
                
        except Exception as e:
            print(f"   ⚠️ Playwright failed for {url[:50]}: {str(e)[:50]}")
            return None
            
    def fetch_with_requests(self, url: str) -> Optional[str]:
        """Fallback: fetch with regular requests"""
        
        try:
            print(f"   📡 Requests: {url[:60]}...")
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            return response.text
            
        except Exception as e:
            print(f"   ⚠️ Requests failed for {url[:50]}: {str(e)[:50]}")
            return None
            
    async def fetch_page_smart(self, url: str) -> Optional[str]:
        """Smart fetching: use Playwright for JS sites, requests for others"""
        
        if self.needs_javascript(url):
            return await self.fetch_with_playwright(url)
        else:
            return self.fetch_with_requests(url)
            
    def extract_companies_enhanced(self, html: str, url: str, query: str) -> List[Dict[str, Any]]:
        """Enhanced company extraction with better patterns"""
        
        soup = BeautifulSoup(html, 'html.parser')
        companies = []
        
        # Strategy 1: Built In specific patterns
        if 'builtin.com' in url:
            companies.extend(self._extract_builtin_companies(soup))
            
        # Strategy 2: Crunchbase patterns
        elif 'crunchbase.com' in url:
            companies.extend(self._extract_crunchbase_companies(soup))
            
        # Strategy 3: Generic structured data
        companies.extend(self._extract_generic_companies(soup))
        
        # Strategy 4: AI extraction if available and needed
        if self.llm and len(companies) < 5:
            ai_companies = self._ai_extract_companies(html[:15000], query)
            companies.extend(ai_companies)
        
        # Clean, validate, and deduplicate
        unique_companies = []
        seen_names = set()
        
        for company in companies:
            name = company.get('name', '').strip()
            if name and self._is_valid_company_name(name) and name not in seen_names:
                seen_names.add(name)
                company['source_url'] = url
                
                # Calculate validation score
                validation_score = self._calculate_validation_score(company, query)
                company['validation_score'] = validation_score
                
                # Add location and industry match flags
                company['location_match'] = bool(company.get('location'))
                company['industry_match'] = 'software' in company.get('description', '').lower()
                
                # Set status based on score
                if validation_score >= 0.6:
                    company['status'] = 'High Match'
                elif validation_score >= 0.3:
                    company['status'] = 'Partial Match'
                else:
                    company['status'] = 'Low Match'
                
                unique_companies.append(company)
        
        # Sort by validation score (best first)
        unique_companies.sort(key=lambda x: x.get('validation_score', 0), reverse=True)
                
        return unique_companies[:20]
        
    def _extract_builtin_companies(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Extract companies specifically from Built In pages"""
        
        companies = []
        
        # Look for company cards/items
        company_elements = soup.find_all(['div', 'article'], class_=re.compile('company|item|card', re.I))
        
        for elem in company_elements:
            # Look for company name in various positions
            name_elem = (
                elem.find('h2') or 
                elem.find('h3') or 
                elem.find('h4') or
                elem.find('a', {'data-company-name': True}) or
                elem.find(['a', 'span'], class_=re.compile('company.*name|name.*company', re.I))
            )
            
            if name_elem:
                raw_name = name_elem.get_text(strip=True)
                
                # Use centralized cleaning function
                name = self._clean_company_name(raw_name)
                
                if name and len(name) > 2:
                    # Get cleaner description
                    description = self._extract_clean_description(elem)
                    
                    company = {
                        'name': name,
                        'description': description[:300],
                        'extraction_method': 'builtin_specific'
                    }
                    
                    # Try to find website URL
                    website_link = elem.find('a', href=re.compile(r'^https?://'))
                    if website_link and 'builtin.com' not in website_link.get('href', ''):
                        company['website'] = website_link.get('href')
                    
                    # Try to find location with better logic
                    location = self._extract_location(elem, name)
                    if location:
                        company['location'] = location
                        
                    companies.append(company)
                    
        return companies
        
    def _extract_crunchbase_companies(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Extract companies from Crunchbase pages"""
        
        companies = []
        
        # Crunchbase uses specific data attributes
        company_elements = soup.find_all(['div', 'a'], attrs={'data-track-module': re.compile('.*company.*', re.I)})
        
        for elem in company_elements:
            name_elem = elem.find(['h2', 'h3', 'h4', 'span'])
            if name_elem:
                raw_name = name_elem.get_text(strip=True)
                name = self._clean_company_name(raw_name)
                
                if name:
                    # Get cleaner description
                    description = self._extract_clean_description(elem)
                    
                    company = {
                        'name': name,
                        'description': description[:300],
                        'extraction_method': 'crunchbase_specific'
                    }
                    
                    # Try to find website URL
                    website_link = elem.find('a', href=re.compile(r'^https?://'))
                    if website_link and 'crunchbase.com' not in website_link.get('href', ''):
                        company['website'] = website_link.get('href')
                    
                    # Try to extract location
                    location = self._extract_location(elem, name)
                    if location:
                        company['location'] = location
                    
                    companies.append(company)
                    
        return companies
        
    def _extract_generic_companies(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Generic company extraction for various sites"""
        
        companies = []
        
        # Look for headings that might be company names
        headings = soup.find_all(['h1', 'h2', 'h3', 'h4'], limit=50)
        
        for heading in headings:
            raw_name = heading.get_text(strip=True)
            
            # Clean the company name
            name = self._clean_company_name(raw_name)
            
            # Skip if it's clearly a page title or navigation
            if any(skip_word in name.lower() for skip_word in ['companies', 'top', 'best', 'list']):
                continue
                
            # Look for company indicators in surrounding text
            parent = heading.find_parent()
            if parent:
                # Get cleaner description
                description = self._extract_clean_description(parent)
                
                # Check if context suggests this is a company
                context_lower = description.lower()
                if any(indicator in context_lower for indicator in ['founded', 'employees', 'startup', 'inc', 'llc', 'corp', 'software', 'technology', 'company']):
                    company = {
                        'name': name,
                        'description': description[:300],
                        'extraction_method': 'generic_heading'
                    }
                    
                    # Try to find website URL
                    website_link = parent.find('a', href=re.compile(r'^https?://'))
                    if website_link:
                        href = website_link.get('href', '')
                        # Filter out internal links and common non-company sites
                        if not any(domain in href for domain in ['builtin.com', 'crunchbase.com', 'linkedin.com', 'facebook.com', 'twitter.com']):
                            company['website'] = href
                    
                    # Try to extract location
                    location = self._extract_location(parent, name)
                    if location:
                        company['location'] = location
                    
                    companies.append(company)
                    
        return companies
        
    def _clean_company_name(self, raw_name: str) -> str:
        """Clean company name by removing formatting artifacts and unwanted prefixes"""
        
        if not raw_name:
            return ""
            
        name = raw_name.strip()
        
        # Remove leading numbers and dots (e.g., "1. Bitcot" → "Bitcot")
        name = re.sub(r'^\d+\.\s*', '', name)
        
        # Remove other leading number patterns (e.g., "1 - Company" → "Company")
        name = re.sub(r'^\d+\s*[-–—]\s*', '', name)
        
        # Remove leading bullet points and similar
        name = re.sub(r'^[•·▪▫▸▹►▻▼▽◆◇◈]\s*', '', name)
        
        # Remove trailing rating patterns (e.g., "Company (4.5)" → "Company")
        name = re.sub(r'\s*\(\d+(\.\d+)?\)$', '', name)
        
        # Remove trailing view/see more patterns
        name = re.sub(r'\s*(view profile|see more|learn more|read more)$', '', name, flags=re.IGNORECASE)
        
        # Remove leading/trailing quotes
        name = name.strip('"\'`""''')
        
        # Clean up extra whitespace
        name = re.sub(r'\s+', ' ', name).strip()
        
        return name
        
    def _extract_clean_description(self, element) -> str:
        """Extract clean company description from HTML element"""
        
        # Get all text content
        full_text = element.get_text(separator=' ', strip=True)
        
        # Remove common artifacts
        clean_text = re.sub(r'(SaveSaved|CREATE JOB ALERT|SAVE|SAVED)', '', full_text, flags=re.IGNORECASE)
        clean_text = re.sub(r'\b(Hiring Now|See Our Teams|View Profile|Learn More)\b', '', clean_text, flags=re.IGNORECASE)
        clean_text = re.sub(r'\d+\s+(Offices|Employees|Benefits)', '', clean_text)
        clean_text = re.sub(r'(•|\|)\s*', ' • ', clean_text)  # Clean up bullet separators
        
        # Remove extra whitespace
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        
        # If description is still too generic or short, try to find specific company info
        if len(clean_text) < 50 or any(generic in clean_text.lower() for generic in ['explore top tech companies', 'location no results found']):
            # Look for more specific content like industry tags
            industry_tags = element.find_all(['span', 'div'], class_=re.compile('tag|industry|category', re.I))
            if industry_tags:
                tags = [tag.get_text(strip=True) for tag in industry_tags[:5]]
                clean_text = ' • '.join(tags)
        
        return clean_text or "Software company"
        
    def _extract_location(self, element, company_name: str) -> str:
        """Extract company location with improved logic"""
        
        # Look for location-specific patterns in element
        location_patterns = [
            r'\b(San Diego|Los Angeles|San Francisco|Austin|Seattle|New York|Boston|Denver|Chicago|Miami|Portland|Phoenix|San Antonio|Sacramento|Nashville|Salt Lake City|Las Vegas),?\s*(CA|TX|NY|WA|CO|IL|FL|OR|AZ|UT|NV|TN)?\b',
            r'\b(California|Texas|New York|Washington|Colorado|Illinois|Florida|Oregon|Arizona|Utah|Nevada|Tennessee)\b',
        ]
        
        text_content = element.get_text()
        
        for pattern in location_patterns:
            matches = re.findall(pattern, text_content, re.IGNORECASE)
            if matches:
                # Return the most specific match
                location = matches[0] if isinstance(matches[0], str) else ' '.join(matches[0]).strip()
                # Clean up the location
                location = re.sub(r'\s+', ' ', location).strip()
                if location and len(location) > 2:
                    return location
        
        return ""
    
    def _calculate_validation_score(self, company: Dict[str, Any], query: str) -> float:
        """Calculate validation score for a company based on query relevance"""
        
        score = 0.0
        name = company.get('name', '').lower()
        description = company.get('description', '').lower()
        location = company.get('location', '').lower()
        
        query_terms = query.lower().split()
        
        # Name relevance (40% weight)
        name_score = 0.0
        for term in query_terms:
            if term in name:
                name_score += 0.4
        
        # Description relevance (30% weight)  
        desc_score = 0.0
        for term in query_terms:
            if term in description:
                desc_score += 0.3
                
        # Location relevance (20% weight)
        loc_score = 0.0
        if any(term in location for term in query_terms):
            loc_score = 0.2
            
        # Quality indicators (10% weight)
        quality_score = 0.0
        if company.get('website'):
            quality_score += 0.05
        if len(description) > 50:
            quality_score += 0.05
            
        total_score = min(name_score + desc_score + loc_score + quality_score, 1.0)
        return round(total_score, 2)
        
    def _ai_extract_companies(self, html_snippet: str, query: str) -> List[Dict[str, Any]]:
        """Use AI to extract companies from HTML"""
        
        if not self.llm:
            return []
            
        # Clean HTML for AI processing
        soup = BeautifulSoup(html_snippet, 'html.parser')
        
        # Remove scripts, styles, navigation
        for element in soup(['script', 'style', 'nav', 'header', 'footer']):
            element.decompose()
            
        text_content = soup.get_text(separator='\n', strip=True)
        
        prompt = f"""
        Extract company names from this web page content.
        User query: "{query}"
        
        Content (first 2000 chars):
        {text_content[:2000]}
        
        Return JSON array of companies:
        [{{
            "name": "Exact Company Name",
            "description": "What they do (if mentioned)",
            "location": "City if mentioned"
        }}]
        
        Rules:
        - Only real company names, not generic terms
        - Skip navigation items like "Jobs", "About", "Contact"
        - Limit to 8 companies maximum
        - Be precise with company names
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            json_match = re.search(r'\[.*\]', content, re.DOTALL)
            if json_match:
                companies_data = json.loads(json_match.group())
                
                for company in companies_data:
                    company['extraction_method'] = 'ai_enhanced'
                    
                return companies_data[:8]
                
        except Exception as e:
            print(f"   ⚠️ AI extraction failed: {str(e)[:50]}")
            
        return []
        
    def _is_valid_company_name(self, name: str) -> bool:
        """Enhanced company name validation"""
        
        if not name or len(name) < 2 or len(name) > 120:
            return False
            
        # Comprehensive filter list
        invalid_patterns = [
            # Navigation and page elements
            r'^(home|about|contact|blog|news|search|login|sign up|menu|footer|header)$',
            # Page sections and content
            r'^(conclusion|categories|summary|overview|introduction|description)$',
            # Generic terms
            r'^(jobs|companies|articles|tracker|remote|benefits|employees|offices)$',
            # Call-to-action and UI elements
            r'^(add company|see more|view all|learn more|get started|create job alert|save|saved)$',
            # Numbers only
            r'^\d+$',
            # Common prefixes that indicate non-company content
            r'^(top|best|list of|directory of|guide to|how to)',
            # Single common words
            r'^(software|technology|business|startups|solutions|services|products)$',
            # Page navigation
            r'^(next|previous|back|forward|more|less|all|none)$',
            # Common web elements
            r'^(filter|sort|search|results|showing|page|of|total)$',
        ]
        
        name_clean = name.lower().strip()
        
        # Check exact matches against invalid patterns
        for pattern in invalid_patterns:
            if re.match(pattern, name_clean):
                return False
        
        # Additional checks for specific problematic patterns
        if any(term in name_clean for term in ['hiring now', 'job alert', 'create job', 'see our teams']):
            return False
            
        # Filter out pure navigation or action text
        if re.match(r'^(save|saved|create|add|view|see|learn|get|start|join|apply)(\s|$)', name_clean):
            return False
        
        # Filter out common webpage elements and non-company terms
        webpage_patterns = [
            r'tags?:',
            r'related posts?',
            r'recent posts?',
            r'latest news',
            r'author:',
            r'by [a-z]+ [a-z]+',  # By Author Name
            r'^[a-z]+ [a-z]+$',   # Just FirstName LastName (but not company names)
            r'step.by.step guide',
            r'.*development.*guide',
            r'.*: a .* guide',
            r'how to .*',
            r'guide to .*',
            r'.*tutorial$',
            # Additional webpage elements from recent results
            r'strictly necessary cookies',
            r'share or sale of personal data',
            r'cookie consent',
            r'privacy policy',
            r'terms of service',
            r'hr tech that drives.*',  # Description text, not company name
            r'.*(we are hiring|join us|careers).*',
            r'functional cookies',
            r'analytics cookies',
            r'marketing cookies',
            r'.*always active.*',
            r'.*these cookies.*',
            r'cookie notice',
        ]
        
        # Apply webpage pattern filtering with special handling for person names
        for pattern in webpage_patterns:
            if pattern == r'^[a-z]+ [a-z]+$':
                # Special handling for potential person names
                if re.search(pattern, name_clean, re.IGNORECASE):
                    # Allow if it contains company indicators
                    if not any(indicator in name_clean for indicator in ['labs', 'inc', 'corp', 'llc', 'ltd', 'group', 'systems', 'solutions', 'technologies', 'software', 'digital', 'street', 'ventures']):
                        # Check if it looks like a person name
                        if name.istitle() and len(name.split()) == 2:  # "John Smith" format
                            return False
            else:
                if re.search(pattern, name_clean, re.IGNORECASE):
                    return False
                
        # Must contain letters
        if not re.search(r'[a-zA-Z]', name):
            return False
        
        # Should not be all caps generic terms
        if name.isupper() and len(name) < 6 and name_clean in ['FAQ', 'API', 'SDK', 'CRM', 'ERP', 'SaaS']:
            return False
            
        return True
        
    async def crawl_search_results_async(self, search_results: List[Dict], query: str, max_pages: int = 3) -> List[Dict[str, Any]]:
        """Async crawling with Playwright support"""
        
        print(f"\n🎭 PLAYWRIGHT CRAWLER: Analyzing {len(search_results)} results")
        
        # Evaluate pages for crawling
        crawl_candidates = []
        for result in search_results:
            url = result.get('href', '') or result.get('url', '')
            title = result.get('title', '')
            snippet = result.get('body', '') or result.get('snippet', '')
            
            if url and title:
                score = self._calculate_page_score(url, title, snippet, query)
                if score > 0.3:
                    crawl_candidates.append({
                        'url': url,
                        'title': title,
                        'score': score,
                        'needs_js': self.needs_javascript(url)
                    })
                    
        # Sort by score
        crawl_candidates.sort(key=lambda x: x['score'], reverse=True)
        
        print(f"   📊 Found {len(crawl_candidates)} pages worth crawling")
        
        all_companies = []
        
        # Crawl pages
        for i, candidate in enumerate(crawl_candidates[:max_pages]):
            print(f"\n   🔍 Page {i+1}: {candidate['title'][:50]}...")
            print(f"      Score: {candidate['score']:.2f} | JS: {'Yes' if candidate['needs_js'] else 'No'}")
            
            # Fetch page content
            html = await self.fetch_page_smart(candidate['url'])
            
            if html:
                # Extract companies
                companies = self.extract_companies_enhanced(html, candidate['url'], query)
                
                if companies:
                    print(f"      ✅ Found {len(companies)} companies")
                    for company in companies[:3]:
                        print(f"         • {company['name']}")
                    all_companies.extend(companies)
                else:
                    print(f"      ❌ No companies found")
                    
            # Rate limiting
            await asyncio.sleep(1)
            
        print(f"\n📊 CRAWLING COMPLETE:")
        print(f"   Pages processed: {min(len(crawl_candidates), max_pages)}")
        print(f"   Companies extracted: {len(all_companies)}")
        
        return all_companies
        
    def _calculate_page_score(self, url: str, title: str, snippet: str, query: str) -> float:
        """Calculate how likely a page is to contain company listings"""
        
        score = 0.0
        combined = f"{title} {snippet}".lower()
        
        # High value indicators
        if any(term in combined for term in ['top', 'best', 'list', 'directory']):
            score += 0.4
            
        if any(term in combined for term in ['companies', 'startups', 'businesses']):
            score += 0.3
            
        # Domain reputation
        domain = urlparse(url).netloc
        trusted_domains = ['builtin.com', 'crunchbase.com', 'angellist.com', 'f6s.com']
        if any(trusted in domain for trusted in trusted_domains):
            score += 0.5
            
        # Query relevance
        query_terms = query.lower().split()
        matching_terms = sum(1 for term in query_terms if term in combined)
        score += (matching_terms / len(query_terms)) * 0.3
        
        return min(score, 1.0)


# Sync wrapper for the async crawler
def crawl_with_playwright(search_results: List[Dict], query: str, max_pages: int = 3) -> List[Dict[str, Any]]:
    """Synchronous wrapper for async Playwright crawler"""
    
    crawler = PlaywrightCrawler()
    
    # Run async crawler
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        companies = loop.run_until_complete(
            crawler.crawl_search_results_async(search_results, query, max_pages)
        )
        return companies
    finally:
        loop.close()


async def test_playwright_crawler():
    """Test the Playwright crawler"""
    
    from duckduckgo_search import DDGS
    
    query = "software companies san diego"
    
    # Get search results
    with DDGS() as ddgs:
        search_results = list(ddgs.text(query, max_results=3))
    
    print(f"🔍 Testing with {len(search_results)} search results")
    
    # Test crawler
    crawler = PlaywrightCrawler()
    companies = await crawler.crawl_search_results_async(search_results, query, max_pages=2)
    
    print(f"\n🏢 FINAL RESULTS: {len(companies)} companies")
    
    for i, company in enumerate(companies[:5], 1):
        print(f"\n{i}. {company['name']}")
        print(f"   📝 {company.get('description', '')[:100]}...")
        print(f"   🔧 Method: {company.get('extraction_method', 'unknown')}")
        
    return companies


if __name__ == "__main__":
    asyncio.run(test_playwright_crawler())