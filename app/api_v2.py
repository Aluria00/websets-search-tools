"""
Enhanced API endpoints using new intelligent components
Integrates ScrapeGraphAI crawler, txtai embeddings, and RAG enrichment
"""

from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, Header, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from typing import Optional, List, Dict, Any, Union
import logging
from datetime import datetime
import json
import asyncio
from pydantic import BaseModel, Field, HttpUrl

from app.config import config
from app.models import (
    WebsetCreate, WebsetResponse, WebsetItem,
    CrawlRequest, SearchQuery, SearchResult,
    EnrichmentRequest, TaskStatus
)

# Import new intelligent components
from crawler.intelligent_scraper import IntelligentScraper, IntelligentCrawler, ScrapedData
from search.txtai_embeddings import TxtaiEmbeddingsDatabase
from search.hybrid_search import AdvancedHybridSearch, FusionResult
from enrichment.rag_enrichment import RAGEnrichmentPipeline, EnrichmentSchema

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="FS - Websets Clone v2",
    description="AI-powered web search and enrichment with intelligent scraping and hybrid search",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize intelligent components
embeddings_db = TxtaiEmbeddingsDatabase()
hybrid_search = AdvancedHybridSearch(embeddings_db)
intelligent_scraper = IntelligentScraper()
intelligent_crawler = IntelligentCrawler(intelligent_scraper)
rag_pipeline = RAGEnrichmentPipeline(embeddings_db, intelligent_scraper)


class IntelligentSearchRequest(BaseModel):
    """Request model for intelligent search"""
    query: str = Field(..., description="Search query")
    limit: int = Field(10, ge=1, le=100, description="Number of results")
    strategies: Optional[List[str]] = Field(None, description="Search strategies to use")
    filters: Optional[Dict[str, Any]] = Field(None, description="Additional filters")
    boost_recent: bool = Field(True, description="Boost recent documents")
    diversity_factor: float = Field(0.3, ge=0, le=1, description="Result diversification factor")
    deep_search: bool = Field(False, description="Enable deep search with additional scraping")


class IntelligentCrawlRequest(BaseModel):
    """Request model for intelligent crawling"""
    seed_urls: List[HttpUrl] = Field(..., description="Starting URLs to crawl")
    extraction_prompt: str = Field(..., description="Natural language description of what to extract")
    max_depth: int = Field(2, ge=1, le=5, description="Maximum crawl depth")
    max_pages: int = Field(100, ge=1, le=1000, description="Maximum pages to crawl")
    allowed_domains: Optional[List[str]] = Field(None, description="Restrict to these domains")
    focus_patterns: Optional[List[str]] = Field(None, description="URL patterns to prioritize")
    parallel: bool = Field(True, description="Enable parallel crawling")


class IntelligentEnrichmentRequest(BaseModel):
    """Request model for intelligent enrichment"""
    query: str = Field(..., description="Entity or query to enrich")
    url: Optional[HttpUrl] = Field(None, description="Specific URL to focus on")
    deep_search: bool = Field(True, description="Enable deep search for missing information")
    schema_fields: Optional[List[str]] = Field(None, description="Specific fields to extract")


class BatchEnrichmentRequest(BaseModel):
    """Request for batch enrichment"""
    items: List[Dict[str, str]] = Field(..., description="List of items to enrich")
    parallel: bool = Field(True, description="Process in parallel")
    deep_search: bool = Field(False, description="Enable deep search for each item")


def verify_api_key(x_api_key: Optional[str] = Header(None)) -> bool:
    """Verify API key for authentication"""
    if not config.API_KEY:
        return True
    if x_api_key != config.API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return True


@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "name": "FS - Websets Clone v2",
        "version": "2.0.0",
        "status": "running",
        "features": [
            "Intelligent web scraping with ScrapeGraphAI",
            "Advanced embeddings with txtai",
            "Hybrid search (vector + SQL + graph + keyword)",
            "RAG-based enrichment pipeline",
            "Multi-modal support"
        ],
        "endpoints": {
            "search": {
                "intelligent": "/v2/search/intelligent",
                "hybrid": "/v2/search/hybrid",
                "graph": "/v2/search/graph",
                "sql": "/v2/search/sql"
            },
            "crawl": {
                "intelligent": "/v2/crawl/intelligent",
                "batch": "/v2/crawl/batch",
                "targeted": "/v2/crawl/targeted"
            },
            "enrich": {
                "single": "/v2/enrich",
                "batch": "/v2/enrich/batch",
                "schema": "/v2/enrich/schema"
            },
            "embeddings": {
                "index": "/v2/embeddings/index",
                "search": "/v2/embeddings/search",
                "stats": "/v2/embeddings/stats"
            }
        }
    }


