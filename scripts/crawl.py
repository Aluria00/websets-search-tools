#!/usr/bin/env python3

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from crawler.spiders.web_spider import WebSpider
import argparse
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def main():
    parser = argparse.ArgumentParser(description='Run web crawler')
    parser.add_argument('--urls', nargs='+', 
                       default=['https://news.ycombinator.com', 'https://techcrunch.com'],
                       help='Seed URLs to crawl')
    parser.add_argument('--depth', type=int, default=2,
                       help='Maximum crawl depth')
    parser.add_argument('--pages', type=int, default=50,
                       help='Maximum pages to crawl')
    
    args = parser.parse_args()
    
    logger.info(f"Starting crawl with {len(args.urls)} seed URLs")
    logger.info(f"Max depth: {args.depth}, Max pages: {args.pages}")
    
    settings = get_project_settings()
    settings.set('DEPTH_LIMIT', args.depth)
    settings.set('CLOSESPIDER_PAGECOUNT', args.pages)
    settings.set('LOG_LEVEL', 'INFO')
    
    process = CrawlerProcess(settings)
    process.crawl(WebSpider, seed_urls=args.urls)
    process.start()
    
    logger.info("Crawl completed")
    
    from search.embeddings import EmbeddingGenerator
    logger.info("Generating embeddings...")
    generator = EmbeddingGenerator()
    processed = generator.process_crawled_data()
    logger.info(f"Generated embeddings for {len(processed)} documents")
    
    from search.semantic import SemanticSearch
    logger.info("Rebuilding search index...")
    search_engine = SemanticSearch(use_hybrid=True)
    if search_engine.build_index():
        logger.info("Index rebuilt successfully")
    else:
        logger.error("Failed to rebuild index")

if __name__ == "__main__":
    main()