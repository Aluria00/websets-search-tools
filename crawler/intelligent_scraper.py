"""
Intelligent Web Scraper using ScrapeGraphAI
Replaces traditional regex/BeautifulSoup scraping with LLM-guided extraction
"""

import asyncio
import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path
import hashlib

from scrapegraphai.graphs import SmartScraperGraph, SearchGraph, ScriptCreatorGraph
from scrapegraphai.utils import prettify_exec_info
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.config import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ScrapedData(BaseModel):
    """Structured data model for scraped content"""
    url: str
    title: str
    main_content: str
    summary: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    extracted_entities: Dict[str, Any] = Field(default_factory=dict)
    links: List[str] = Field(default_factory=list)
    images: List[str] = Field(default_factory=list)
    structured_data: Dict[str, Any] = Field(default_factory=dict)
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0)
    extraction_timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class IntelligentScraper:
    """
    Advanced web scraper using ScrapeGraphAI for intelligent content extraction
    """
    
    def __init__(self, llm_provider: str = "anthropic", model_name: Optional[str] = None):
        """
        Initialize the intelligent scraper with specified LLM provider
        
        Args:
            llm_provider: "anthropic", "openai", "groq", or "ollama"
            model_name: Specific model to use (e.g., "claude-3-haiku", "gpt-4")
        """
        self.llm_provider = llm_provider
        self.model_name = model_name or self._get_default_model()
        self.llm_config = self._setup_llm_config()
        self.processed_urls = set()
        self.content_hashes = set()
        
    def _get_default_model(self) -> str:
        """Get default model based on provider"""
        defaults = {
            "anthropic": "claude-3-haiku-20240307",
            "openai": "gpt-4-turbo-preview",
            "groq": "mixtral-8x7b-32768",
            "ollama": "llama2"
        }
        return defaults.get(self.llm_provider, "gpt-3.5-turbo")
    
    def _setup_llm_config(self) -> Dict:
        """Setup LLM configuration for ScrapeGraphAI"""
        base_config = {
            "llm": {
                "model": self.model_name,
                "temperature": 0.2,
                "max_tokens": 4000,
            },
            "embeddings": {
                "model": "text-embedding-3-small" if self.llm_provider == "openai" else "all-MiniLM-L6-v2"
            },
            "verbose": True,
            "headless": True,
            "browser_type": "chromium",
            "wait_before_scraping": 2
        }
        
        if self.llm_provider == "anthropic":
            base_config["llm"]["api_key"] = config.ANTHROPIC_API_KEY
        elif self.llm_provider == "openai":
            base_config["llm"]["api_key"] = config.OPENAI_API_KEY
        elif self.llm_provider == "groq":
            base_config["llm"]["api_key"] = config.GROQ_API_KEY
            
        return base_config
    
    def scrape_single_page(self, url: str, extraction_prompt: str) -> ScrapedData:
        """
        Scrape a single page using SmartScraperGraph
        
        Args:
            url: URL to scrape
            extraction_prompt: Natural language prompt describing what to extract
            
        Returns:
            ScrapedData object with extracted information
        """
        try:
            if url in self.processed_urls:
                logger.info(f"URL already processed: {url}")
                return None
                
            smart_scraper = SmartScraperGraph(
                prompt=extraction_prompt,
                source=url,
                config=self.llm_config
            )
            
            result = smart_scraper.run()
            
            # Process and structure the result
            scraped_data = self._process_extraction_result(url, result)
            
            # Check for duplicate content
            content_hash = hashlib.md5(scraped_data.main_content.encode()).hexdigest()
            if content_hash in self.content_hashes:
                logger.info(f"Duplicate content detected for {url}")
                return None
                
            self.processed_urls.add(url)
            self.content_hashes.add(content_hash)
            
            return scraped_data
            
        except Exception as e:
            logger.error(f"Error scraping {url}: {str(e)}")
            return ScrapedData(
                url=url,
                title="",
                main_content="",
                metadata={"error": str(e)},
                confidence_score=0.0
            )
    
    def scrape_search_results(self, query: str, search_url: str, max_results: int = 10) -> List[ScrapedData]:
        """
        Scrape search results using SearchGraph
        
        Args:
            query: Search query
            search_url: Base search URL
            max_results: Maximum number of results to extract
            
        Returns:
            List of ScrapedData objects
        """
        try:
            extraction_prompt = f"""
            Extract the following from search results for '{query}':
            1. Result titles and URLs
            2. Snippets or descriptions
            3. Any metadata (date, author, source)
            4. Relevance indicators
            
            Return up to {max_results} results.
            """
            
            search_graph = SearchGraph(
                prompt=extraction_prompt,
                config=self.llm_config
            )
            
            results = search_graph.run()
            
            scraped_items = []
            for item in results[:max_results]:
                scraped_data = self._process_search_result(item)
                if scraped_data:
                    scraped_items.append(scraped_data)
                    
            return scraped_items
            
        except Exception as e:
            logger.error(f"Error in search scraping: {str(e)}")
            return []
    
    def create_extraction_script(self, sample_url: str, requirements: str) -> str:
        """
        Generate a reusable extraction script for similar pages
        
        Args:
            sample_url: Sample URL to analyze
            requirements: Description of extraction requirements
            
        Returns:
            Python script for extraction
        """
        try:
            script_creator = ScriptCreatorGraph(
                prompt=f"Create a Python script to extract: {requirements}",
                source=sample_url,
                config=self.llm_config
            )
            
            script = script_creator.run()
            return script
            
        except Exception as e:
            logger.error(f"Error creating extraction script: {str(e)}")
            return ""
    
    def extract_structured_data(self, url: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract data according to a specific schema
        
        Args:
            url: URL to scrape
            schema: Desired output schema
            
        Returns:
            Dictionary matching the schema
        """
        schema_prompt = f"""
        Extract data from this webpage according to the following schema:
        {json.dumps(schema, indent=2)}
        
        Ensure all fields are populated if the information exists.
        Return null for missing fields rather than omitting them.
        """
        
        result = self.scrape_single_page(url, schema_prompt)
        
        if result and result.structured_data:
            return result.structured_data
        return {}
    
    def batch_scrape(self, urls: List[str], extraction_prompt: str, 
                    parallel: bool = True, max_workers: int = 5) -> List[ScrapedData]:
        """
        Scrape multiple URLs in batch
        
        Args:
            urls: List of URLs to scrape
            extraction_prompt: Common extraction prompt for all URLs
            parallel: Whether to scrape in parallel
            max_workers: Maximum concurrent scrapers
            
        Returns:
            List of ScrapedData objects
        """
        results = []
        
        if parallel:
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                future_to_url = {
                    executor.submit(self.scrape_single_page, url, extraction_prompt): url 
                    for url in urls
                }
                
                for future in concurrent.futures.as_completed(future_to_url):
                    result = future.result()
                    if result:
                        results.append(result)
        else:
            for url in urls:
                result = self.scrape_single_page(url, extraction_prompt)
                if result:
                    results.append(result)
                    
        return results
    
    def _process_extraction_result(self, url: str, raw_result: Dict) -> ScrapedData:
        """Process raw extraction result into ScrapedData"""
        
        # Extract main fields with fallbacks
        title = raw_result.get('title', '')
        content = raw_result.get('content', raw_result.get('main_content', ''))
        summary = raw_result.get('summary', '')
        
        # Extract metadata
        metadata = {
            'description': raw_result.get('description', ''),
            'keywords': raw_result.get('keywords', []),
            'author': raw_result.get('author', ''),
            'published_date': raw_result.get('date', ''),
            'language': raw_result.get('language', 'en'),
        }
        
        # Extract entities if present
        entities = {
            'companies': raw_result.get('companies', []),
            'people': raw_result.get('people', []),
            'locations': raw_result.get('locations', []),
            'technologies': raw_result.get('technologies', []),
            'emails': raw_result.get('emails', []),
            'phones': raw_result.get('phones', []),
        }
        
        # Extract links and images
        links = raw_result.get('links', [])
        images = raw_result.get('images', [])
        
        # Calculate confidence based on completeness
        fields_extracted = sum([
            1 for v in [title, content, summary] + list(metadata.values()) 
            if v and v != ''
        ])
        confidence = min(fields_extracted / 10, 1.0)
        
        return ScrapedData(
            url=url,
            title=title,
            main_content=content,
            summary=summary,
            metadata=metadata,
            extracted_entities=entities,
            links=links[:100],  # Limit links
            images=images[:50],  # Limit images
            structured_data=raw_result,
            confidence_score=confidence
        )
    
    def _process_search_result(self, item: Dict) -> Optional[ScrapedData]:
        """Process a single search result item"""
        
        url = item.get('url', '')
        if not url:
            return None
            
        return ScrapedData(
            url=url,
            title=item.get('title', ''),
            main_content=item.get('snippet', item.get('description', '')),
            metadata={
                'source': item.get('source', ''),
                'date': item.get('date', ''),
                'rank': item.get('rank', 0)
            },
            confidence_score=0.8
        )


class IntelligentCrawler:
    """
    Advanced web crawler that combines intelligent scraping with strategic crawling
    """
    
    def __init__(self, scraper: Optional[IntelligentScraper] = None):
        self.scraper = scraper or IntelligentScraper()
        self.visited_urls = set()
        self.queue = []
        self.results = []
        
    async def crawl(self, seed_urls: List[str], max_depth: int = 2, 
                   max_pages: int = 100, extraction_prompt: Optional[str] = None) -> List[ScrapedData]:
        """
        Crawl websites starting from seed URLs
        
        Args:
            seed_urls: Starting URLs
            max_depth: Maximum crawl depth
            max_pages: Maximum pages to crawl
            extraction_prompt: Custom extraction instructions
            
        Returns:
            List of scraped data from all pages
        """
        
        default_prompt = """
        Extract the following information:
        1. Main content and article text
        2. Company/organization information
        3. Contact details (emails, phones, addresses)
        4. Technologies and tools mentioned
        5. People and their roles
        6. Financial information (funding, revenue)
        7. Important dates and events
        8. All relevant links for further crawling
        
        Focus on business-relevant information.
        """
        
        prompt = extraction_prompt or default_prompt
        
        # Initialize queue with seed URLs
        for url in seed_urls:
            self.queue.append((url, 0))
            
        pages_crawled = 0
        
        while self.queue and pages_crawled < max_pages:
            url, depth = self.queue.pop(0)
            
            if url in self.visited_urls or depth > max_depth:
                continue
                
            logger.info(f"Crawling {url} at depth {depth}")
            
            # Scrape the page
            scraped_data = self.scraper.scrape_single_page(url, prompt)
            
            if scraped_data:
                self.visited_urls.add(url)
                self.results.append(scraped_data)
                pages_crawled += 1
                
                # Add discovered links to queue
                if depth < max_depth:
                    for link in scraped_data.links[:20]:  # Limit links per page
                        if link not in self.visited_urls:
                            self.queue.append((link, depth + 1))
                            
        return self.results
    
    def crawl_with_rules(self, seed_urls: List[str], rules: Dict[str, Any]) -> List[ScrapedData]:
        """
        Crawl with specific rules and filters
        
        Args:
            seed_urls: Starting URLs
            rules: Crawling rules (allowed_domains, deny_patterns, etc.)
            
        Returns:
            List of scraped data
        """
        allowed_domains = rules.get('allowed_domains', [])
        deny_patterns = rules.get('deny_patterns', [])
        focus_patterns = rules.get('focus_patterns', [])
        max_pages_per_domain = rules.get('max_pages_per_domain', 50)
        
        # Apply rules during crawling
        filtered_results = []
        domain_counts = {}
        
        for url in seed_urls:
            domain = self._get_domain(url)
            
            # Check domain limits
            if domain in domain_counts and domain_counts[domain] >= max_pages_per_domain:
                continue
                
            # Check allowed domains
            if allowed_domains and domain not in allowed_domains:
                continue
                
            # Check deny patterns
            if any(pattern in url for pattern in deny_patterns):
                continue
                
            # Prioritize focus patterns
            priority_prompt = None
            for pattern in focus_patterns:
                if pattern in url:
                    priority_prompt = f"Focus on extracting: {pattern}"
                    break
                    
            result = self.scraper.scrape_single_page(url, priority_prompt or "Extract all relevant business information")
            
            if result:
                filtered_results.append(result)
                domain_counts[domain] = domain_counts.get(domain, 0) + 1
                
        return filtered_results
    
    def _get_domain(self, url: str) -> str:
        """Extract domain from URL"""
        from urllib.parse import urlparse
        return urlparse(url).netloc