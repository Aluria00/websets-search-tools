import asyncio
import aiohttp
import aiofiles
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse, parse_qs
from bs4 import BeautifulSoup, Comment
import re
import json
from datetime import datetime, timedelta
import hashlib
import logging
from pathlib import Path
from search.query_intelligence import QueryIntent, QueryCategory
from search.dynamic_source_discovery import DynamicSource
from search.js_crawler import JavaScriptCrawler, JSCrawlConfig
import time
import random
from app.config import config

@dataclass
class CrawlResult:
    url: str
    title: str
    content: str
    metadata: Dict[str, Any]
    timestamp: datetime
    relevance_score: float
    extracted_entities: Dict[str, List[str]] = field(default_factory=dict)
    links: List[str] = field(default_factory=list)

@dataclass
class CrawlJob:
    source: DynamicSource
    intent: QueryIntent
    max_pages: int
    max_depth: int
    discovered_urls: Set[str] = field(default_factory=set)
    crawled_urls: Set[str] = field(default_factory=set)
    failed_urls: Set[str] = field(default_factory=set)

class FocusedCrawler:
    def __init__(self, max_concurrent: int = 5, cache_dir: str = "cache", use_js_rendering: bool = True):
        self.max_concurrent = max_concurrent
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
        # Default to Firecrawl/JS rendering if configured
        self.use_js_rendering = use_js_rendering or config.USE_FIRECRAWL_DEFAULT
        
        # Initialize JS crawler if enabled
        self.js_crawler = JavaScriptCrawler() if use_js_rendering else None
        
        # Domains that require JavaScript rendering
        self.js_required_domains = {
            'ycombinator.com',
            'linkedin.com',
            'angel.co',
            'crunchbase.com',
            'producthunt.com'
        }
        
        # Rate limiting settings
        self.rate_limits = {
            'crunchbase.com': 2.0,
            'linkedin.com': 3.0,
            'angel.co': 1.5,
            'default': 1.0
        }
        
        # Domain-specific selectors for content extraction
        self.content_selectors = self._build_content_selectors()
        
        # Session configuration
        self.session_config = {
            'timeout': aiohttp.ClientTimeout(total=30, connect=10),
            'headers': {
                'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
            }
        }

    def _build_content_selectors(self) -> Dict[str, Dict[str, str]]:
        """Build enhanced domain-specific CSS selectors for content extraction"""
        return {
            'crunchbase.com': {
                'title': 'h1[data-cy="entity-name"], .profile-header h1, .profile-section h1, h1',
                'description': '.description-content, .overview-content, .company-description, .description',
                'location': '.location-section, [data-cy="location"], .location, .headquarters',
                'industry': '.category-list, [data-cy="categories"], .industries, .category',
                'funding': '.funding-rounds-section, .funding-total, .total-funding',
                'employees': '.employees-section, [data-cy="employee-count"], .employee-count',
                'website': '.website-link, [data-cy="website"]',
                'content': '.company-description, .overview-content, .profile-section'
            },
            'linkedin.com': {
                'title': '.job-title, .company-name, h1, .org-top-card-summary__title',
                'company': '.company-name, .sub-nav-cta__optional-url, .org-top-card-summary__title',
                'location': '.job-location, .location, .org-top-card-summary__headquarter',
                'description': '.job-description, .company-overview, .org-description__content',
                'industry': '.company-industry, .org-top-card-summary__industry',
                'content': '.job-description, .org-description__content'
            },
            'angel.co': {
                'title': '.startup-link, .company-name, h1, .company_name',
                'description': '.pitch, .company-description, .startup_summary',
                'location': '.location, .startup-location, .company_location',
                'stage': '.company-stage, .stage',
                'employees': '.company-size, .company_size',
                'content': '.pitch, .company-description, .startup_summary'
            },
            'ycombinator.com': {
                'title': '.company-name, h1, .company_name, .company-card h3, .company-row .name',
                'description': '.company-description, .company_description, .company-one-liner, .company-row .description',
                'batch': '.batch-name, .batch, .company-batch, .company-row .batch',
                'founders': '.founder-info, .founders, .company-row .founders',
                'content': '.company-description, .company_description, .company-one-liner, .company-card, .company-row',
                'location': '.company-location, .location, .company-row .location',
                'industry': '.company-industry, .tags, .company-row .tags'
            },
            'techcrunch.com': {
                'title': 'h1.entry-title, h1, .article-title, .post-title',
                'content': '.entry-content, .article-content, .post-content, .article-body',
                'author': '.author, .byline, .article-author',
                'date': '.wp-block-post-date, .article-meta time, .post-date',
                'summary': '.article-excerpt, .post-excerpt'
            },
            'producthunt.com': {
                'title': '[data-test="product-name"], .productItem_name, h1, .product-name',
                'description': '[data-test="product-description"], .productItem_tagline, .product-tagline',
                'content': '.product-description, .productItem_description',
                'maker': '.productItem_maker, .maker'
            },
            'news.ycombinator.com': {
                'title': '.titleline a, .storylink, .athing .title a',
                'score': '.score, .points',
                'comments': '.subtext a:last-child',
                'content': '.comment, .toptext, .c00'
            },
            'github.com': {
                'title': '.js-repo-name, h1, .repository-name, [itemprop="name"]',
                'description': '[itemprop="about"], .repository-description, .f4',
                'language': '.language-color, .repo-language-color, [itemprop="programmingLanguage"]',
                'stars': '#repo-stars-counter-star, .starring-container .social-count',
                'content': '.readme, .markdown-body, .Box-body'
            },
            'default': {
                'title': 'h1, .title, .headline, title, h2',
                'description': '.description, .summary, .excerpt, .intro, .lead, .subtitle',
                'content': '.content, .main-content, article, .post-content, .entry-content, main, .body, .text'
            }
        }

    async def crawl_sources(self, sources: List[DynamicSource], intent: QueryIntent) -> List[CrawlResult]:
        """Crawl multiple sources with intelligent prioritization"""
        
        # Create crawl jobs
        jobs = [
            CrawlJob(
                source=source,
                intent=intent,
                max_pages=min(source.estimated_results, 3),  # Much lower limit per source
                max_depth=0  # Force depth=0 for Firecrawl-only mode
            )
            for source in sources
        ]
        
        # Sort jobs by priority
        jobs.sort(key=lambda j: j.source.crawl_priority, reverse=True)
        
        all_results = []
        
        try:
            # Initialize JS crawler if needed (Firecrawl-only mode preferred)
            if self.js_crawler:
                await self.js_crawler.initialize()
            
            async with aiohttp.ClientSession(**self.session_config) as session:
                # Process jobs with concurrency control
                semaphore = asyncio.Semaphore(self.max_concurrent)
                
                tasks = [
                    self._crawl_job(session, job, semaphore)
                    for job in jobs
                ]
                
                job_results = await asyncio.gather(*tasks, return_exceptions=True)
                
                for results in job_results:
                    if isinstance(results, Exception):
                        logging.error(f"Crawl job failed: {results}")
                        continue
                    all_results.extend(results)
        
        finally:
            # Clean up JS crawler
            if self.js_crawler:
                await self.js_crawler.close()
        
        # Filter and rank results by relevance
        filtered_results = self._filter_and_rank_results(all_results, intent)
        
        return filtered_results

    async def _crawl_job(self, session: aiohttp.ClientSession, job: CrawlJob, semaphore: asyncio.Semaphore) -> List[CrawlResult]:
        """Crawl a single source job"""
        
        results = []
        
        # Start with the primary URL
        job.discovered_urls.add(job.source.url)
        
        depth = 0
        while depth <= job.max_depth and len(results) < job.max_pages:
            current_level_urls = list(job.discovered_urls - job.crawled_urls - job.failed_urls)
            
            if not current_level_urls:
                break
            
            # Limit URLs per depth level
            current_level_urls = current_level_urls[:min(10, job.max_pages - len(results))]
            
            # Crawl URLs at current depth
            depth_results = await self._crawl_urls(session, current_level_urls, job, semaphore)
            results.extend(depth_results)
            
            # Discover new URLs from crawled pages if we need more depth
            if depth < job.max_depth:
                for result in depth_results:
                    new_urls = self._extract_relevant_links(result, job.intent, job.source.domain)
                    job.discovered_urls.update(new_urls[:5])  # Limit new URLs per page
            
            depth += 1
        
        logging.info(f"Crawled {len(results)} pages from {job.source.domain}")
        return results

    async def _crawl_urls(self, session: aiohttp.ClientSession, urls: List[str], job: CrawlJob, semaphore: asyncio.Semaphore) -> List[CrawlResult]:
        """Crawl multiple URLs concurrently"""
        
        tasks = [
            self._crawl_single_url(session, url, job, semaphore)
            for url in urls
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        crawl_results = []
        for result in results:
            if isinstance(result, Exception):
                logging.warning(f"Failed to crawl URL: {result}")
                continue
            if result:
                crawl_results.append(result)
        
        return crawl_results

    async def _crawl_single_url(self, session: aiohttp.ClientSession, url: str, job: CrawlJob, semaphore: asyncio.Semaphore) -> Optional[CrawlResult]:
        """Crawl a single URL with rate limiting and error handling"""
        
        async with semaphore:
            try:
                # Rate limiting
                domain = urlparse(url).netloc.replace('www.', '')
                delay = self.rate_limits.get(domain, self.rate_limits['default'])
                await asyncio.sleep(delay + random.uniform(0, 0.5))
                
                # Check cache first
                cached_result = await self._get_cached_result(url)
                if cached_result:
                    return cached_result
                
                # Determine if JS rendering is needed
                needs_js = self._needs_js_rendering(domain)
                
                if needs_js and self.js_crawler:
                    # Use JavaScript rendering for dynamic content
                    logging.info(f"Using JS rendering for {domain}")
                    content = await self._crawl_with_js(url, domain)
                    # Skip fallback - use Firecrawl-only for better quality
                    if not content:
                        logging.info(f"Firecrawl failed for {url}, skipping")
                        job.failed_urls.add(url)
                        return None
                else:
                    # Use Firecrawl for all domains now to ensure consistent quality
                    logging.info(f"Using Firecrawl for {domain}")
                    content = await self._crawl_with_js(url, domain)
                    if not content:
                        logging.info(f"Firecrawl failed for {url}, skipping")
                        job.failed_urls.add(url)
                        return None
                
                job.crawled_urls.add(url)
                
                # Interstitial detection: skip parsing low-value guarded pages
                if self._looks_like_interstitial(content):
                    logging.info(f"Skipping interstitial content from {domain}")
                    job.failed_urls.add(url)
                    return None

                # Parse and extract content
                result = await self._parse_content(url, content, job.intent, job.source.domain)
                
                # Cache result
                if result:
                    await self._cache_result(result)
                
                return result
                
            except Exception as e:
                logging.warning(f"Failed to crawl {url}: {e}")
                job.failed_urls.add(url)
                return None

    def _looks_like_interstitial(self, html: str) -> bool:
        if not html:
            return False
        text = html.lower()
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
    
    def _needs_js_rendering(self, domain: str) -> bool:
        """Check if domain requires JavaScript rendering"""
        return any(js_domain in domain for js_domain in self.js_required_domains)
    
    async def _crawl_with_js(self, url: str, domain: str) -> Optional[str]:
        """Crawl URL using JavaScript rendering"""
        
        try:
            # Special handling for YC companies
            if 'ycombinator.com' in domain and '/companies' in url:
                # Extract companies and format as HTML for parsing
                companies = await self.js_crawler.extract_yc_companies(url)
                if companies:
                    # Convert to HTML format for parsing
                    html = self._companies_to_html(companies)
                    return html
            
            # General JS crawling
            # Retry JS crawl a few times with small backoff
            last_error: Optional[Exception] = None
            for attempt in range(3):
                content = await self.js_crawler.crawl_with_js(url)
                if content:
                    return content
                await asyncio.sleep(0.5 * (attempt + 1))
            return None
            
        except Exception as e:
            logging.error(f"JS crawl failed for {url}: {e}")
            return None

    async def _http_fetch_with_retries(self, session: aiohttp.ClientSession, url: str) -> Optional[str]:
        """Fetch URL with HTTP using retries, handling common transient failures."""
        for attempt in range(3):
            try:
                async with session.get(url, allow_redirects=True) as response:
                    if response.status == 200:
                        return await response.text()
                    # Retry on 5xx or common transient status codes
                    if response.status in {500, 502, 503, 504, 522, 524}:
                        await asyncio.sleep(0.5 * (attempt + 1))
                        continue
                    return None
            except Exception as e:
                logging.debug(f"HTTP fetch attempt {attempt+1} failed for {url}: {e}")
                await asyncio.sleep(0.5 * (attempt + 1))
        return None
    
    def _companies_to_html(self, companies: List[Dict[str, Any]]) -> str:
        """Convert company data to HTML format for parsing"""
        
        html_parts = ['<html><body>']
        
        for company in companies:
            html_parts.append('<div class="company-row">')
            html_parts.append(f'<h3 class="company-name">{company.get("name", "")}</h3>')
            html_parts.append(f'<p class="company-description">{company.get("description", "")}</p>')
            html_parts.append(f'<span class="batch">{company.get("batch", "")}</span>')
            html_parts.append(f'<span class="location">{company.get("location", "")}</span>')
            if company.get('url'):
                html_parts.append(f'<a href="{company["url"]}">Link</a>')
            html_parts.append('</div>')
        
        html_parts.append('</body></html>')
        return ''.join(html_parts)

    async def _parse_content(self, url: str, html_content: str, intent: QueryIntent, domain: str) -> Optional[CrawlResult]:
        """Parse HTML content and extract relevant information"""
        
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Remove unwanted elements
            self._clean_soup(soup)
            
            # Get domain-specific selectors
            selectors = self.content_selectors.get(domain, self.content_selectors['default'])
            
            # Extract core fields
            title = self._extract_text_by_selector(soup, selectors.get('title', 'h1, title'))
            content = self._extract_content(soup, selectors, intent)
            
            if not title and not content:
                return None
            
            # Extract metadata
            metadata = self._extract_metadata(soup, selectors, domain)
            
            # Extract entities relevant to the query
            entities = self._extract_entities(content, intent)
            
            # Extract relevant links
            links = self._extract_links(soup, url, domain)
            
            # Calculate relevance score
            relevance_score = self._calculate_content_relevance(title, content, metadata, intent)
            
            result = CrawlResult(
                url=url,
                title=title,
                content=content,
                metadata=metadata,
                timestamp=datetime.now(),
                relevance_score=relevance_score,
                extracted_entities=entities,
                links=links
            )
            
            return result
            
        except Exception as e:
            logging.error(f"Failed to parse content from {url}: {e}")
            return None

    def _clean_soup(self, soup: BeautifulSoup):
        """Remove unwanted elements from soup"""
        
        # Remove scripts, styles, and comments
        for element in soup(["script", "style", "noscript", "iframe"]):
            element.decompose()
        
        # Remove comments
        for comment in soup.find_all(text=lambda text: isinstance(text, Comment)):
            comment.extract()
        
        # Remove common noise elements
        noise_selectors = [
            '.advertisement', '.ad', '.ads',
            '.cookie-notice', '.cookie-banner',
            '.newsletter-signup', '.social-share',
            '.related-posts', '.recommended'
        ]
        
        for selector in noise_selectors:
            for element in soup.select(selector):
                element.decompose()

    def _extract_text_by_selector(self, soup: BeautifulSoup, selector: str) -> str:
        """Extract text using CSS selector with fallbacks"""
        
        if not selector:
            return ""
        
        selectors = [s.strip() for s in selector.split(',')]
        
        for sel in selectors:
            try:
                elements = soup.select(sel)
                if elements:
                    text = elements[0].get_text().strip()
                    if text:
                        return text
            except Exception as e:
                logging.debug(f"Selector '{sel}' failed: {e}")
                continue
        
        return ""

    def _extract_content(self, soup: BeautifulSoup, selectors: Dict[str, str], intent: QueryIntent) -> str:
        """Extract main content based on intent and selectors"""
        
        content_parts = []
        
        # Try to get description first
        description = self._extract_text_by_selector(soup, selectors.get('description', ''))
        if description:
            content_parts.append(description)
        
        # Get category-specific content
        if intent.primary_category == QueryCategory.STARTUPS:
            for field in ['location', 'industry', 'funding', 'employees']:
                value = self._extract_text_by_selector(soup, selectors.get(field, ''))
                if value:
                    content_parts.append(f"{field.title()}: {value}")
        
        elif intent.primary_category == QueryCategory.JOBS:
            for field in ['company', 'location', 'salary']:
                value = self._extract_text_by_selector(soup, selectors.get(field, ''))
                if value:
                    content_parts.append(f"{field.title()}: {value}")
        
        elif intent.primary_category == QueryCategory.NEWS:
            for field in ['content', 'author', 'date']:
                value = self._extract_text_by_selector(soup, selectors.get(field, ''))
                if value:
                    if field == 'content':
                        content_parts.append(value[:500])  # Limit content length
                    else:
                        content_parts.append(f"{field.title()}: {value}")
        
        # Fallback to general content extraction
        if not content_parts:
            # Try multiple fallback selectors
            fallback_selectors = [
                selectors.get('content', ''),
                'article',
                '.content',
                'main',
                '.main-content',
                '.post-content', 
                '.entry-content',
                'body'
            ]
            
            for fallback_sel in fallback_selectors:
                if fallback_sel:
                    general_content = self._extract_text_by_selector(soup, fallback_sel)
                    if general_content and len(general_content.strip()) > 50:
                        content_parts.append(general_content[:500])
                        break
        
        return ' | '.join(content_parts)

    def _extract_metadata(self, soup: BeautifulSoup, selectors: Dict[str, str], domain: str) -> Dict[str, Any]:
        """Extract metadata from the page"""
        
        metadata = {'domain': domain}
        
        # Extract all selector-based fields
        for field, selector in selectors.items():
            if field not in ['title', 'content', 'description']:
                value = self._extract_text_by_selector(soup, selector)
                if value:
                    metadata[field] = value
        
        # Extract meta tags
        meta_tags = soup.find_all('meta')
        for meta in meta_tags:
            name = meta.get('name', '') or meta.get('property', '')
            content = meta.get('content', '')
            
            if name and content:
                if 'description' in name:
                    metadata['meta_description'] = content
                elif 'keywords' in name:
                    metadata['meta_keywords'] = content
                elif 'author' in name:
                    metadata['author'] = content
        
        return metadata

    def _extract_entities(self, content: str, intent: QueryIntent) -> Dict[str, List[str]]:
        """Extract entities relevant to the query intent"""
        
        entities = {}
        
        # Company names (look for capitalized words/phrases)
        company_pattern = r'\b[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*\s+(?:Inc|Corp|LLC|Ltd|Company|Co)\b'
        companies = re.findall(company_pattern, content)
        if companies:
            entities['companies'] = list(set(companies))
        
        # Locations (look for city, state patterns)
        location_pattern = r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*[A-Z]{2}\b|\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*[A-Z][a-z]+\b'
        locations = re.findall(location_pattern, content)
        if locations:
            entities['locations'] = list(set(locations))
        
        # Money amounts (funding, salaries)
        money_pattern = r'\$[\d,]+(?:\.\d+)?[KMB]?|\$[\d,]+(?:\.\d+)?\s*(?:thousand|million|billion)'
        amounts = re.findall(money_pattern, content, re.IGNORECASE)
        if amounts:
            entities['amounts'] = list(set(amounts))
        
        # Technologies (if specified in intent)
        if intent.technologies:
            tech_found = []
            content_lower = content.lower()
            for tech in intent.technologies:
                if tech.lower() in content_lower:
                    tech_found.append(tech)
            if tech_found:
                entities['technologies'] = tech_found
        
        return entities

    def _extract_links(self, soup: BeautifulSoup, base_url: str, domain: str) -> List[str]:
        """Extract relevant links from the page"""
        
        links = []
        for link in soup.find_all('a', href=True):
            href = link['href']
            full_url = urljoin(base_url, href)
            
            # Only include links from the same domain
            if urlparse(full_url).netloc == domain:
                links.append(full_url)
        
        return list(set(links))  # Remove duplicates

    def _extract_relevant_links(self, result: CrawlResult, intent: QueryIntent, domain: str) -> List[str]:
        """Extract links that are relevant to the crawling intent"""
        
        relevant_links = []
        
        for link in result.links:
            # Simple relevance check based on URL patterns
            link_lower = link.lower()
            
            if intent.primary_category == QueryCategory.STARTUPS:
                if any(pattern in link_lower for pattern in ['company', 'startup', 'profile']):
                    relevant_links.append(link)
            
            elif intent.primary_category == QueryCategory.JOBS:
                if any(pattern in link_lower for pattern in ['job', 'career', 'position']):
                    relevant_links.append(link)
            
            elif intent.primary_category == QueryCategory.NEWS:
                if any(pattern in link_lower for pattern in ['article', 'news', 'post']):
                    relevant_links.append(link)
        
        return relevant_links[:5]  # Limit to top 5 relevant links

    def _calculate_content_relevance(self, title: str, content: str, metadata: Dict[str, Any], intent: QueryIntent) -> float:
        """Calculate relevance score for crawled content"""
        
        score = 0.0
        combined_text = f"{title} {content}".lower()
        
        # Category relevance
        category_keywords = {
            QueryCategory.STARTUPS: ['startup', 'company', 'founder', 'venture', 'entrepreneur'],
            QueryCategory.JOBS: ['job', 'career', 'position', 'hiring', 'employment'],
            QueryCategory.NEWS: ['news', 'announcement', 'update', 'press', 'report'],
            QueryCategory.COMPANIES: ['company', 'business', 'corporation', 'organization']
        }
        
        keywords = category_keywords.get(intent.primary_category, [])
        for keyword in keywords:
            if keyword in combined_text:
                score += 1.0
        
        # Industry relevance
        if intent.industry:
            industry_terms = intent.industry.value.replace('_', ' ').split()
            for term in industry_terms:
                if term.lower() in combined_text:
                    score += 2.0
        
        # Location relevance
        if intent.location:
            if intent.location.lower() in combined_text:
                score += 2.0
        
        # Technology relevance
        if intent.technologies:
            for tech in intent.technologies:
                if tech.lower() in combined_text:
                    score += 1.5
        
        # Size relevance
        if intent.company_size:
            size_indicators = {
                'startup': ['startup', 'small', 'early', 'seed'],
                'small': ['small', 'startup', '1-10', '10-50'],
                'medium': ['medium', '50-200', '100-500'],
                'large': ['large', 'enterprise', '500+', '1000+']
            }
            
            for size_type, indicators in size_indicators.items():
                if size_type in intent.company_size.lower():
                    for indicator in indicators:
                        if indicator in combined_text:
                            score += 1.0
                            break
        
        # Content quality indicators
        if len(content) > 100:  # Substantial content
            score += 0.5
        
        if 'website' in metadata or 'funding' in metadata:  # Rich metadata
            score += 0.5
        
        return min(score, 10.0)

    def _filter_and_rank_results(self, results: List[CrawlResult], intent: QueryIntent) -> List[CrawlResult]:
        """Filter and rank results by relevance with enhanced filtering"""
        
        # Enhanced filtering
        filtered = []
        for result in results:
            # Basic quality filters
            if result.relevance_score < 1.0:  # Lowered threshold for testing
                continue
            if len(result.content) < 50:  # Lowered content requirement for testing
                continue
            
            # Homepage filtering
            if self._is_generic_homepage(result):
                continue
            
            # Content quality filtering
            if not self._has_meaningful_content(result, intent):
                continue
            
            filtered.append(result)
        
        # Remove duplicates based on content similarity
        unique_results = self._deduplicate_content(filtered)
        
        # Sort by relevance score
        unique_results.sort(key=lambda x: x.relevance_score, reverse=True)
        
        return unique_results
    
    def _is_generic_homepage(self, result: CrawlResult) -> bool:
        """Check if result is a generic homepage with little specific content"""
        
        url = result.url.lower()
        title = result.title.lower()
        content = result.content.lower()
        
        # Homepage URL patterns
        homepage_patterns = [
            r'^https?://[^/]+/?$',  # Root domain
            r'^https?://[^/]+/?\?.*$',  # Root with query params only
            r'^https?://www\.[^/]+/?$',  # www root
        ]
        
        for pattern in homepage_patterns:
            if re.match(pattern, result.url):
                # Allow some high-value homepages
                if 'ycombinator.com' in url and 'companies' in url:
                    return False
                return True
        
        # Generic content indicators
        generic_indicators = [
            'sign up', 'log in', 'get started', 'try free',
            'privacy policy', 'terms of service',
            'cookie policy', 'about us', 'contact us'
        ]
        
        generic_count = sum(1 for indicator in generic_indicators if indicator in content)
        if generic_count > 3:  # Too many generic elements
            return True
        
        # Check for navigation-heavy content
        if len(content) > 0:
            # Count potential navigation words
            nav_words = ['home', 'about', 'contact', 'login', 'signup', 'menu', 'search']
            nav_count = sum(1 for word in nav_words if word in content.split())
            
            if nav_count / len(content.split()) > 0.1:  # More than 10% nav words
                return True
        
        return False
    
    def _has_meaningful_content(self, result: CrawlResult, intent: QueryIntent) -> bool:
        """Check if result has meaningful content related to the query intent"""
        
        content = result.content.lower()
        title = result.title.lower()
        
        # Must have some substantive content
        words = content.split()
        if len(words) < 20:  # Too short
            return False
        
        # Category-specific content requirements
        if intent.primary_category == QueryCategory.STARTUPS:
            startup_keywords = [
                'company', 'startup', 'founded', 'founder', 'team', 'product',
                'funding', 'revenue', 'customers', 'business', 'technology'
            ]
            if not any(keyword in content for keyword in startup_keywords):
                return False
        
        elif intent.primary_category == QueryCategory.JOBS:
            job_keywords = [
                'job', 'position', 'role', 'hiring', 'salary', 'benefits',
                'requirements', 'experience', 'skills', 'apply', 'career'
            ]
            if not any(keyword in content for keyword in job_keywords):
                return False
        
        elif intent.primary_category == QueryCategory.NEWS:
            news_keywords = [
                'announced', 'launched', 'raised', 'funding', 'investment',
                'partnership', 'acquisition', 'growth', 'expansion', 'new'
            ]
            if not any(keyword in content for keyword in news_keywords):
                return False
        
        # Industry relevance check
        if intent.industry:
            industry_terms = intent.industry.value.replace('_', ' ').split()
            if not any(term.lower() in content for term in industry_terms):
                return False
        
        return True

    def _deduplicate_content(self, results: List[CrawlResult]) -> List[CrawlResult]:
        """Remove duplicate content based on similarity"""
        
        unique_results = []
        seen_hashes = set()
        
        for result in results:
            # Create hash of title + first 200 chars of content
            content_sample = f"{result.title} {result.content[:200]}"
            content_hash = hashlib.md5(content_sample.encode()).hexdigest()
            
            if content_hash not in seen_hashes:
                seen_hashes.add(content_hash)
                unique_results.append(result)
        
        return unique_results

    async def _get_cached_result(self, url: str) -> Optional[CrawlResult]:
        """Get cached result if available and recent"""
        
        url_hash = hashlib.md5(url.encode()).hexdigest()
        cache_file = self.cache_dir / f"{url_hash}.json"
        
        if not cache_file.exists():
            return None
        
        try:
            async with aiofiles.open(cache_file, 'r') as f:
                data = json.loads(await f.read())
            
            # Check if cache is recent (within 24 hours)
            cached_time = datetime.fromisoformat(data['timestamp'])
            if datetime.now() - cached_time < timedelta(hours=24):
                result = CrawlResult(**data)
                result.timestamp = cached_time
                return result
        
        except Exception as e:
            logging.warning(f"Failed to load cached result for {url}: {e}")
        
        return None

    async def _cache_result(self, result: CrawlResult):
        """Cache crawl result"""
        
        try:
            url_hash = hashlib.md5(result.url.encode()).hexdigest()
            cache_file = self.cache_dir / f"{url_hash}.json"
            
            data = {
                'url': result.url,
                'title': result.title,
                'content': result.content,
                'metadata': result.metadata,
                'timestamp': result.timestamp.isoformat(),
                'relevance_score': result.relevance_score,
                'extracted_entities': result.extracted_entities,
                'links': result.links
            }
            
            async with aiofiles.open(cache_file, 'w') as f:
                await f.write(json.dumps(data))
        
        except Exception as e:
            logging.warning(f"Failed to cache result for {result.url}: {e}")

# Test function
async def test_focused_crawler():
    """Test the focused crawler"""
    
    from search.query_intelligence import QueryIntelligence
    from search.dynamic_source_discovery import DynamicSourceDiscovery
    
    # Setup
    qi = QueryIntelligence()
    discovery = DynamicSourceDiscovery()
    crawler = FocusedCrawler()
    
    # Test query
    query = "AI startups in San Francisco"
    intent = qi.analyze_query(query)
    sources = discovery.discover_sources(intent, max_sources=3)
    
    print(f"🔍 Testing crawler with query: {query}")
    print(f"📊 Crawling {len(sources)} sources...")
    
    # Crawl sources
    results = await crawler.crawl_sources(sources, intent)
    
    print(f"\n✅ Crawled {len(results)} results:")
    for i, result in enumerate(results[:5], 1):
        print(f"\n{i}. {result.title} (score: {result.relevance_score:.1f})")
        print(f"   🔗 {result.url}")
        print(f"   📝 {result.content[:100]}...")
        if result.extracted_entities:
            print(f"   🏷️  Entities: {list(result.extracted_entities.keys())}")

if __name__ == "__main__":
    asyncio.run(test_focused_crawler())