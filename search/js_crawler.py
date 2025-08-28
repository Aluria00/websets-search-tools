"""
JavaScript-aware crawler using Playwright for dynamic content extraction
"""

import asyncio
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import logging
from playwright.async_api import async_playwright, Page, Browser
from bs4 import BeautifulSoup
import hashlib
import json
from pathlib import Path
from datetime import datetime, timedelta
from urllib.parse import urlparse
import aiohttp
from app.config import config

@dataclass
class JSCrawlConfig:
    """Configuration for JavaScript crawling"""
    headless: bool = True
    timeout: int = 30000  # 30 seconds
    wait_for_selector: Optional[str] = None
    wait_for_load_state: str = 'networkidle'
    viewport: Dict[str, int] = None
    user_agent: Optional[str] = None
    
    def __post_init__(self):
        if not self.viewport:
            self.viewport = {'width': 1920, 'height': 1080}
        if not self.user_agent:
            self.user_agent = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'

class JavaScriptCrawler:
    """Crawler that can handle JavaScript-rendered content"""
    
    def __init__(self, cache_dir: str = "cache/js"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.browser: Optional[Browser] = None
        self.playwright = None
        self.logger = logging.getLogger(__name__)
        
        # Domain-specific configurations
        self.domain_configs = {
            'ycombinator.com': JSCrawlConfig(
                wait_for_selector='.companies-list, .company-card, .company-row, [data-company]',
                wait_for_load_state='networkidle'
            ),
            'linkedin.com': JSCrawlConfig(
                wait_for_selector='.job-card, .company-result',
                wait_for_load_state='domcontentloaded'
            ),
            'angel.co': JSCrawlConfig(
                wait_for_selector='.startup-card, .company-listing',
                wait_for_load_state='networkidle'
            ),
            'crunchbase.com': JSCrawlConfig(
                wait_for_selector='.entity-card, .company-result',
                wait_for_load_state='networkidle'
            ),
            'default': JSCrawlConfig()
        }
        self.use_firecrawl = config.USE_FIRECRAWL_DEFAULT and bool(config.FIRECRAWL_API_KEY)
        self.firecrawl_only = config.FIRECRAWL_ONLY and bool(config.FIRECRAWL_API_KEY)
    
    async def initialize(self):
        """Initialize Playwright and browser"""
        if not self.playwright:
            self.playwright = await async_playwright().start()
            self.browser = await self.playwright.chromium.launch(
                headless=True,
                args=['--no-sandbox', '--disable-setuid-sandbox']
            )
            self.logger.info("Playwright browser initialized")
    
    async def close(self):
        """Close browser and Playwright"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
            self.logger.info("Playwright browser closed")
    
    async def crawl_with_js(self, url: str, config: Optional[JSCrawlConfig] = None) -> Optional[str]:
        """Crawl a URL using JavaScript rendering"""
        
        # Check cache first
        cached_content = await self._get_cached_content(url)
        if cached_content:
            self.logger.debug(f"Using cached JS content for {url}")
            return cached_content
        
        # Use domain-specific config or default
        if not config:
            domain = self._extract_domain(url)
            config = self.domain_configs.get(domain, self.domain_configs['default'])
        
        # Prefer Firecrawl if enabled
        if self.use_firecrawl:
            fc_html = await self._firecrawl_fetch_html(url)
            if fc_html and not self._looks_like_interstitial(fc_html):
                await self._cache_content(url, fc_html)
                return fc_html
            elif fc_html:
                self.logger.info("Detected interstitial from Firecrawl; skipping cache and trying fallback")
                if self.firecrawl_only:
                    return None

        if self.firecrawl_only:
            return None

        try:
            await self.initialize()
            
            # Create new page
            page = await self.browser.new_page(
                viewport=config.viewport,
                user_agent=config.user_agent
            )

            # Block heavy/trackers to speed up and reduce breakage
            await self._configure_routing(page)
            
            # Navigate to URL
            self.logger.info(f"Loading {url} with JavaScript...")
            await self._retry_navigation(page, url, config)
            
            # Wait for specific selectors if configured
            if config.wait_for_selector:
                try:
                    await page.wait_for_selector(config.wait_for_selector, timeout=12000)
                    self.logger.debug(f"Found selector: {config.wait_for_selector}")
                except:
                    self.logger.warning(f"Selector not found: {config.wait_for_selector}")
            
            # Additional wait for dynamic content
            await self._progressive_wait(page)
            
            # Get page content
            content = await page.content()
            if self._looks_like_interstitial(content):
                self.logger.info("Detected interstitial after JS render; skipping cache")
                await page.close()
                return None
            
            # Cache the content
            await self._cache_content(url, content)
            
            await page.close()
            return content
            
        except Exception as e:
            self.logger.error(f"JS crawl failed for {url}: {e}")
            return None

    def _looks_like_interstitial(self, html: str) -> bool:
        """Heuristics to detect bot/verify interstitials to skip bad pages."""
        text = (html or '').lower()
        patterns = [
            'just a moment',
            'verify you are a human',
            'we must verify your session',
            'are you a robot',
            'unusual traffic',
            'access denied',
            'captcha',
            'please enable javascript to continue'
        ]
        return any(p in text for p in patterns)

    async def _firecrawl_fetch_html(self, url: str) -> Optional[str]:
        """Fetch rendered HTML via Firecrawl if configured."""
        if not (config.FIRECRAWL_API_KEY and config.FIRECRAWL_BASE_URL):
            return None
        api = config.FIRECRAWL_BASE_URL.rstrip('/') + '/v1/crawl'
        headers = {
            'Authorization': f'Bearer {config.FIRECRAWL_API_KEY}',
            'Content-Type': 'application/json'
        }
        payload = {
            'url': url,
            'render': True,
            'waitUntil': 'networkidle',
            'timeout': config.FIRECRAWL_TIMEOUT_SEC * 1000
        }
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=config.FIRECRAWL_TIMEOUT_SEC + 5)) as session:
                async with session.post(api, headers=headers, json=payload) as resp:
                    if resp.status != 200:
                        self.logger.debug(f"Firecrawl non-200 ({resp.status}) for {url}")
                        return None
                    data = await resp.json()
                    # Expect either 'html' or 'content' field depending on provider
                    html = data.get('html') or data.get('content')
                    return html
        except Exception as e:
            self.logger.debug(f"Firecrawl fetch failed for {url}: {e}")
            return None
    
    async def extract_yc_companies(self, url: str) -> List[Dict[str, Any]]:
        """Special extractor for YC companies page"""
        
        companies = []
        
        try:
            await self.initialize()
            
            page = await self.browser.new_page()
            await page.goto(url, wait_until='networkidle')
            
            # Wait for companies to load
            await page.wait_for_selector('.company-row, .company-card, [data-company], .companies-list', timeout=10000)
            
            # Try multiple extraction methods
            
            # Method 1: Extract using JavaScript evaluation
            companies_data = await page.evaluate('''
                () => {
                    const companies = [];
                    
                    // Try different selectors
                    const companyElements = document.querySelectorAll(
                        '.company-row, .company-card, [data-company], .company-item'
                    );
                    
                    companyElements.forEach(el => {
                        const company = {
                            name: el.querySelector('.company-name, h3, h4, .name')?.innerText || '',
                            description: el.querySelector('.company-description, .description, .tagline')?.innerText || '',
                            batch: el.querySelector('.batch, .company-batch')?.innerText || '',
                            location: el.querySelector('.location, .company-location')?.innerText || '',
                            url: el.querySelector('a')?.href || ''
                        };
                        
                        if (company.name) {
                            companies.push(company);
                        }
                    });
                    
                    // Also try to get from window object if available
                    if (window.companies) {
                        window.companies.forEach(c => {
                            companies.push({
                                name: c.name || '',
                                description: c.description || '',
                                batch: c.batch || '',
                                location: c.location || '',
                                url: c.url || ''
                            });
                        });
                    }
                    
                    return companies;
                }
            ''')
            
            if companies_data:
                companies.extend(companies_data)
            
            # Method 2: Parse HTML with BeautifulSoup as fallback
            if not companies:
                content = await page.content()
                soup = BeautifulSoup(content, 'html.parser')
                
                # Try to find company elements
                company_elements = soup.select('.company-row, .company-card, [data-company]')
                
                for element in company_elements:
                    company = {
                        'name': self._extract_text(element, '.company-name, h3, .name'),
                        'description': self._extract_text(element, '.company-description, .description'),
                        'batch': self._extract_text(element, '.batch, .company-batch'),
                        'location': self._extract_text(element, '.location, .company-location'),
                        'url': self._extract_url(element)
                    }
                    
                    if company['name']:
                        companies.append(company)
            
            await page.close()
            
            self.logger.info(f"Extracted {len(companies)} YC companies")
            return companies
            
        except Exception as e:
            self.logger.error(f"Failed to extract YC companies: {e}")
            return []
    
    async def extract_dynamic_content(self, url: str, selectors: Dict[str, str]) -> Dict[str, Any]:
        """Extract content from JavaScript-rendered page using selectors"""
        
        content_html = await self.crawl_with_js(url)
        if not content_html:
            return {}
        
        soup = BeautifulSoup(content_html, 'html.parser')
        extracted = {}
        
        for field, selector in selectors.items():
            value = self._extract_text_by_selector(soup, selector)
            if value:
                extracted[field] = value
        
        return extracted
    
    def _extract_text(self, element, selector: str) -> str:
        """Extract text from element using selector"""
        for sel in selector.split(','):
            found = element.select_one(sel.strip())
            if found:
                return found.get_text().strip()
        return ''
    
    def _extract_url(self, element) -> str:
        """Extract URL from element"""
        link = element.find('a')
        if link and link.get('href'):
            return link['href']
        return ''
    
    def _extract_text_by_selector(self, soup: BeautifulSoup, selector: str) -> str:
        """Extract text using CSS selector"""
        if not selector:
            return ""
        
        for sel in selector.split(','):
            try:
                elements = soup.select(sel.strip())
                if elements:
                    return elements[0].get_text().strip()
            except:
                continue
        
        return ""
    
    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL"""
        return urlparse(url).netloc.replace('www.', '')
    
    async def _get_cached_content(self, url: str) -> Optional[str]:
        """Get cached content if available and recent"""
        
        url_hash = hashlib.md5(url.encode()).hexdigest()
        cache_file = self.cache_dir / f"{url_hash}.html"
        
        if cache_file.exists():
            # Check if cache is recent (within 24 hours)
            mtime = datetime.fromtimestamp(cache_file.stat().st_mtime)
            if datetime.now() - mtime < timedelta(hours=24):
                with open(cache_file, 'r', encoding='utf-8') as f:
                    return f.read()
        
        return None
    
    async def _cache_content(self, url: str, content: str):
        """Cache crawled content"""
        
        url_hash = hashlib.md5(url.encode()).hexdigest()
        cache_file = self.cache_dir / f"{url_hash}.html"
        
        with open(cache_file, 'w', encoding='utf-8') as f:
            f.write(content)

    async def _configure_routing(self, page: Page):
        """Block non-essential resources and tracking domains."""
        blocked_resource_types = {"image", "media", "font"}
        blocked_domains = {
            "googletagmanager.com",
            "google-analytics.com",
            "doubleclick.net",
            "facebook.net",
        }

        async def route_handler(route):
            try:
                request = route.request
                url = request.url
                if request.resource_type in blocked_resource_types:
                    return await route.abort()
                parsed = urlparse(url)
                if any(dom in parsed.netloc for dom in blocked_domains):
                    return await route.abort()
                return await route.continue_()
            except Exception:
                try:
                    await route.continue_()
                except Exception:
                    pass

        await page.route("**/*", route_handler)

    async def _retry_navigation(self, page: Page, url: str, config: JSCrawlConfig):
        """Navigate with retries and adaptive wait strategies."""
        wait_strategies = [
            config.wait_for_load_state,
            'domcontentloaded',
            'load',
        ]
        timeouts = [config.timeout, int(config.timeout * 1.25), int(config.timeout * 1.5)]

        last_error: Optional[Exception] = None
        for wait_state in wait_strategies:
            for timeout in timeouts:
                try:
                    await page.goto(url, wait_until=wait_state, timeout=timeout)
                    return
                except Exception as e:
                    last_error = e
                    self.logger.debug(f"goto failed (wait_until={wait_state}, timeout={timeout}): {e}")
                    # Small backoff
                    await page.wait_for_timeout(500)
        # Final attempt: try without waiting
        try:
            await page.goto(url, timeout=max(timeouts))
        except Exception:
            if last_error:
                raise last_error
            raise

    async def _progressive_wait(self, page: Page):
        """Perform progressive waits including scrolling to trigger lazy loads."""
        try:
            # Small initial wait
            await page.wait_for_timeout(1000)
            # Scroll chunks
            for _ in range(3):
                await page.evaluate("window.scrollBy(0, document.body.scrollHeight / 3)")
                await page.wait_for_timeout(500)
            # Final settle
            await page.wait_for_timeout(500)
        except Exception:
            # Best-effort; ignore
            pass

# Test function
async def test_js_crawler():
    """Test the JavaScript crawler with YC companies"""
    
    crawler = JavaScriptCrawler()
    
    try:
        # Test YC companies page
        print("Testing YC companies page...")
        url = "https://www.ycombinator.com/companies"
        
        # Extract companies
        companies = await crawler.extract_yc_companies(url)
        
        print(f"\nFound {len(companies)} companies:")
        for i, company in enumerate(companies[:5], 1):
            print(f"\n{i}. {company['name']}")
            print(f"   Description: {company['description'][:100]}...")
            print(f"   Batch: {company['batch']}")
            print(f"   Location: {company['location']}")
        
        # Test with batch parameter
        print("\n\nTesting YC W24 batch...")
        url_w24 = "https://www.ycombinator.com/companies?batch=w24"
        companies_w24 = await crawler.extract_yc_companies(url_w24)
        print(f"Found {len(companies_w24)} companies in W24 batch")
        
    finally:
        await crawler.close()

if __name__ == "__main__":
    asyncio.run(test_js_crawler())