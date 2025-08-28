from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import Optional, List, Dict, Any
import logging
from datetime import datetime

from app.config import config
from app.models import (
    WebsetCreate, WebsetResponse, WebsetItem,
    CrawlRequest, SearchQuery, SearchResult,
    EnrichmentRequest, TaskStatus
)
from app.tasks import (
    process_webset, crawl_urls, generate_embeddings,
    rebuild_index, get_task_status, celery_app
)
from search.semantic import SemanticSearch
from enrichment.agents import QueryUnderstandingAgent
from autonomous_search import PurelyAutonomousSearch

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="FS - Websets Clone",
    description="AI-powered web search and enrichment tool",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def verify_api_key(x_api_key: Optional[str] = Header(None)) -> bool:
    if not config.API_KEY:
        return True
    if x_api_key != config.API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return True

@app.get("/")
async def root():
    return {
        "name": "FS - Websets Clone",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "websets": "/websets",
            "search": "/search",
            "search_autonomous": "/search/autonomous",
            "search_autonomous_async": "/search/autonomous/async",
            "crawl": "/crawl",
            "health": "/health"
        }
    }

@app.get("/health")
async def health_check():
    try:
        from redis import Redis
        redis_client = Redis.from_url(config.REDIS_URL)
        redis_client.ping()
        redis_status = "healthy"
    except:
        redis_status = "unhealthy"
    
    try:
        search_engine = SemanticSearch()
        index_loaded = search_engine.load_index()
        index_status = "healthy" if index_loaded else "not_loaded"
    except:
        index_status = "unhealthy"
    
    return {
        "status": "healthy" if redis_status == "healthy" else "degraded",
        "timestamp": datetime.utcnow().isoformat(),
        "services": {
            "api": "healthy",
            "redis": redis_status,
            "index": index_status
        }
    }

@app.post("/websets", response_model=Dict[str, Any], dependencies=[Depends(verify_api_key)])
async def create_webset(webset: WebsetCreate, background_tasks: BackgroundTasks):
    try:
        task = process_webset.delay(
            query=webset.query,
            k=webset.k,
            enrich=webset.enrich,
            filters=webset.filters,
            webhook_url=str(webset.webhook_url) if webset.webhook_url else None
        )
        
        return {
            "task_id": task.id,
            "status": "processing",
            "message": f"Processing webset for query: {webset.query}",
            "check_status_url": f"/websets/{task.id}"
        }
    
    except Exception as e:
        logger.error(f"Failed to create webset: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/websets/{task_id}", response_model=Dict[str, Any])
async def get_webset(task_id: str):
    try:
        result = get_task_status(task_id)
        
        if result['status'] == TaskStatus.PENDING:
            return {
                "task_id": task_id,
                "status": "pending",
                "message": "Task is queued for processing"
            }
        elif result['status'] == TaskStatus.PROCESSING:
            return {
                "task_id": task_id,
                "status": "processing",
                "stage": result.get('meta', {}).get('stage', 'unknown'),
                "message": "Task is being processed"
            }
        elif result['status'] == TaskStatus.COMPLETED:
            return result['result']
        else:
            raise HTTPException(
                status_code=500,
                detail=result.get('error', 'Task failed')
            )
    
    except Exception as e:
        logger.error(f"Failed to get webset status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/search", response_model=List[SearchResult], dependencies=[Depends(verify_api_key)])
async def search(query: SearchQuery):
    try:
        search_engine = SemanticSearch(use_hybrid=True)
        results = search_engine.search(query)
        return results
    
    except Exception as e:
        logger.error(f"Search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/search/multi", response_model=List[SearchResult], dependencies=[Depends(verify_api_key)])
async def multi_search(queries: List[str], k: int = 50):
    try:
        search_engine = SemanticSearch(use_hybrid=True)
        results = search_engine.multi_query_search(queries, k)
        return results
    
    except Exception as e:
        logger.error(f"Multi-search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/crawl", response_model=Dict[str, Any], dependencies=[Depends(verify_api_key)])
async def start_crawl(request: CrawlRequest, background_tasks: BackgroundTasks):
    try:
        task = crawl_urls.delay(
            seed_urls=[str(url) for url in request.seed_urls],
            max_depth=request.max_depth,
            max_pages=request.max_pages
        )
        
        return {
            "task_id": task.id,
            "status": "processing",
            "message": f"Crawling {len(request.seed_urls)} seed URLs"
        }
    
    except Exception as e:
        logger.error(f"Failed to start crawl: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/embeddings/generate", response_model=Dict[str, Any], dependencies=[Depends(verify_api_key)])
