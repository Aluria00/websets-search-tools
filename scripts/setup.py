#!/usr/bin/env python3

import os
import sys
from pathlib import Path
import subprocess
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def create_directories():
    directories = ['data', 'logs', 'httpcache']
    for dir_name in directories:
        Path(dir_name).mkdir(exist_ok=True)
        logger.info(f"Created directory: {dir_name}")

def setup_environment():
    if not Path('.env').exists():
        if Path('.env.example').exists():
            import shutil
            shutil.copy('.env.example', '.env')
            logger.info("Created .env file from .env.example")
            logger.warning("Please update .env with your API keys")
        else:
            logger.error(".env.example not found")
            return False
    return True

def install_dependencies():
    logger.info("Installing Python dependencies...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=True)
    logger.info("Dependencies installed successfully")

def download_spacy_model():
    logger.info("Downloading spaCy language model...")
    subprocess.run([sys.executable, "-m", "spacy", "download", "en_core_web_sm"], check=True)
    logger.info("spaCy model downloaded successfully")

def check_redis():
    try:
        from redis import Redis
        redis = Redis.from_url('redis://localhost:6379/0')
        redis.ping()
        logger.info("Redis is running")
        return True
    except:
        logger.warning("Redis is not running. Please start Redis or use Docker Compose")
        return False

def initial_crawl():
    logger.info("Running initial crawl to populate data...")
    from crawler.spiders.web_spider import WebSpider
    from scrapy.crawler import CrawlerProcess
    
    process = CrawlerProcess({
        'USER_AGENT': 'WebsetsClone/1.0',
        'ROBOTSTXT_OBEY': True,
        'CONCURRENT_REQUESTS': 4,
        'DEPTH_LIMIT': 2,
        'CLOSESPIDER_PAGECOUNT': 20
    })
    
    process.crawl(WebSpider, seed_urls=['https://news.ycombinator.com'])
    process.start()
    logger.info("Initial crawl completed")

def generate_initial_embeddings():
    logger.info("Generating embeddings for crawled data...")
    from search.embeddings import EmbeddingGenerator
    
    generator = EmbeddingGenerator()
    processed = generator.process_crawled_data()
    logger.info(f"Generated embeddings for {len(processed)} documents")

def build_initial_index():
    logger.info("Building search index...")
    from search.semantic import SemanticSearch
    
    search_engine = SemanticSearch(use_hybrid=True)
    success = search_engine.build_index()
    
    if success:
        logger.info("Search index built successfully")
    else:
        logger.error("Failed to build search index")
    
    return success

def main():
    logger.info("Starting FS - Websets Clone setup...")
    
    create_directories()
    
    if not setup_environment():
        logger.error("Environment setup failed")
        sys.exit(1)
    
    try:
        install_dependencies()
    except subprocess.CalledProcessError:
        logger.error("Failed to install dependencies")
        sys.exit(1)
    
    try:
        download_spacy_model()
    except:
        logger.warning("Failed to download spaCy model, continuing...")
    
    redis_running = check_redis()
    if not redis_running:
        logger.info("You can start Redis with: redis-server")
        logger.info("Or use Docker Compose: docker-compose up -d redis")
    
    logger.info("\nSetup completed!")
    logger.info("\nNext steps:")
    logger.info("1. Update .env file with your API keys")
    logger.info("2. Start Redis if not running")
    logger.info("3. Run initial crawl: python scripts/crawl.py")
    logger.info("4. Start the API: uvicorn app.main:app --reload")
    logger.info("5. Start Celery worker: celery -A app.tasks worker --loglevel=info")
    logger.info("\nOr use Docker Compose: docker-compose up")

if __name__ == "__main__":
    main()