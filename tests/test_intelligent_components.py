"""
Comprehensive tests for intelligent components:
- ScrapeGraphAI intelligent scraper
- txtai embeddings database
- Hybrid search system
- RAG enrichment pipeline
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, MagicMock
import tempfile
from pathlib import Path
import json

# Import components to test
from crawler.intelligent_scraper import IntelligentScraper, IntelligentCrawler, ScrapedData
from search.txtai_embeddings import TxtaiEmbeddingsDatabase
from search.hybrid_search import AdvancedHybridSearch
from enrichment.rag_enrichment import RAGEnrichmentPipeline, EnrichmentSchema


class TestIntelligentScraper:
    """Test ScrapeGraphAI intelligent scraper"""
    
    @pytest.fixture
    def scraper(self):
        """Create mock scraper for testing"""
        with patch('crawler.intelligent_scraper.SmartScraperGraph') as mock_scraper:
            scraper = IntelligentScraper(llm_provider="mock")
            scraper.llm_config = {"test": True}
            return scraper
    
    def test_scraper_initialization(self, scraper):
        """Test scraper initialization"""
        assert scraper.llm_provider == "mock"
        assert scraper.llm_config is not None
        assert scraper.processed_urls == set()
        assert scraper.content_hashes == set()
    
    @patch('crawler.intelligent_scraper.SmartScraperGraph')
    def test_scrape_single_page_success(self, mock_graph, scraper):
        """Test successful single page scraping"""
        # Mock response
        mock_result = {
            'title': 'Test Company',
            'content': 'This is a test company that does AI.',
            'companies': ['Test Company'],
            'technologies': ['AI', 'Python']
        }
        mock_graph.return_value.run.return_value = mock_result
        
        # Test scraping
        result = scraper.scrape_single_page(
            url="https://example.com",
            extraction_prompt="Extract company information"
        )
        
        assert result is not None
        assert result.url == "https://example.com"
        assert result.title == "Test Company"
        assert result.main_content == "This is a test company that does AI."
        assert 'Test Company' in result.extracted_entities['organizations']
        assert result.confidence_score > 0
    
    @patch('crawler.intelligent_scraper.SmartScraperGraph')
    def test_scrape_single_page_duplicate(self, mock_graph, scraper):
        """Test duplicate URL handling"""
        mock_result = {'title': 'Test', 'content': 'Content'}
        mock_graph.return_value.run.return_value = mock_result
        
        # First scrape
        result1 = scraper.scrape_single_page(
            url="https://example.com",
            extraction_prompt="Extract info"
        )
        
        # Second scrape of same URL
        result2 = scraper.scrape_single_page(
            url="https://example.com",
            extraction_prompt="Extract info"
        )
        
        assert result1 is not None
        assert result2 is None  # Should return None for duplicate
    
    @patch('crawler.intelligent_scraper.SmartScraperGraph')
    def test_batch_scrape(self, mock_graph, scraper):
        """Test batch scraping functionality"""
        mock_result = {'title': 'Test', 'content': 'Content'}
        mock_graph.return_value.run.return_value = mock_result
        
        urls = [
            "https://example1.com",
            "https://example2.com",
            "https://example3.com"
        ]
        
        results = scraper.batch_scrape(
            urls=urls,
            extraction_prompt="Extract info",
            parallel=False  # Use sequential for testing
        )
        
        assert len(results) == 3
        for result in results:
            assert result.title == "Test"
            assert result.main_content == "Content"


class TestTxtaiEmbeddingsDatabase:
    """Test txtai embeddings database"""
    
    @pytest.fixture
    def temp_db(self):
        """Create temporary database for testing"""
        with tempfile.TemporaryDirectory() as temp_dir:
            db = TxtaiEmbeddingsDatabase(
                embedding_model="sentence-transformers/all-MiniLM-L6-v2",
                content_path=Path(temp_dir),
                hybrid_search=True
            )
            yield db
    
    def test_database_initialization(self, temp_db):
        """Test database initialization"""
        assert temp_db.embedding_model == "sentence-transformers/all-MiniLM-L6-v2"
        assert temp_db.hybrid_search == True
        assert temp_db.processed_ids == set()
        assert isinstance(temp_db.document_metadata, dict)
    
    def test_index_single_document(self, temp_db):
        """Test indexing a single document"""
        document = {
            'url': 'https://example.com',
            'title': 'Test Company',
            'content': 'This is a test company that builds AI software.',
            'metadata': {'domain': 'example.com', 'category': 'tech'}
        }
        
        doc_id = temp_db.index_document(document)
        
        assert doc_id is not None
        assert doc_id in temp_db.processed_ids
        assert doc_id in temp_db.document_metadata
        assert temp_db.document_metadata[doc_id]['url'] == document['url']
    
    def test_batch_index_documents(self, temp_db):
        """Test batch indexing of documents"""
        documents = [
            {
                'url': f'https://example{i}.com',
                'title': f'Company {i}',
                'content': f'This is company {i} content.',
                'metadata': {'id': i}
            }
            for i in range(5)
        ]
        
        doc_ids = temp_db.batch_index(documents, batch_size=2)
        
        assert len(doc_ids) == 5
        assert len(temp_db.processed_ids) == 5
        for doc_id in doc_ids:
            assert doc_id in temp_db.document_metadata
    
    def test_search_functionality(self, temp_db):
        """Test search functionality"""
        # Index some test documents
        documents = [
            {
                'url': 'https://ai-company.com',
                'title': 'AI Startup',
                'content': 'We build artificial intelligence software for enterprises.',
                'metadata': {'industry': 'AI'}
            },
            {
                'url': 'https://fintech-co.com',
                'title': 'Fintech Company',
                'content': 'Financial technology solutions for banks.',
                'metadata': {'industry': 'Fintech'}
            }
        ]
        
        temp_db.batch_index(documents)
        
        # Search for AI-related content
        results = temp_db.search('artificial intelligence', limit=5)
        
        assert len(results) > 0
        # AI company should be more relevant
        ai_result = next((r for r in results if 'ai-company.com' in r.url), None)
        assert ai_result is not None
        assert ai_result.score > 0
    
    @patch('search.txtai_embeddings.Entity')
    def test_entity_extraction(self, mock_entity, temp_db):
        """Test entity extraction functionality"""
        # Mock entity extraction results
        mock_entities = [
            {'text': 'Apple Inc', 'type': 'ORG'},
            {'text': 'Tim Cook', 'type': 'PER'},
            {'text': 'California', 'type': 'LOC'}
        ]
        mock_entity.return_value.return_value = mock_entities
        
        text = "Apple Inc CEO Tim Cook announced new products from California."
        entities = temp_db.extract_entities(text)
        
        assert 'organizations' in entities
        assert 'people' in entities
        assert 'locations' in entities
        assert 'Apple Inc' in entities['organizations']
        assert 'Tim Cook' in entities['people']
        assert 'California' in entities['locations']


class TestAdvancedHybridSearch:
    """Test hybrid search system"""
    
    @pytest.fixture
    def mock_embeddings_db(self):
        """Create mock embeddings database"""
        mock_db = Mock(spec=TxtaiEmbeddingsDatabase)
        mock_db.search.return_value = [
            Mock(url="https://example1.com", title="Test 1", content_snippet="Content 1", 
                 score=0.9, metadata={}, source="vector"),
            Mock(url="https://example2.com", title="Test 2", content_snippet="Content 2", 
                 score=0.8, metadata={}, source="vector")
        ]
        mock_db.sql_search.return_value = [
            {'url': 'https://example3.com', 'title': 'SQL Test', 'content': 'SQL Content'}
        ]
        mock_db.extract_entities.return_value = {
            'organizations': ['TestCorp'],
            'people': ['John Doe']
        }
        mock_db.graph_search.return_value = [
            {'url': 'https://example4.com', 'title': 'Graph Test'}
        ]
        return mock_db
    
    @pytest.fixture
    def hybrid_search(self, mock_embeddings_db):
        """Create hybrid search instance"""
        return AdvancedHybridSearch(mock_embeddings_db)
    
    def test_hybrid_search_initialization(self, hybrid_search):
        """Test hybrid search initialization"""
        assert len(hybrid_search.strategies) > 0
        assert 'vector' in hybrid_search.strategies
        assert 'keyword' in hybrid_search.strategies
        assert 'sql' in hybrid_search.strategies
        assert 'graph' in hybrid_search.strategies
    
    def test_search_with_multiple_strategies(self, hybrid_search, mock_embeddings_db):
        """Test search using multiple strategies"""
        results = hybrid_search.search(
            query="AI startups",
            limit=10,
            strategies=['vector', 'keyword', 'sql']
        )
        
        assert len(results) > 0
        # Check that results have fusion scores
        for result in results:
            assert hasattr(result, 'combined_score')
            assert hasattr(result, 'individual_scores')
            assert hasattr(result, 'sources')
    
    def test_search_with_filters(self, hybrid_search):
        """Test search with filters"""
        filters = {'industry': 'AI', 'funding_stage': 'Series A'}
        
        results = hybrid_search.search(
            query="startups",
            limit=5,
            filters=filters,
            strategies=['vector']
        )
        
        # Should call embeddings_db.search with filters
        hybrid_search.embeddings_db.search.assert_called()
    
    def test_result_diversification(self, hybrid_search, mock_embeddings_db):
        """Test result diversification"""
        # Mock similar results
        similar_results = [
            Mock(url="https://example1.com", title="Test Company", 
                 content_snippet="AI software company", combined_score=0.9),
            Mock(url="https://example1.com/about", title="Test Company About", 
                 content_snippet="About our AI software", combined_score=0.85)
        ]
        
        diversified = hybrid_search._diversify_results(similar_results, diversity_factor=0.5)
        
        # Second result should have reduced score due to similarity
        assert diversified[1].combined_score < similar_results[1].combined_score


class TestRAGEnrichmentPipeline:
    """Test RAG enrichment pipeline"""
    
    @pytest.fixture
    def mock_components(self):
        """Create mock components for RAG pipeline"""
        mock_embeddings_db = Mock(spec=TxtaiEmbeddingsDatabase)
        mock_scraper = Mock()
        
        # Mock search results
        mock_search_results = [
            Mock(url="https://company.com", title="Test Company", 
                 content_snippet="AI startup with $10M funding", 
                 score=0.9, metadata={'industry': 'AI'})
        ]
        mock_embeddings_db.search.return_value = mock_search_results
        mock_embeddings_db.extract_entities.return_value = {
            'organizations': ['Test Company'],
            'money': ['$10M']
        }
        
        return mock_embeddings_db, mock_scraper
    
    @pytest.fixture
    def rag_pipeline(self, mock_components):
        """Create RAG pipeline with mocks"""
        mock_embeddings_db, mock_scraper = mock_components
        
        with patch('enrichment.rag_enrichment.ChatAnthropic') as mock_llm:
            # Mock LLM response
            mock_response = Mock()
            mock_response.content = json.dumps({
                'company_name': 'Test Company',
                'funding_stage': 'Series A',
                'total_funding': '$10M',
                'technologies': ['AI', 'Machine Learning'],
                'confidence_scores': {'company_name': 0.95, 'funding_stage': 0.8}
            })
            mock_llm.return_value.invoke.return_value = mock_response
            
            pipeline = RAGEnrichmentPipeline(
                embeddings_db=mock_embeddings_db,
                scraper=mock_scraper
            )
            return pipeline
    
    def test_enrichment_pipeline_initialization(self, rag_pipeline):
        """Test RAG pipeline initialization"""
        assert rag_pipeline.embeddings_db is not None
        assert rag_pipeline.scraper is not None
        assert rag_pipeline.llm is not None
    
    def test_single_entity_enrichment(self, rag_pipeline):
        """Test enriching a single entity"""
        result = rag_pipeline.enrich(
            query="Test Company",
            deep_search=False
        )
        
        assert isinstance(result, EnrichmentSchema)
        assert result.company_name == "Test Company"
        assert result.funding_stage == "Series A"
        assert result.total_funding == "$10M"
        assert 'AI' in result.technologies
        assert len(result.sources) > 0
    
    def test_batch_enrichment(self, rag_pipeline):
        """Test batch enrichment"""
        items = [
            {'query': 'Company A'},
            {'query': 'Company B', 'url': 'https://companyb.com'}
        ]
        
        results = rag_pipeline.batch_enrich(items, parallel=False)
        
        assert len(results) == 2
        for result in results:
            assert isinstance(result, EnrichmentSchema)
    
    @patch('enrichment.rag_enrichment.RAGEnrichmentPipeline._deep_search')
    def test_deep_search_integration(self, mock_deep_search, rag_pipeline):
        """Test deep search functionality"""
        # Mock deep search results
        mock_deep_search.return_value = {
            'employee_count': '50-100',
            'headquarters': 'San Francisco, CA'
        }
        
        result = rag_pipeline.enrich(
            query="Test Company",
            deep_search=True
        )
        
        mock_deep_search.assert_called_once()
        assert isinstance(result, EnrichmentSchema)


class TestIntegrationScenarios:
    """Test integration scenarios combining multiple components"""
    
    @pytest.fixture
    def integrated_system(self):
        """Create integrated system for testing"""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create real components with minimal configuration
            embeddings_db = TxtaiEmbeddingsDatabase(
                content_path=Path(temp_dir),
                hybrid_search=True
            )
            
            with patch('crawler.intelligent_scraper.SmartScraperGraph'):
                scraper = IntelligentScraper(llm_provider="mock")
                
            hybrid_search = AdvancedHybridSearch(embeddings_db)
            
            with patch('enrichment.rag_enrichment.ChatAnthropic'):
                rag_pipeline = RAGEnrichmentPipeline(embeddings_db, scraper)
            
            yield {
                'embeddings_db': embeddings_db,
                'scraper': scraper,
                'hybrid_search': hybrid_search,
                'rag_pipeline': rag_pipeline
            }
    
    def test_full_workflow_crawl_index_search(self, integrated_system):
        """Test full workflow: crawl -> index -> search"""
        embeddings_db = integrated_system['embeddings_db']
        
        # Step 1: Index some documents (simulating crawl results)
        documents = [
            {
                'url': 'https://startup1.com',
                'title': 'AI Startup One',
                'content': 'We are building AI software for healthcare.',
                'metadata': {'industry': 'AI', 'sector': 'Healthcare'}
            },
            {
                'url': 'https://startup2.com',
                'title': 'Fintech Startup Two',
                'content': 'Financial technology solutions for small businesses.',
                'metadata': {'industry': 'Fintech', 'sector': 'SMB'}
            }
        ]
        
        doc_ids = embeddings_db.batch_index(documents)
        assert len(doc_ids) == 2
        
        # Step 2: Search
        results = embeddings_db.search('AI healthcare', limit=5)
        assert len(results) > 0
        
        # AI startup should rank higher for AI healthcare query
        top_result = results[0]
        assert 'startup1.com' in top_result.url
    
    def test_search_to_enrichment_workflow(self, integrated_system):
        """Test workflow: search -> enrich results"""
        embeddings_db = integrated_system['embeddings_db']
        rag_pipeline = integrated_system['rag_pipeline']
        
        # Index a document
        document = {
            'url': 'https://testcorp.com',
            'title': 'TestCorp Inc.',
            'content': 'TestCorp is a Series B startup with 100 employees building AI tools.',
            'metadata': {'company_stage': 'Series B'}
        }
        
        embeddings_db.index_document(document)
        
        # Search for the company
        search_results = embeddings_db.search('TestCorp', limit=1)
        assert len(search_results) == 1
        
        # Enrich the search result
        with patch.object(rag_pipeline, '_extract_from_context') as mock_extract:
            mock_extract.return_value = {
                'company_name': 'TestCorp Inc.',
                'funding_stage': 'Series B',
                'employee_count': '100',
                'technologies': ['AI'],
                'sources': ['https://testcorp.com']
            }
            
            enriched = rag_pipeline.enrich('TestCorp', deep_search=False)
            
            assert enriched.company_name == 'TestCorp Inc.'
            assert enriched.funding_stage == 'Series B'


# Fixtures and utilities
@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests"""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


class TestAPIIntegration:
    """Test API integration with new components"""
    
    @pytest.mark.asyncio
    async def test_api_v2_endpoints_structure(self):
        """Test that v2 API endpoints are properly structured"""
        from app.api_v2 import app
        
        # Check that app is properly configured
        assert app.title == "FS - Websets Clone v2"
        assert app.version == "2.0.0"
        
        # Check key routes exist
        routes = [route.path for route in app.routes]
        expected_routes = [
            "/",
            "/v2/search/intelligent",
            "/v2/crawl/intelligent", 
            "/v2/enrich",
            "/v2/embeddings/index"
        ]
        
        for expected_route in expected_routes:
            assert expected_route in routes


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])