@app.post("/v2/search/intelligent", response_model=List[FusionResult], dependencies=[Depends(verify_api_key)])
async def intelligent_search(request: IntelligentSearchRequest):
    """
    Perform intelligent hybrid search with multiple strategies
    """
    try:
        # Perform hybrid search
        results = hybrid_search.search(
            query=request.query,
            limit=request.limit,
            strategies=request.strategies,
            filters=request.filters,
            boost_recent=request.boost_recent,
            diversity_factor=request.diversity_factor
        )
        
        # Optional deep search with additional scraping
        if request.deep_search and len(results) < request.limit:
            # Generate search URL and scrape additional results
            search_url = f"https://www.google.com/search?q={request.query}"
            additional_results = intelligent_scraper.scrape_search_results(
                query=request.query,
                search_url=search_url,
                max_results=request.limit - len(results)
            )
            
            # Index new results
            for scraped in additional_results:
                doc = {
                    'url': scraped.url,
                    'title': scraped.title,
                    'content': scraped.main_content,
                    'metadata': scraped.metadata
                }
                embeddings_db.index_document(doc)
            
            # Re-search with expanded index
            results = hybrid_search.search(
                query=request.query,
                limit=request.limit,
                strategies=request.strategies,
                filters=request.filters,
                boost_recent=request.boost_recent,
                diversity_factor=request.diversity_factor
            )
        
        return results
        
    except Exception as e:
        logger.error(f"Intelligent search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v2/search/graph", response_model=List[Dict[str, Any]], dependencies=[Depends(verify_api_key)])
async def graph_search(
    entity: str = Query(..., description="Entity to search for"),
    relationship: Optional[str] = Query(None, description="Relationship type"),
    max_depth: int = Query(2, ge=1, le=5, description="Maximum graph traversal depth")
):
    """
    Search using graph relationships between entities
    """
    try:
        results = embeddings_db.graph_search(
            start_entity=entity,
            relationship=relationship,
            max_depth=max_depth
        )
        return results
        
    except Exception as e:
        logger.error(f"Graph search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v2/search/sql", response_model=List[Dict[str, Any]], dependencies=[Depends(verify_api_key)])
async def sql_search(sql_query: str = Query(..., description="SQL query to execute")):
    """
    Execute SQL query on the embeddings database
    """
    try:
        # Basic SQL injection prevention
        forbidden_keywords = ['DROP', 'DELETE', 'UPDATE', 'INSERT', 'ALTER', 'CREATE']
        if any(keyword in sql_query.upper() for keyword in forbidden_keywords):
            raise HTTPException(status_code=400, detail="Write operations not allowed")
        
        results = embeddings_db.sql_search(sql_query)
        return results
        
    except Exception as e:
        logger.error(f"SQL search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v2/crawl/intelligent", response_model=Dict[str, Any], dependencies=[Depends(verify_api_key)])
async def intelligent_crawl(request: IntelligentCrawlRequest, background_tasks: BackgroundTasks):
    """
    Start intelligent crawling with LLM-guided extraction
    """
    try:
        # Configure crawling rules
        rules = {
            'allowed_domains': request.allowed_domains,
            'focus_patterns': request.focus_patterns,
            'max_pages_per_domain': request.max_pages // len(request.seed_urls) if request.seed_urls else 50
        }
        
        # Start crawling in background
        background_tasks.add_task(
            crawl_and_index,
            seed_urls=[str(url) for url in request.seed_urls],
            extraction_prompt=request.extraction_prompt,
            max_depth=request.max_depth,
            max_pages=request.max_pages,
            rules=rules
        )
        
        return {
            "status": "started",
            "message": f"Intelligent crawling started for {len(request.seed_urls)} seed URLs",
            "extraction_focus": request.extraction_prompt,
            "expected_pages": request.max_pages
        }
        
    except Exception as e:
        logger.error(f"Failed to start intelligent crawl: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v2/crawl/targeted", response_model=ScrapedData, dependencies=[Depends(verify_api_key)])
async def targeted_scrape(
    url: HttpUrl = Query(..., description="URL to scrape"),
    extraction_prompt: str = Query(..., description="What information to extract")
):
    """
    Perform targeted scraping of a single page with specific extraction requirements
    """
    try:
        result = intelligent_scraper.scrape_single_page(
            url=str(url),
            extraction_prompt=extraction_prompt
        )
        
        if not result:
            raise HTTPException(status_code=404, detail="No content extracted")
        
        # Index the scraped content
        doc = {
            'url': result.url,
            'title': result.title,
            'content': result.main_content,
            'metadata': result.metadata
        }
        embeddings_db.index_document(doc)
        
        return result
        
    except Exception as e:
        logger.error(f"Targeted scrape failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v2/enrich", response_model=EnrichmentSchema, dependencies=[Depends(verify_api_key)])
async def enrich_entity(request: IntelligentEnrichmentRequest):
    """
    Enrich information about an entity using RAG pipeline
    """
    try:
        enriched_data = rag_pipeline.enrich(
            query=request.query,
            url=str(request.url) if request.url else None,
            deep_search=request.deep_search
        )
        
        # Filter to requested fields if specified
        if request.schema_fields:
            filtered_data = {}
            for field in request.schema_fields:
                if hasattr(enriched_data, field):
                    filtered_data[field] = getattr(enriched_data, field)
            return EnrichmentSchema(**filtered_data)
        
        return enriched_data
        
    except Exception as e:
        logger.error(f"Enrichment failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v2/enrich/batch", response_model=List[EnrichmentSchema], dependencies=[Depends(verify_api_key)])
