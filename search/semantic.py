from typing import List, Dict, Any, Optional, Tuple
import numpy as np
from pathlib import Path
from search.embeddings import EmbeddingGenerator, TextPreprocessor
from search.index import VectorIndex, HybridIndex
from app.config import config
from app.models import SearchQuery, SearchResult
import logging
import re

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SemanticSearch:
    def __init__(self, index_type: str = "flat", use_hybrid: bool = True):
        self.embedding_generator = EmbeddingGenerator()
        self.preprocessor = TextPreprocessor()
        
        if use_hybrid:
            self.index = HybridIndex()
        else:
            self.index = VectorIndex(index_type=index_type)
        
        self.use_hybrid = use_hybrid
        self.loaded = False
    
    def load_index(self) -> bool:
        success = self.index.load()
        if success:
            self.loaded = True
            logger.info("Index loaded successfully")
        else:
            logger.warning("Failed to load index")
        return success
    
    def build_index(self, data_path: Path = None):
        if data_path is None:
            data_path = config.DATA_DIR / "embeddings.pkl"
        
        if not data_path.exists():
            logger.error(f"Data file not found: {data_path}")
            return False
        
        import pickle
        with open(data_path, 'rb') as f:
            data = pickle.load(f)
        
        if not data:
            logger.error("No data to index")
            return False
        
        embeddings = np.array([item['embedding'] for item in data])
        metadata = []
        texts = []
        
        for item in data:
            meta = {
                'url': item['url'],
                'title': item.get('title', ''),
                'content': item.get('content', ''),
                'metadata': item.get('metadata', {}),
                'crawled_at': item.get('crawled_at')
            }
            metadata.append(meta)
            texts.append(f"{meta['title']} {meta['content']}")
        
        self.index.add_embeddings(embeddings, metadata)
        
        if self.use_hybrid and hasattr(self.index, 'add_text_index'):
            self.index.add_text_index(texts)
        
        self.index.save()
        self.loaded = True
        
        logger.info(f"Built index with {len(data)} documents")
        return True
    
    def search(self, query: SearchQuery) -> List[SearchResult]:
        if not self.loaded:
            if not self.load_index():
                logger.error("Index not loaded")
                return []
        
        processed_query = self.preprocessor.clean_text(query.query)
        
        query_embedding = self.embedding_generator.query_embedding(processed_query)
        
        if self.use_hybrid and hasattr(self.index, 'hybrid_search'):
            results = self.index.hybrid_search(
                query_embedding=query_embedding,
                query_text=processed_query,
                k=query.k,
                alpha=0.7
            )
        else:
            results = self.index.search(
                query_embedding=query_embedding,
                k=query.k,
                threshold=query.threshold
            )
        
        if query.filters:
            results = self._apply_filters(results, query.filters)
        
        if query.rerank:
            results = self._rerank_results(results, processed_query)
        
        search_results = []
        for result in results:
            meta = result['metadata']
            search_result = SearchResult(
                url=meta['url'],
                title=meta.get('title', ''),
                content_snippet=meta.get('content', '')[:500],
                score=result['score'],
                metadata=meta.get('metadata', {})
            )
            search_results.append(search_result)
        
        return search_results
    
    def multi_query_search(self, queries: List[str], k: int = 50) -> List[SearchResult]:
        all_results = {}
        
        for query_text in queries:
            query = SearchQuery(query=query_text, k=k*2)
            results = self.search(query)
            
            for result in results:
                if result.url not in all_results:
                    all_results[result.url] = result
                else:
                    all_results[result.url].score = max(
                        all_results[result.url].score,
                        result.score
                    )
        
        sorted_results = sorted(
            all_results.values(),
            key=lambda x: x.score,
            reverse=True
        )[:k]
        
        return sorted_results
    
    def _apply_filters(self, results: List[Dict], filters: Dict[str, Any]) -> List[Dict]:
        filtered = []
        
        for result in results:
            meta = result.get('metadata', {})
            passed = True
            
            for key, value in filters.items():
                if key == 'domain':
                    from urllib.parse import urlparse
                    domain = urlparse(meta.get('url', '')).netloc
                    if value not in domain:
                        passed = False
                        break
                
                elif key == 'date_after':
                    crawled_at = meta.get('crawled_at', '')
                    if crawled_at < value:
                        passed = False
                        break
                
                elif key == 'min_content_length':
                    content = meta.get('content', '')
                    if len(content) < value:
                        passed = False
                        break
                
                elif key in meta.get('metadata', {}):
                    if meta['metadata'][key] != value:
                        passed = False
                        break
            
            if passed:
                filtered.append(result)
        
        return filtered
    
    def _rerank_results(self, results: List[Dict], query: str) -> List[Dict]:
        try:
            from sentence_transformers import CrossEncoder
            
            model = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')
            
            pairs = []
            for result in results:
                text = f"{result['metadata'].get('title', '')} {result['metadata'].get('content', '')}"
                pairs.append([query, text])
            
            if pairs:
                scores = model.predict(pairs)
                
                for i, result in enumerate(results):
                    result['rerank_score'] = float(scores[i])
                    result['score'] = 0.7 * result['score'] + 0.3 * result['rerank_score']
                
                results = sorted(results, key=lambda x: x['score'], reverse=True)
        
        except ImportError:
            logger.warning("CrossEncoder not available, skipping reranking")
        
        return results