async def generate_embeddings_endpoint(background_tasks: BackgroundTasks):
    try:
        task = generate_embeddings.delay()
        
        return {
            "task_id": task.id,
            "status": "processing",
            "message": "Generating embeddings for crawled data"
        }
    
    except Exception as e:
        logger.error(f"Failed to generate embeddings: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/index/rebuild", response_model=Dict[str, Any], dependencies=[Depends(verify_api_key)])
async def rebuild_index_endpoint(background_tasks: BackgroundTasks):
    try:
        task = rebuild_index.delay()
        
        return {
            "task_id": task.id,
            "status": "processing",
            "message": "Rebuilding search index"
        }
    
    except Exception as e:
        logger.error(f"Failed to rebuild index: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/index/stats", response_model=Dict[str, Any], dependencies=[Depends(verify_api_key)])
async def get_index_stats():
    try:
        search_engine = SemanticSearch()
        if search_engine.load_index():
            stats = search_engine.index.get_stats()
            return {
                "status": "healthy",
                "stats": stats
            }
        else:
            return {
                "status": "not_loaded",
                "stats": {}
            }
    
    except Exception as e:
        logger.error(f"Failed to get index stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query/parse", response_model=Dict[str, Any])
async def parse_query(query: str):
    try:
        agent = QueryUnderstandingAgent()
        parsed = agent.parse_query(query)
        expanded = agent.expand_query(query)
        
        return {
            "original_query": query,
            "parsed": parsed,
            "expanded_queries": expanded
        }
    
    except Exception as e:
        logger.error(f"Failed to parse query: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/search/autonomous", response_model=Dict[str, Any], dependencies=[Depends(verify_api_key)])
async def autonomous_search(query: str, background_tasks: BackgroundTasks):
    """
    Autonomous search with multi-dimensional validation.
    Uses iterative AI-driven search strategies with follow-up validation.
    """
    try:
        logger.info(f"Starting autonomous search for: {query}")
        
        # Create autonomous search system
        search_system = PurelyAutonomousSearch()
        
        # Execute autonomous search
        results = search_system.search(query)
        
        # Add metadata
        results['api_endpoint'] = '/search/autonomous'
        results['requested_at'] = datetime.utcnow().isoformat()
        
        logger.info(f"Autonomous search completed: {results['success']}")
        return results
    
    except Exception as e:
        logger.error(f"Autonomous search failed: {e}")
        raise HTTPException(status_code=500, detail=f"Autonomous search failed: {str(e)}")

@app.post("/search/autonomous/async", response_model=Dict[str, Any], dependencies=[Depends(verify_api_key)])
async def autonomous_search_async(query: str, background_tasks: BackgroundTasks):
    """
    Asynchronous autonomous search with multi-dimensional validation.
    Returns task ID for checking status.
    """
    try:
        # For now, we'll use a simple background task
        # In production, you'd want to use Celery for this
        def run_autonomous_search():
            search_system = PurelyAutonomousSearch()
            return search_system.search(query)
        
        background_tasks.add_task(run_autonomous_search)
        
        return {
            "message": f"Autonomous search started for: {query}",
            "status": "processing",
            "query": query,
            "note": "Use /search/autonomous for synchronous results"
        }
    
    except Exception as e:
        logger.error(f"Failed to start async autonomous search: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/tasks/{task_id}/status", response_model=Dict[str, Any])
async def get_task_status_endpoint(task_id: str):
    try:
        result = get_task_status(task_id)
        return result
    
    except Exception as e:
        logger.error(f"Failed to get task status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/tasks/{task_id}", dependencies=[Depends(verify_api_key)])
async def cancel_task(task_id: str):
    try:
        celery_app.control.revoke(task_id, terminate=True)
        return {
            "task_id": task_id,
            "status": "cancelled",
            "message": "Task has been cancelled"
        }
    
    except Exception as e:
        logger.error(f"Failed to cancel task: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.on_event("startup")
async def startup_event():
    logger.info("Starting FS - Websets Clone API")
    
    try:
        search_engine = SemanticSearch()
        if search_engine.load_index():
            logger.info("Search index loaded successfully")
        else:
            logger.warning("Search index not found - will need to build")
    except Exception as e:
        logger.error(f"Failed to load index on startup: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down FS - Websets Clone API")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)