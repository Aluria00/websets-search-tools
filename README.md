# FS - Websets Clone

An open-source AI-powered web search and enrichment tool that transforms unstructured web data into structured datasets. Built as a functional clone of Exa's Websets application.

## Features

- **Distributed Web Crawling**: Scalable web scraping with respect for robots.txt
- **Semantic Search**: Neural search using transformer embeddings
- **AI Enrichment**: Automatic data enrichment using LLMs (company info, emails, tech stacks)
- **Vector Database**: Fast similarity search using FAISS
- **Async Processing**: Background job processing with Celery
- **RESTful API**: FastAPI endpoints for creating and managing websets
- **Structured Output**: JSON responses with properties, reasoning, and verification

## Tech Stack

- **Language**: Python 3.10+
- **Crawling**: Scrapy
- **Embeddings**: Sentence Transformers (all-MiniLM-L6-v2)
- **Vector DB**: FAISS (local) / Pinecone (production)
- **AI Agents**: LangChain with Claude 3.5 Haiku
- **API**: FastAPI
- **Async**: Celery + Redis
- **Storage**: Local files / S3-compatible (MinIO)

## Quick Start

### Prerequisites

- Python 3.10+
- Redis server
- Docker (optional)

### Installation

1. Clone the repository:
```bash
git clone https://github.com/yourusername/websets-clone.git
cd websets-clone
```

2. Create virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your API keys
```

5. Start Redis:
```bash
redis-server
```

6. Run the application:
```bash
# Start Celery worker
celery -A app.tasks worker --loglevel=info

# Start API server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Usage

### Create a Webset

```bash
curl -X POST "http://localhost:8000/websets" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "AI startups in San Francisco with <50 employees",
    "k": 50,
    "enrich": true
  }'
```

### Get Results

```bash
curl "http://localhost:8000/websets/{task_id}"
```

## Docker Deployment

```bash
docker-compose up -d
```

## API Documentation

Visit `http://localhost:8000/docs` for interactive API documentation.

## Project Structure

```
websets-clone/
├── app/
│   ├── __init__.py
│   ├── main.py           # FastAPI application
│   ├── models.py         # Pydantic models
│   ├── tasks.py          # Celery tasks
│   └── config.py         # Configuration
├── crawler/
│   ├── __init__.py
│   ├── spiders/          # Scrapy spiders
│   └── pipelines.py      # Data pipelines
├── search/
│   ├── __init__.py
│   ├── embeddings.py     # Embedding generation
│   ├── index.py          # Vector indexing
│   └── semantic.py       # Semantic search
├── enrichment/
│   ├── __init__.py
│   ├── agents.py         # LangChain agents
│   └── tools.py          # Enrichment tools
├── data/                 # Data storage
├── tests/                # Test suite
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

## Testing

```bash
pytest tests/ -v --cov=app
```

## Performance

- Embedding generation: ~100 docs/second (CPU), ~1000 docs/second (GPU)
- Semantic search: <100ms for 1M documents
- Enrichment: 2-5 seconds per entity (async)

## Limitations

- Not real-time (requires periodic recrawling)
- LLM costs for enrichment (~$0.001 per entity)
- Respects robots.txt and rate limits

## Contributing

Please read CONTRIBUTING.md for contribution guidelines.

## License

MIT License - see LICENSE file for details.

## Ethical Considerations

This tool is designed for legitimate research and business use cases. Users must:
- Respect robots.txt and website terms of service
- Implement appropriate rate limiting
- Comply with data privacy regulations (GDPR/CCPA)
- Not use for unauthorized data collection

## Acknowledgments

Inspired by Exa's Websets. Built with open-source tools and libraries.