class QueryProcessor:
    @staticmethod
    def parse_complex_query(query: str) -> Dict[str, Any]:
        parsed = {
            'main_query': query,
            'filters': {},
            'sub_queries': []
        }
        
        location_pattern = r'in\s+([A-Z][a-zA-Z\s]+?)(?:\s+with|\s+using|\s+and|$)'
        location_match = re.search(location_pattern, query)
        if location_match:
            parsed['filters']['location'] = location_match.group(1).strip()
        
        size_pattern = r'<\s*(\d+)\s*employees|(\d+)\s*-\s*(\d+)\s*employees'
        size_match = re.search(size_pattern, query)
        if size_match:
            if size_match.group(1):
                parsed['filters']['max_employees'] = int(size_match.group(1))
            elif size_match.group(2) and size_match.group(3):
                parsed['filters']['min_employees'] = int(size_match.group(2))
                parsed['filters']['max_employees'] = int(size_match.group(3))
        
        tech_pattern = r'using\s+([A-Za-z,\s]+?)(?:\s+with|\s+and|$)'
        tech_match = re.search(tech_pattern, query)
        if tech_match:
            techs = [t.strip() for t in tech_match.group(1).split(',')]
            parsed['filters']['tech_stack'] = techs
        
        funding_pattern = r'funded\s+in\s+(?:the\s+)?(?:last\s+)?(\d+)\s+year'
        funding_match = re.search(funding_pattern, query)
        if funding_match:
            years = int(funding_match.group(1))
            from datetime import datetime, timedelta
            cutoff_date = (datetime.now() - timedelta(days=365*years)).isoformat()
            parsed['filters']['funding_after'] = cutoff_date
        
        if 'AI' in query or 'artificial intelligence' in query.lower():
            parsed['sub_queries'].append("artificial intelligence machine learning deep learning")
        
        if 'startup' in query.lower():
            parsed['sub_queries'].append("startup founder seed funding venture capital")
        
        return parsed
    
    @staticmethod
    def generate_sub_queries(main_query: str, max_queries: int = 3) -> List[str]:
        sub_queries = [main_query]
        
        keywords = main_query.lower().split()
        
        synonyms = {
            'ai': ['artificial intelligence', 'machine learning', 'ML', 'deep learning'],
            'startup': ['new company', 'early stage', 'founder', 'entrepreneur'],
            'tech': ['technology', 'software', 'engineering', 'development'],
            'company': ['business', 'firm', 'organization', 'enterprise']
        }
        
        for keyword in keywords:
            if keyword in synonyms:
                for synonym in synonyms[keyword][:2]:
                    alt_query = main_query.replace(keyword, synonym)
                    if alt_query not in sub_queries:
                        sub_queries.append(alt_query)
                        if len(sub_queries) >= max_queries:
                            break
        
        return sub_queries[:max_queries]