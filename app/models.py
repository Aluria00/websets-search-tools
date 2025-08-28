from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, HttpUrl
from datetime import datetime
from enum import Enum

class TaskStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class WebsetCreate(BaseModel):
    query: str = Field(..., description="Semantic search query")
    k: int = Field(50, description="Number of results to return", ge=1, le=500)
    enrich: bool = Field(True, description="Whether to enrich results with AI")
    filters: Optional[Dict[str, Any]] = Field(None, description="Additional filters")
    webhook_url: Optional[HttpUrl] = Field(None, description="Webhook for notifications")

class WebsetProperty(BaseModel):
    name: str
    value: Any
    confidence: float = Field(..., ge=0.0, le=1.0)
    source: Optional[str] = None

class WebsetItem(BaseModel):
    url: str
    title: str
    content_snippet: str = Field(..., max_length=500)
    properties: List[WebsetProperty] = []
    reasoning: str
    references: List[str] = []
    verified: bool = False
    score: float = Field(..., ge=0.0, le=1.0)
    enriched_at: Optional[datetime] = None

class WebsetResponse(BaseModel):
    task_id: str
    status: TaskStatus
    query: str
    created_at: datetime
    updated_at: datetime
    results: Optional[List[WebsetItem]] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = {}

class CrawlRequest(BaseModel):
    seed_urls: List[HttpUrl]
    max_depth: int = Field(3, ge=1, le=10)
    max_pages: int = Field(100, ge=1, le=10000)
    allowed_domains: Optional[List[str]] = None
    exclude_patterns: Optional[List[str]] = None

class CrawledPage(BaseModel):
    url: str
    title: Optional[str]
    content: str
    html: Optional[str]
    metadata: Dict[str, Any] = {}
    crawled_at: datetime
    
class EmbeddingData(BaseModel):
    url: str
    content: str
    embedding: List[float]
    metadata: Dict[str, Any] = {}

class SearchQuery(BaseModel):
    query: str
    k: int = Field(50, ge=1, le=500)
    threshold: float = Field(0.7, ge=0.0, le=1.0)
    filters: Optional[Dict[str, Any]] = None
    rerank: bool = False

class SearchResult(BaseModel):
    url: str
    title: str
    content_snippet: str
    score: float
    metadata: Dict[str, Any] = {}

class EnrichmentRequest(BaseModel):
    items: List[SearchResult]
    properties_to_extract: List[str] = [
        "company_name",
        "company_size", 
        "funding_stage",
        "tech_stack",
        "contact_email",
        "location",
        "industry"
    ]
    use_tools: bool = True

class EnrichmentResult(BaseModel):
    original: SearchResult
    properties: Dict[str, Any]
    reasoning: str
    confidence: float
    sources: List[str] = []

class WebhookPayload(BaseModel):
    event_type: str
    task_id: str
    status: TaskStatus
    data: Optional[Dict[str, Any]] = None
    timestamp: datetime