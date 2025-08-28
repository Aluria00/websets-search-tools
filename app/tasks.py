from celery import Celery, Task
from celery.result import AsyncResult
from typing import List, Dict, Any
import json
import logging
from datetime import datetime
import requests
from pathlib import Path

from app.config import config
from app.models import (
    SearchQuery, SearchResult, WebsetItem, 
    EnrichmentRequest, TaskStatus
)
from search.semantic import SemanticSearch, QueryProcessor
from search.embeddings import EmbeddingGenerator
from enrichment.agents import EnrichmentAgent, QueryUnderstandingAgent
from crawler.spiders.web_spider import WebSpider

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

celery_app = Celery(
    'websets',
    broker=config.CELERY_BROKER_URL,
    backend=config.CELERY_RESULT_BACKEND
)

celery_app.conf.update(
    task_serializer=config.CELERY_TASK_SERIALIZER,
    result_serializer=config.CELERY_RESULT_SERIALIZER,
    accept_content=config.CELERY_ACCEPT_CONTENT,
    timezone=config.CELERY_TIMEZONE,
    enable_utc=config.CELERY_ENABLE_UTC,
    task_track_started=True,
    task_time_limit=600,
    task_soft_time_limit=540,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=50
)

class CallbackTask(Task):
    def on_success(self, retval, task_id, args, kwargs):
        logger.info(f"Task {task_id} succeeded with result: {retval}")
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        logger.error(f"Task {task_id} failed with error: {exc}")

@celery_app.task(base=CallbackTask, bind=True, name='process_webset')
def process_webset(self, query: str, k: int = 50, enrich: bool = True, 
                  filters: Dict = None, webhook_url: str = None) -> Dict[str, Any]:
    
    task_id = self.request.id
    logger.info(f"Processing webset task {task_id}: query='{query}', k={k}")
    
    try:
        self.update_state(state='PROCESSING', meta={'stage': 'searching'})
        
        search_engine = SemanticSearch(use_hybrid=True)
        query_processor = QueryProcessor()
        
        parsed_query = query_processor.parse_complex_query(query)
        sub_queries = query_processor.generate_sub_queries(query)
        
        all_results = []
        for sub_query in sub_queries:
            search_query = SearchQuery(
                query=sub_query,
                k=k * 2,
                filters=filters or parsed_query.get('filters', {}),
                rerank=True
            )
            results = search_engine.search(search_query)
            all_results.extend(results)
        
        seen_urls = set()
        unique_results = []
        for result in all_results:
            if result.url not in seen_urls:
                seen_urls.add(result.url)
                unique_results.append(result)
        
        unique_results = sorted(unique_results, key=lambda x: x.score, reverse=True)[:k]
        
        if enrich:
            self.update_state(state='PROCESSING', meta={'stage': 'enriching'})
            
            enrichment_agent = EnrichmentAgent()
            enriched_results = enrichment_agent.enrich_batch(unique_results)
            
            webset_items = []
            for search_result, enrichment in zip(unique_results, enriched_results):
                item = enrichment_agent.create_webset_item(search_result, enrichment)
                item['enriched_at'] = datetime.utcnow().isoformat()
                webset_items.append(item)
        else:
            webset_items = [
                {
                    'url': r.url,
                    'title': r.title,
                    'content_snippet': r.content_snippet,
                    'properties': [],
                    'reasoning': 'No enrichment requested',
                    'references': [],
                    'verified': False,
                    'score': r.score,
                    'enriched_at': None
                }
                for r in unique_results
            ]
        
        result = {
            'task_id': task_id,
            'status': 'completed',
            'query': query,
            'created_at': datetime.utcnow().isoformat(),
            'results': webset_items,
            'metadata': {
                'total_results': len(webset_items),
                'enriched': enrich,
                'filters_applied': filters or {}
            }
        }
        
        if webhook_url:
            send_webhook_notification.delay(webhook_url, result)
        
        return result
    
    except Exception as e:
        logger.error(f"Task {task_id} failed: {e}")
        self.update_state(
            state='FAILURE',
            meta={'error': str(e), 'stage': 'failed'}
        )
        raise

