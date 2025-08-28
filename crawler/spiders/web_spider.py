import scrapy
from scrapy.linkextractors import LinkExtractor
from scrapy.spiders import CrawlSpider, Rule
from urllib.parse import urlparse
from datetime import datetime
from bs4 import BeautifulSoup
import re
import hashlib
from crawler.items import WebPageItem

class WebSpider(CrawlSpider):
    name = 'web_spider'
    
    def __init__(self, seed_urls=None, allowed_domains=None, *args, **kwargs):
        super(WebSpider, self).__init__(*args, **kwargs)
        
        if seed_urls:
            self.start_urls = seed_urls if isinstance(seed_urls, list) else [seed_urls]
        else:
            self.start_urls = ['https://news.ycombinator.com', 'https://techcrunch.com']
        
        if allowed_domains:
            self.allowed_domains = allowed_domains
        else:
            self.allowed_domains = [urlparse(url).netloc for url in self.start_urls]
        
        self.rules = (
            Rule(
                LinkExtractor(
                    allow_domains=self.allowed_domains,
                    deny=[
                        r'/login', r'/signin', r'/signup', r'/register',
                        r'/auth', r'/logout', r'/password',
                        r'\.(pdf|zip|tar|gz|exe|dmg|iso|doc|docx|xls|xlsx)$'
                    ],
                    unique=True
                ),
                callback='parse_page',
                follow=True
            ),
        )
        
        self.visited_urls = set()
        self.content_hashes = set()

    def parse_page(self, response):
        url = response.url
        
        if url in self.visited_urls:
            return
        self.visited_urls.add(url)
        
        if response.status != 200:
            self.logger.warning(f"Non-200 status for {url}: {response.status}")
            return
        
        soup = BeautifulSoup(response.text, 'lxml')
        
        for script in soup(["script", "style", "meta", "link", "noscript"]):
            script.decompose()
        
        for element in soup.find_all(class_=re.compile(r'(ad|banner|popup|modal|cookie|gdpr)', re.I)):
            element.decompose()
        
        content = soup.get_text(separator=' ', strip=True)
        
        content = re.sub(r'\s+', ' ', content)
        content = re.sub(r'[^\w\s\-.,!?;:()\'"]+', '', content)
        
        if len(content) < 300:
            self.logger.info(f"Content too short for {url}: {len(content)} chars")
            return
        
        content_hash = hashlib.md5(content.encode()).hexdigest()
        if content_hash in self.content_hashes:
            self.logger.info(f"Duplicate content for {url}")
            return
        self.content_hashes.add(content_hash)
        
        title = response.css('title::text').get() or ''
        title = title.strip()[:200]
        
        links = []
        for link in response.css('a::attr(href)').getall():
            absolute_url = response.urljoin(link)
            if self._is_valid_url(absolute_url):
                links.append(absolute_url)
        
        metadata = {
            'description': response.css('meta[name="description"]::attr(content)').get() or '',
            'keywords': response.css('meta[name="keywords"]::attr(content)').get() or '',
            'author': response.css('meta[name="author"]::attr(content)').get() or '',
            'published_date': self._extract_date(response),
            'language': response.css('html::attr(lang)').get() or 'en',
            'content_length': len(content),
            'content_hash': content_hash,
        }
        
        item = WebPageItem()
        item['url'] = url
        item['domain'] = urlparse(url).netloc
        item['title'] = title
        item['content'] = content[:10000]
        item['html'] = response.text[:50000] if len(response.text) < 50000 else None
        item['links'] = links[:100]
        item['metadata'] = metadata
        item['crawled_at'] = datetime.utcnow().isoformat()
        item['depth'] = response.meta.get('depth', 0)
        item['status_code'] = response.status
        item['headers'] = dict(response.headers)
        
        yield item
        
        for link in links[:20]:
            if link not in self.visited_urls:
                yield response.follow(link, callback=self.parse_page)

    def _is_valid_url(self, url):
        try:
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                return False
            if parsed.scheme not in ['http', 'https']:
                return False
            for pattern in ['/login', '/signin', 'javascript:', 'mailto:', 'tel:']:
                if pattern in url.lower():
                    return False
            return True
        except:
            return False

    def _extract_date(self, response):
        date_patterns = [
            r'\d{4}-\d{2}-\d{2}',
            r'\d{2}/\d{2}/\d{4}',
            r'\w+ \d{1,2}, \d{4}',
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, response.text[:5000])
            if match:
                return match.group()
        
        last_modified = response.headers.get('Last-Modified')
        if last_modified:
            return last_modified.decode('utf-8')
        
        return None