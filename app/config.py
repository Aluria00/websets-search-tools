import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class Config:
    BASE_DIR = Path(__file__).parent.parent
    DATA_DIR = BASE_DIR / "data"
    LOGS_DIR = BASE_DIR / "logs"
    
    DATA_DIR.mkdir(exist_ok=True)
    LOGS_DIR.mkdir(exist_ok=True)
    
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    VECTOR_DB_PATH = DATA_DIR / "vector_index.faiss"
    METADATA_PATH = DATA_DIR / "metadata.pkl"
    EMBEDDINGS_PATH = DATA_DIR / "embeddings.npy"
    
    # NEW: txtai embeddings database path
    TXTAI_INDEX_PATH = DATA_DIR / "txtai_index"
    TXTAI_INDEX_PATH.mkdir(exist_ok=True)
    
    CONCURRENT_REQUESTS = int(os.getenv("CONCURRENT_REQUESTS", "8"))
    DOWNLOAD_DELAY = int(os.getenv("DOWNLOAD_DELAY", "1"))
    USER_AGENT = os.getenv("USER_AGENT", "WebsetsClone/1.0")
    
    API_KEY = os.getenv("API_KEY")
    WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
    
    EMBEDDING_MODEL = "all-MiniLM-L6-v2"
    EMBEDDING_DIM = 384
    
    LLM_MODEL = "claude-3-5-haiku-20241022"
    LLM_TEMPERATURE = 0.3
    
    # NEW: ScrapeGraphAI configuration
    SCRAPEGRAPH_LLM_PROVIDER = os.getenv("SCRAPEGRAPH_LLM_PROVIDER", "anthropic")  # anthropic, openai, groq, ollama
    SCRAPEGRAPH_MODEL = os.getenv("SCRAPEGRAPH_MODEL")  # Will use defaults if not set
    SCRAPEGRAPH_HEADLESS = os.getenv("SCRAPEGRAPH_HEADLESS", "true").lower() in {"1", "true", "yes"}
    SCRAPEGRAPH_BROWSER = os.getenv("SCRAPEGRAPH_BROWSER", "chromium")  # chromium, firefox, webkit
    SCRAPEGRAPH_WAIT_TIME = int(os.getenv("SCRAPEGRAPH_WAIT_TIME", "2"))
    
    # NEW: txtai configuration
    TXTAI_EMBEDDING_MODEL = os.getenv("TXTAI_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    TXTAI_HYBRID_SEARCH = os.getenv("TXTAI_HYBRID_SEARCH", "true").lower() in {"1", "true", "yes"}
    TXTAI_GRAPH_BACKEND = os.getenv("TXTAI_GRAPH_BACKEND", "networkx")
    TXTAI_SUMMARIZATION_MODEL = os.getenv("TXTAI_SUMMARIZATION_MODEL", "sshleifer/distilbart-cnn-12-6")
    TXTAI_NER_MODEL = os.getenv("TXTAI_NER_MODEL", "dslim/bert-base-NER")
    
    # NEW: Hybrid search weights
    SEARCH_FUSION_WEIGHTS = {
        'vector': float(os.getenv("SEARCH_WEIGHT_VECTOR", "0.4")),
        'keyword': float(os.getenv("SEARCH_WEIGHT_KEYWORD", "0.2")),
        'sql': float(os.getenv("SEARCH_WEIGHT_SQL", "0.15")),
        'graph': float(os.getenv("SEARCH_WEIGHT_GRAPH", "0.15")),
        'semantic': float(os.getenv("SEARCH_WEIGHT_SEMANTIC", "0.1"))
    }
    
    # NEW: RAG pipeline configuration
    RAG_DEEP_SEARCH_ENABLED = os.getenv("RAG_DEEP_SEARCH_ENABLED", "true").lower() in {"1", "true", "yes"}
    RAG_MAX_CONTEXT_DOCS = int(os.getenv("RAG_MAX_CONTEXT_DOCS", "10"))
    RAG_CONFIDENCE_THRESHOLD = float(os.getenv("RAG_CONFIDENCE_THRESHOLD", "0.5"))
    RAG_PARALLEL_ENRICHMENT = os.getenv("RAG_PARALLEL_ENRICHMENT", "true").lower() in {"1", "true", "yes"}
    
    # Firecrawl integration
    FIRECRAWL_API_KEY = os.getenv("FIRECRAWL_API_KEY")
    FIRECRAWL_BASE_URL = os.getenv("FIRECRAWL_BASE_URL", "https://api.firecrawl.dev")
    USE_FIRECRAWL_DEFAULT = os.getenv("USE_FIRECRAWL_DEFAULT", "true").lower() in {"1", "true", "yes"}
    FIRECRAWL_TIMEOUT_SEC = int(os.getenv("FIRECRAWL_TIMEOUT_SEC", "25"))
    FIRECRAWL_ONLY = os.getenv("FIRECRAWL_ONLY", "false").lower() in {"1", "true", "yes"}
    SERPAPI_KEY = os.getenv("SERPAPI_KEY")
    CUSTOM_SERP_BASE_URL = os.getenv("CUSTOM_SERP_BASE_URL")  # e.g., https://your-server
    CUSTOM_SERP_ACCESS_TOKEN = os.getenv("CUSTOM_SERP_ACCESS_TOKEN")

    MAX_CRAWL_DEPTH = 3
    MAX_PAGES_PER_DOMAIN = 100
    
    SEARCH_TOP_K = 50
    SEARCH_THRESHOLD = 0.7
    
    CELERY_BROKER_URL = REDIS_URL
    CELERY_RESULT_BACKEND = REDIS_URL
    CELERY_TASK_SERIALIZER = "json"
    CELERY_RESULT_SERIALIZER = "json"
    CELERY_ACCEPT_CONTENT = ["json"]
    CELERY_TIMEZONE = "UTC"
    CELERY_ENABLE_UTC = True

config = Config()