async def batch_enrich(request: BatchEnrichmentRequest):
    """
    Enrich multiple entities in batch
    """
    try:
        results = rag_pipeline.batch_enrich(
            items=request.items,
            parallel=request.parallel
        )
        return results
        
    except Exception as e:
        logger.error(f"Batch enrichment failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v2/embeddings/index", response_model=Dict[str, Any], dependencies=[Depends(verify_api_key)])
async def index_documents(documents: List[Dict[str, Any]]):
    """
    Index multiple documents into the embeddings database
    """
    try:
        doc_ids = embeddings_db.batch_index(documents)
        
        # Save index
        embeddings_db.save()
        
        return {
            "status": "success",
            "indexed_count": len(doc_ids),
            "document_ids": doc_ids
        }
        
    except Exception as e:
        logger.error(f"Document indexing failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v2/embeddings/stats", response_model=Dict[str, Any], dependencies=[Depends(verify_api_key)])
async def get_embeddings_stats():
    """
    Get statistics about the embeddings database
    """
    try:
        stats = {
            "total_documents": len(embeddings_db.processed_ids),
            "embedding_model": embeddings_db.embedding_model,
            "index_path": str(embeddings_db.content_path),
            "graph_nodes": embeddings_db.graph.number_of_nodes() if embeddings_db.graph else 0,
            "graph_edges": embeddings_db.graph.number_of_edges() if embeddings_db.graph else 0,
            "features": {
                "hybrid_search": True,
                "sql_queries": True,
                "graph_search": True,
                "entity_extraction": True,
                "summarization": True
            }
        }
        return stats
        
    except Exception as e:
        logger.error(f"Failed to get embeddings stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v2/extract/entities", response_model=Dict[str, List[str]], dependencies=[Depends(verify_api_key)])
async def extract_entities(text: str = Query(..., description="Text to extract entities from")):
    """
    Extract named entities from text
    """
    try:
        entities = embeddings_db.extract_entities(text)
        return entities
        
    except Exception as e:
        logger.error(f"Entity extraction failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v2/summarize", response_model=str, dependencies=[Depends(verify_api_key)])
async def summarize_text(
    text: str = Query(..., description="Text to summarize"),
    max_length: int = Query(150, ge=50, le=500, description="Maximum summary length")
):
    """
    Generate summary of text
    """
    try:
        summary = embeddings_db.summarize(text, max_length)
        return summary
        
    except Exception as e:
        logger.error(f"Summarization failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v2/classify", response_model=List[Tuple[str, float]], dependencies=[Depends(verify_api_key)])
async def classify_text(
    text: str = Query(..., description="Text to classify"),
    labels: List[str] = Query(..., description="Classification labels")
):
    """
    Classify text into provided labels
    """
    try:
        results = embeddings_db.classify(text, labels)
        return results
        
    except Exception as e:
        logger.error(f"Classification failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v2/similar/{doc_id}", response_model=List[SearchResult], dependencies=[Depends(verify_api_key)])
async def find_similar_documents(
    doc_id: str,
    limit: int = Query(10, ge=1, le=50, description="Number of similar documents")
):
    """
    Find documents similar to a given document
    """
    try:
        similar_docs = embeddings_db.similar_documents(doc_id, limit)
        return similar_docs
        
    except Exception as e:
        logger.error(f"Similar document search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Background task functions
async def crawl_and_index(seed_urls: List[str], extraction_prompt: str, 
                         max_depth: int, max_pages: int, rules: Dict):
    """
    Background task to crawl and index pages
    """
    try:
        # Perform crawling
        if rules:
            results = intelligent_crawler.crawl_with_rules(seed_urls, rules)
        else:
            results = await intelligent_crawler.crawl(
                seed_urls, max_depth, max_pages, extraction_prompt
            )
        
        # Index crawled data
        documents = []
        for scraped in results:
            doc = {
                'url': scraped.url,
                'title': scraped.title,
                'content': scraped.main_content,
                'metadata': scraped.metadata
            }
            documents.append(doc)
        
        # Batch index
        if documents:
            embeddings_db.batch_index(documents)
            embeddings_db.save()
            logger.info(f"Indexed {len(documents)} documents from crawling")
            
    except Exception as e:
        logger.error(f"Crawl and index failed: {e}")


@app.on_event("startup")
async def startup_event():
    """Initialize components on startup"""
    logger.info("Starting FS - Websets Clone v2 API")
    
    try:
        # Load existing embeddings
        embeddings_db.load()
        logger.info("Embeddings database loaded successfully")
    except Exception as e:
        logger.warning(f"Could not load embeddings database: {e}")
    
    logger.info("All intelligent components initialized")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down FS - Websets Clone v2 API")
    
    try:
        # Save embeddings
        embeddings_db.save()
        logger.info("Embeddings database saved")
    except Exception as e:
        logger.error(f"Failed to save embeddings: {e}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001, reload=True)