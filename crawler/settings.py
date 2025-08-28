from app.config import config

BOT_NAME = 'websets_crawler'

SPIDER_MODULES = ['crawler.spiders']
NEWSPIDER_MODULE = 'crawler.spiders'

USER_AGENT = config.USER_AGENT

ROBOTSTXT_OBEY = True

CONCURRENT_REQUESTS = config.CONCURRENT_REQUESTS
CONCURRENT_REQUESTS_PER_DOMAIN = 4
CONCURRENT_REQUESTS_PER_IP = 4

DOWNLOAD_DELAY = config.DOWNLOAD_DELAY
DOWNLOAD_TIMEOUT = 30

COOKIES_ENABLED = False

TELNETCONSOLE_ENABLED = False

DEFAULT_REQUEST_HEADERS = {
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en',
}

SPIDER_MIDDLEWARES = {
    'crawler.middlewares.CrawlerSpiderMiddleware': 543,
}

DOWNLOADER_MIDDLEWARES = {
    'crawler.middlewares.CrawlerDownloaderMiddleware': 543,
    'scrapy.downloadermiddlewares.useragent.UserAgentMiddleware': None,
    'scrapy.downloadermiddlewares.retry.RetryMiddleware': 90,
}

ITEM_PIPELINES = {
    'crawler.pipelines.CleaningPipeline': 100,
    'crawler.pipelines.StoragePipeline': 200,
    'crawler.pipelines.EmbeddingPipeline': 300,
}

AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 1
AUTOTHROTTLE_MAX_DELAY = 10
AUTOTHROTTLE_TARGET_CONCURRENCY = 4.0
AUTOTHROTTLE_DEBUG = False

HTTPCACHE_ENABLED = True
HTTPCACHE_EXPIRATION_SECS = 3600
HTTPCACHE_DIR = 'httpcache'
HTTPCACHE_IGNORE_HTTP_CODES = [503, 504, 400, 403, 404]
HTTPCACHE_STORAGE = 'scrapy.extensions.httpcache.FilesystemCacheStorage'

LOG_LEVEL = 'INFO'
LOG_FILE = str(config.LOGS_DIR / 'crawler.log')

DEPTH_LIMIT = config.MAX_CRAWL_DEPTH
CLOSESPIDER_PAGECOUNT = config.MAX_PAGES_PER_DOMAIN

FEED_EXPORT_ENCODING = 'utf-8'

REQUEST_FINGERPRINTER_IMPLEMENTATION = '2.7'
TWISTED_REACTOR = 'twisted.internet.asyncioreactor.AsyncioSelectorReactor'