import pytest
import numpy as np
from pathlib import Path
import tempfile
import pickle

from search.embeddings import EmbeddingGenerator, TextPreprocessor
from search.index import VectorIndex, HybridIndex
from search.semantic import SemanticSearch, QueryProcessor
from app.models import SearchQuery

@pytest.fixture
def sample_data():
    return [
        {
            'url': 'https://example.com/ai-startup',
            'title': 'AI Startup in San Francisco',
            'content': 'An innovative AI startup building machine learning solutions for healthcare. Founded in 2023 with 25 employees.',
            'embedding': np.random.rand(384).tolist(),
            'metadata': {'location': 'San Francisco', 'industry': 'AI/Healthcare'}
        },
        {
            'url': 'https://example.com/tech-company',
            'title': 'Tech Company Using React',
            'content': 'A technology company specializing in web development using React and Node.js. Team of 40 people.',
            'embedding': np.random.rand(384).tolist(),
            'metadata': {'tech_stack': ['React', 'Node.js'], 'size': '40'}
        }
    ]

class TestEmbeddingGenerator:
    def test_generate_embedding(self):
        generator = EmbeddingGenerator()
        text = "This is a test sentence for embedding generation."
        embedding = generator.generate_embedding(text)
        
        assert isinstance(embedding, np.ndarray)
        assert embedding.shape == (384,)
        assert -1 <= embedding.min() <= embedding.max() <= 1
    
    def test_batch_generate_embeddings(self):
        generator = EmbeddingGenerator()
        texts = [
            "First test sentence.",
            "Second test sentence.",
            "Third test sentence."
        ]
        embeddings = generator.batch_generate_embeddings(texts)
        
        assert isinstance(embeddings, np.ndarray)
        assert embeddings.shape == (3, 384)
    
    def test_empty_text_handling(self):
        generator = EmbeddingGenerator()
        embedding = generator.generate_embedding("")
        
        assert isinstance(embedding, np.ndarray)
        assert np.all(embedding == 0)

class TestTextPreprocessor:
    def test_clean_text(self):
        text = "  This   is   a   test   with   spaces.  "
        cleaned = TextPreprocessor.clean_text(text)
        
        assert cleaned == "This is a test with spaces."
    
    def test_chunk_text(self):
        text = "A" * 1000
        chunks = TextPreprocessor.chunk_text(text, chunk_size=100, overlap=10)
        
        assert len(chunks) > 1
        assert all(len(chunk) <= 100 for chunk in chunks)
    
    def test_extract_key_sentences(self):
        text = "First sentence. Second sentence. Third sentence. Fourth sentence. Fifth sentence. Sixth sentence."
        extracted = TextPreprocessor.extract_key_sentences(text, num_sentences=3)
        
        assert len(extracted.split('.')) <= 4

class TestVectorIndex:
    def test_add_and_search(self, sample_data):
        index = VectorIndex(dimension=384)
        
        embeddings = np.array([item['embedding'] for item in sample_data])
        metadata = [{k: v for k, v in item.items() if k != 'embedding'} 
                   for item in sample_data]
        
        index.add_embeddings(embeddings, metadata)
        
        assert index.index.ntotal == 2
        
        query_embedding = np.random.rand(384)
        results = index.search(query_embedding, k=2)
        
        assert len(results) <= 2
        assert all('metadata' in r for r in results)
        assert all('score' in r for r in results)
    
    def test_save_and_load(self, sample_data, tmp_path):
        index = VectorIndex(dimension=384)
        
        embeddings = np.array([item['embedding'] for item in sample_data])
        metadata = [{k: v for k, v in item.items() if k != 'embedding'} 
                   for item in sample_data]
        
        index.add_embeddings(embeddings, metadata)
        
        index_path = tmp_path / "test_index.faiss"
        metadata_path = tmp_path / "test_metadata.pkl"
        
        index.save(index_path, metadata_path)
        
        assert index_path.exists()
        assert metadata_path.exists()
        
        new_index = VectorIndex(dimension=384)
        success = new_index.load(index_path, metadata_path)
        
        assert success
        assert new_index.index.ntotal == 2

class TestSemanticSearch:
    def test_search_with_query(self, sample_data, tmp_path):
        data_path = tmp_path / "test_embeddings.pkl"
        with open(data_path, 'wb') as f:
            pickle.dump(sample_data, f)
        
        search_engine = SemanticSearch(use_hybrid=False)
        search_engine.build_index(data_path)
        
        query = SearchQuery(
            query="AI startup in San Francisco",
            k=2,
            threshold=0.0
        )
        
        results = search_engine.search(query)
        
        assert len(results) <= 2
        assert all(hasattr(r, 'url') for r in results)
        assert all(hasattr(r, 'score') for r in results)

class TestQueryProcessor:
    def test_parse_complex_query(self):
        query = "AI startups in San Francisco with <50 employees using React funded in the last year"
        parsed = QueryProcessor.parse_complex_query(query)
        
        assert 'main_query' in parsed
        assert 'filters' in parsed
        assert 'sub_queries' in parsed
        
        assert 'location' in parsed['filters']
        assert parsed['filters']['location'] == 'San Francisco'
        
        assert 'max_employees' in parsed['filters']
        assert parsed['filters']['max_employees'] == 50
    
    def test_generate_sub_queries(self):
        query = "AI startup company"
        sub_queries = QueryProcessor.generate_sub_queries(query)
        
        assert len(sub_queries) <= 3
        assert query in sub_queries

@pytest.mark.asyncio
async def test_api_endpoints():
    from fastapi.testclient import TestClient
    from app.main import app
    
    client = TestClient(app)
    
    response = client.get("/")
    assert response.status_code == 200
    assert "name" in response.json()
    
    response = client.get("/health")
    assert response.status_code == 200
    assert "status" in response.json()

if __name__ == "__main__":
    pytest.main([__file__, "-v"])