@celery_app.task(name='crawl_urls')
def crawl_urls(seed_urls: List[str], max_depth: int = 3, 
               max_pages: int = 100) -> Dict[str, Any]:
    
    logger.info(f"Starting crawl: {len(seed_urls)} seed URLs")
    
    try:
        from scrapy.crawler import CrawlerProcess
        from scrapy.utils.project import get_project_settings
        
        settings = get_project_settings()
        settings.set('DEPTH_LIMIT', max_depth)
        settings.set('CLOSESPIDER_PAGECOUNT', max_pages)
        
        process = CrawlerProcess(settings)
        process.crawl(WebSpider, seed_urls=seed_urls)
        process.start()
        
        return {
            'status': 'completed',
            'seed_urls': seed_urls,
            'max_depth': max_depth,
            'max_pages': max_pages
        }
    
    except Exception as e:
        logger.error(f"Crawl failed: {e}")
        return {
            'status': 'failed',
            'error': str(e)
        }

@celery_app.task(name='generate_embeddings')
def generate_embeddings(batch_size: int = 100) -> Dict[str, Any]:
    
    logger.info("Starting embedding generation")
    
    try:
        generator = EmbeddingGenerator()
        processed_items = generator.process_crawled_data()
        
        return {
            'status': 'completed',
            'processed_count': len(processed_items),
            'timestamp': datetime.utcnow().isoformat()
        }
    
    except Exception as e:
        logger.error(f"Embedding generation failed: {e}")
        return {
            'status': 'failed',
            'error': str(e)
        }

@celery_app.task(name='rebuild_index')
def rebuild_index() -> Dict[str, Any]:
    
    logger.info("Rebuilding search index")
    
    try:
        from search.semantic import SemanticSearch
        
        search_engine = SemanticSearch(use_hybrid=True)
        success = search_engine.build_index()
        
        if success:
            stats = search_engine.index.get_stats()
            return {
                'status': 'completed',
                'index_stats': stats,
                'timestamp': datetime.utcnow().isoformat()
            }
        else:
            return {
                'status': 'failed',
                'error': 'Failed to build index'
            }
    
    except Exception as e:
        logger.error(f"Index rebuild failed: {e}")
        return {
            'status': 'failed',
            'error': str(e)
        }

@celery_app.task(name='send_webhook_notification')
def send_webhook_notification(webhook_url: str, data: Dict[str, Any]) -> bool:
    
    logger.info(f"Sending webhook to {webhook_url}")
    
    try:
        headers = {
            'Content-Type': 'application/json',
            'X-Webhook-Secret': config.WEBHOOK_SECRET or ''
        }
        
        response = requests.post(
            webhook_url,
            json=data,
            headers=headers,
            timeout=10
        )
        
        response.raise_for_status()
        logger.info(f"Webhook sent successfully: {response.status_code}")
        return True
    
    except Exception as e:
        logger.error(f"Webhook failed: {e}")
        return False

@celery_app.task(name='periodic_crawl')
def periodic_crawl() -> Dict[str, Any]:
    
    logger.info("Starting periodic crawl")
    
    default_seeds = [
        'https://news.ycombinator.com',
        'https://techcrunch.com',
        'https://www.producthunt.com',
        'https://www.indiehackers.com'
    ]
    
    crawl_result = crawl_urls(default_seeds, max_depth=2, max_pages=50)
    
    if crawl_result['status'] == 'completed':
        embedding_result = generate_embeddings()
        
        if embedding_result['status'] == 'completed':
            index_result = rebuild_index()
            return index_result
    
    return crawl_result

@celery_app.task(name='cleanup_old_data')
def cleanup_old_data(days: int = 30) -> Dict[str, Any]:
    
    logger.info(f"Cleaning up data older than {days} days")
    
    try:
        from datetime import datetime, timedelta
        import os
        
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        deleted_count = 0
        
        data_dir = config.DATA_DIR
        for file_path in data_dir.glob('*.jsonl'):
            if file_path.stat().st_mtime < cutoff_date.timestamp():
                file_path.unlink()
                deleted_count += 1
        
        return {
            'status': 'completed',
            'deleted_files': deleted_count,
            'timestamp': datetime.utcnow().isoformat()
        }
    
    except Exception as e:
        logger.error(f"Cleanup failed: {e}")
        return {
            'status': 'failed',
            'error': str(e)
        }

def get_task_status(task_id: str) -> Dict[str, Any]:
    result = AsyncResult(task_id, app=celery_app)
    
    if result.state == 'PENDING':
        return {
            'task_id': task_id,
            'status': TaskStatus.PENDING,
            'meta': {}
        }
    elif result.state == 'PROCESSING':
        return {
            'task_id': task_id,
            'status': TaskStatus.PROCESSING,
            'meta': result.info
        }
    elif result.state == 'SUCCESS':
        return {
            'task_id': task_id,
            'status': TaskStatus.COMPLETED,
            'result': result.result
        }
    else:
        return {
            'task_id': task_id,
            'status': TaskStatus.FAILED,
            'error': str(result.info)
        }