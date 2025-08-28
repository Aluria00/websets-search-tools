import scrapy
from datetime import datetime

class WebPageItem(scrapy.Item):
    url = scrapy.Field()
    domain = scrapy.Field()
    title = scrapy.Field()
    content = scrapy.Field()
    html = scrapy.Field()
    links = scrapy.Field()
    metadata = scrapy.Field()
    crawled_at = scrapy.Field()
    depth = scrapy.Field()
    status_code = scrapy.Field()
    headers = scrapy.Field()