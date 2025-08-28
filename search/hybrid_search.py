"""
Hybrid Search System combining vector, SQL, graph, and keyword search
Provides intelligent result fusion and ranking
"""

import logging
from typing import List, Dict, Any, Optional, Tuple, Set
from dataclasses import dataclass, field
from datetime import datetime
import numpy as np
from collections import defaultdict

from txtai import Embeddings
from search.txtai_embeddings import TxtaiEmbeddingsDatabase
from app.models import SearchResult
from app.config import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class SearchStrategy:
    """Configuration for a search strategy"""
    name: str
    weight: float = 1.0
    min_score: float = 0.0
    max_results: int = 20
    enabled: bool = True
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FusionResult:
    """Result from search fusion"""
    url: str
    title: str
    content_snippet: str
    combined_score: float
    individual_scores: Dict[str, float]
    metadata: Dict[str, Any]
    sources: List[str]
    timestamp: str


class AdvancedHybridSearch:
    """
    Advanced hybrid search system with multiple strategies and intelligent fusion
    """
    
    def __init__(self, embeddings_db: TxtaiEmbeddingsDatabase):
        """
        Initialize hybrid search system
        
        Args:
            embeddings_db: txtai embeddings database
        """
        self.embeddings_db = embeddings_db
        
        # Configure search strategies
        self.strategies = self._configure_strategies()
        
        # Result fusion weights (can be learned)
        self.fusion_weights = {
            'vector': 0.4,
            'keyword': 0.2,
            'sql': 0.15,
            'graph': 0.15,
            'semantic': 0.1
        }
        
        # Cache for performance
        self.query_cache = {}
        self.result_cache = {}
        
    def _configure_strategies(self) -> Dict[str, SearchStrategy]:
        """Configure available search strategies"""
        
        return {
            'vector': SearchStrategy(
                name='vector',
                weight=1.0,
                min_score=0.3,
                max_results=30,
                params={'normalize': True}
            ),
            'keyword': SearchStrategy(
                name='keyword',
                weight=0.8,
                min_score=0.2,
                max_results=25,
                params={'boost_title': 2.0}
            ),
            'sql': SearchStrategy(
                name='sql',
                weight=0.7,
                min_score=0.0,
                max_results=20,
                params={'fuzzy': True}
            ),
            'graph': SearchStrategy(
                name='graph',
                weight=0.6,
                min_score=0.2,
                max_results=15,
                params={'max_depth': 2}
            ),
            'semantic': SearchStrategy(
                name='semantic',
                weight=0.9,
                min_score=0.4,
                max_results=20,
                params={'expand_query': True}
            )
        }
    
    def search(self, 
              query: str,
              limit: int = 10,
              strategies: Optional[List[str]] = None,
              filters: Optional[Dict[str, Any]] = None,
              boost_recent: bool = True,
              diversity_factor: float = 0.3) -> List[FusionResult]:
        """
        Perform hybrid search with multiple strategies
        
        Args:
            query: Search query
            limit: Number of results to return
            strategies: List of strategies to use (None = all)
            filters: Additional filters to apply
            boost_recent: Boost recent documents
            diversity_factor: Factor for result diversification (0-1)
            
        Returns:
            List of fusion results
        """
        
        # Check cache
        cache_key = f"{query}:{limit}:{strategies}:{filters}"
        if cache_key in self.result_cache:
            return self.result_cache[cache_key]
            
        # Select strategies
        active_strategies = strategies or list(self.strategies.keys())
        active_strategies = [s for s in active_strategies if s in self.strategies and self.strategies[s].enabled]
        
        # Execute searches in parallel
        all_results = self._execute_strategies(query, active_strategies, filters)
        
        # Fuse results
        fused_results = self._fuse_results(all_results, query)
        
        # Apply boosting
        if boost_recent:
            fused_results = self._boost_recent_results(fused_results)
            
        # Apply diversification
        if diversity_factor > 0:
            fused_results = self._diversify_results(fused_results, diversity_factor)
            
        # Sort by combined score
        fused_results.sort(key=lambda x: x.combined_score, reverse=True)
        
        # Limit results
        final_results = fused_results[:limit]
        
        # Cache results
        self.result_cache[cache_key] = final_results
        
        return final_results
    
    def _execute_strategies(self, query: str, strategies: List[str], 
                          filters: Optional[Dict]) -> Dict[str, List[SearchResult]]:
        """Execute multiple search strategies"""
        
        results = {}
        
        for strategy_name in strategies:
            strategy = self.strategies[strategy_name]
            
            try:
                if strategy_name == 'vector':
                    results[strategy_name] = self._vector_search(query, strategy, filters)
                elif strategy_name == 'keyword':
                    results[strategy_name] = self._keyword_search(query, strategy, filters)
                elif strategy_name == 'sql':
                    results[strategy_name] = self._sql_search(query, strategy, filters)
                elif strategy_name == 'graph':
                    results[strategy_name] = self._graph_search(query, strategy, filters)
                elif strategy_name == 'semantic':
                    results[strategy_name] = self._semantic_search(query, strategy, filters)
                    
            except Exception as e:
                logger.error(f"Error in {strategy_name} search: {e}")
                results[strategy_name] = []
                
        return results
    
    def _vector_search(self, query: str, strategy: SearchStrategy, 
                      filters: Optional[Dict]) -> List[SearchResult]:
        """Perform vector similarity search"""
        
        results = self.embeddings_db.search(
            query,
            limit=strategy.max_results,
            filters=filters,
            rerank=strategy.params.get('normalize', True)
        )
        
        # Filter by minimum score
        results = [r for r in results if r.score >= strategy.min_score]
        
        return results
    
    def _keyword_search(self, query: str, strategy: SearchStrategy,
                       filters: Optional[Dict]) -> List[SearchResult]:
        """Perform keyword-based search"""
        
        # Build keyword query
        keywords = self._extract_keywords(query)
        
        # Use SQL for keyword search
        conditions = []
        for keyword in keywords:
            if strategy.params.get('boost_title'):
                conditions.append(f"(title LIKE '%{keyword}%' OR content LIKE '%{keyword}%')")
            else:
                conditions.append(f"content LIKE '%{keyword}%'")
                
        sql_query = f"SELECT * FROM sections WHERE {' AND '.join(conditions)} LIMIT {strategy.max_results}"
        
        results = self.embeddings_db.sql_search(sql_query)
        
        # Convert to SearchResult
        search_results = []
        for item in results:
            score = self._calculate_keyword_score(query, item)
            if score >= strategy.min_score:
                search_results.append(SearchResult(
                    url=item.get('url', ''),
                    title=item.get('title', ''),
                    content_snippet=item.get('content', '')[:200],
                    score=score,
                    metadata=item.get('metadata', {}),
                    source='keyword'
                ))
                
        return search_results
    
    def _sql_search(self, query: str, strategy: SearchStrategy,
                   filters: Optional[Dict]) -> List[SearchResult]:
        """Perform SQL-based search"""
        
        # Parse query intent
        query_intent = self._parse_query_intent(query)
        
        # Build SQL query based on intent
        if query_intent['type'] == 'company_size':
            sql_query = f"""
            SELECT * FROM sections 
            WHERE metadata LIKE '%employee%' 
            AND metadata LIKE '%{query_intent['value']}%'
            LIMIT {strategy.max_results}
            """
        elif query_intent['type'] == 'funding':
            sql_query = f"""
            SELECT * FROM sections 
            WHERE (metadata LIKE '%funding%' OR metadata LIKE '%series%')
            AND metadata LIKE '%{query_intent['value']}%'
            LIMIT {strategy.max_results}
            """
        elif query_intent['type'] == 'location':
            sql_query = f"""
            SELECT * FROM sections 
            WHERE metadata LIKE '%location%'
            AND metadata LIKE '%{query_intent['value']}%'
            LIMIT {strategy.max_results}
            """
        else:
            # Default fuzzy search
            sql_query = f"""
            SELECT * FROM sections 
            WHERE text LIKE '%{query}%'
            LIMIT {strategy.max_results}
            """
            
        results = self.embeddings_db.sql_search(sql_query)
        
        # Convert to SearchResult
        search_results = []
        for item in results:
            search_results.append(SearchResult(
                url=item.get('url', ''),
                title=item.get('title', ''),
                content_snippet=item.get('content', '')[:200],
                score=0.5,  # Default score for SQL results
                metadata=item.get('metadata', {}),
                source='sql'
            ))
            
        return search_results
    
    def _graph_search(self, query: str, strategy: SearchStrategy,
                     filters: Optional[Dict]) -> List[SearchResult]:
        """Perform graph-based search"""
        
        # Extract entities from query
        entities = self.embeddings_db.extract_entities(query)
        
        all_results = []
        max_depth = strategy.params.get('max_depth', 2)
        
        # Search for each entity type
        for entity_type, entity_list in entities.items():
            for entity in entity_list[:3]:  # Limit entities per type
                graph_results = self.embeddings_db.graph_search(
                    entity,
                    relationship=None,
                    max_depth=max_depth
                )
                
                # Convert to SearchResult
                for item in graph_results[:5]:  # Limit per entity
                    score = self._calculate_graph_relevance(query, item, entity)
                    
                    if score >= strategy.min_score:
                        all_results.append(SearchResult(
                            url=item.get('url', ''),
                            title=item.get('title', ''),
                            content_snippet=item.get('content', '')[:200],
                            score=score,
                            metadata=item.get('metadata', {}),
                            source='graph'
                        ))
                        
        # Deduplicate and limit
        seen_urls = set()
        unique_results = []
        for result in all_results:
            if result.url not in seen_urls:
                seen_urls.add(result.url)
                unique_results.append(result)
                
        return unique_results[:strategy.max_results]
    
    def _semantic_search(self, query: str, strategy: SearchStrategy,
                        filters: Optional[Dict]) -> List[SearchResult]:
        """Perform semantic search with query expansion"""
        
        results = []
        
        # Expand query if enabled
        if strategy.params.get('expand_query'):
            expanded_queries = self._expand_query(query)
        else:
            expanded_queries = [query]
            
        # Search for each expanded query
        for expanded_query in expanded_queries:
            query_results = self.embeddings_db.search(
                expanded_query,
                limit=strategy.max_results // len(expanded_queries),
                filters=filters
            )
            results.extend(query_results)
            
        # Deduplicate
        seen_urls = set()
        unique_results = []
        for result in results:
            if result.url not in seen_urls and result.score >= strategy.min_score:
                seen_urls.add(result.url)
                unique_results.append(result)
                
        return unique_results[:strategy.max_results]
    
    def _fuse_results(self, all_results: Dict[str, List[SearchResult]], 
                     query: str) -> List[FusionResult]:
        """Fuse results from multiple strategies"""
        
        # Aggregate results by URL
        url_results = defaultdict(lambda: {
            'scores': {},
            'sources': [],
            'title': '',
            'content': '',
            'metadata': {}
        })
        
        for strategy_name, results in all_results.items():
            strategy_weight = self.fusion_weights.get(strategy_name, 0.5)
            
            for result in results:
                url_data = url_results[result.url]
                
                # Store weighted score
                url_data['scores'][strategy_name] = result.score * strategy_weight
                url_data['sources'].append(strategy_name)
                
                # Update metadata (prefer non-empty values)
                if result.title and not url_data['title']:
                    url_data['title'] = result.title
                if result.content_snippet and not url_data['content']:
                    url_data['content'] = result.content_snippet
                if result.metadata:
                    url_data['metadata'].update(result.metadata)
                    
        # Calculate combined scores and create fusion results
        fusion_results = []
        
        for url, data in url_results.items():
            # Calculate combined score using different fusion methods
            combined_score = self._calculate_fusion_score(data['scores'])
            
            fusion_result = FusionResult(
                url=url,
                title=data['title'],
                content_snippet=data['content'],
                combined_score=combined_score,
                individual_scores=data['scores'],
                metadata=data['metadata'],
                sources=list(set(data['sources'])),
                timestamp=datetime.utcnow().isoformat()
            )
            
            fusion_results.append(fusion_result)
            
        return fusion_results
    
    def _calculate_fusion_score(self, scores: Dict[str, float]) -> float:
        """Calculate fusion score from individual scores"""
        
        if not scores:
            return 0.0
            
        # CombSUM: Simple sum of scores
        comb_sum = sum(scores.values())
        
        # CombMNZ: Sum multiplied by number of non-zero scores
        non_zero_count = sum(1 for s in scores.values() if s > 0)
        comb_mnz = comb_sum * non_zero_count
        
        # Weighted average
        weighted_avg = comb_sum / len(scores) if scores else 0
        
        # Use CombMNZ as primary fusion method
        return comb_mnz / 10  # Normalize to reasonable range
    
    def _boost_recent_results(self, results: List[FusionResult]) -> List[FusionResult]:
        """Boost scores of recent results"""
        
        current_time = datetime.utcnow()
        
        for result in results:
            # Extract timestamp from metadata
            timestamp_str = result.metadata.get('timestamp', result.timestamp)
            
            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                days_old = (current_time - timestamp).days
                
                # Apply time decay boost
                if days_old < 7:
                    result.combined_score *= 1.2
                elif days_old < 30:
                    result.combined_score *= 1.1
                elif days_old < 90:
                    result.combined_score *= 1.05
                elif days_old > 365:
                    result.combined_score *= 0.9
                    
            except Exception:
                pass  # Skip if timestamp parsing fails
                
        return results
    
    def _diversify_results(self, results: List[FusionResult], 
                          diversity_factor: float) -> List[FusionResult]:
        """Diversify results to avoid redundancy"""
        
        if len(results) <= 1:
            return results
            
        diversified = [results[0]]  # Start with top result
        
        for candidate in results[1:]:
            # Calculate similarity to already selected results
            max_similarity = 0
            
            for selected in diversified:
                similarity = self._calculate_similarity(candidate, selected)
                max_similarity = max(max_similarity, similarity)
                
            # Adjust score based on similarity
            diversity_penalty = max_similarity * diversity_factor
            candidate.combined_score *= (1 - diversity_penalty)
            
            diversified.append(candidate)
            
        return diversified
    
    def _calculate_similarity(self, result1: FusionResult, 
                            result2: FusionResult) -> float:
        """Calculate similarity between two results"""
        
        # Simple similarity based on URL domain and title
        from urllib.parse import urlparse
        
        domain1 = urlparse(result1.url).netloc
        domain2 = urlparse(result2.url).netloc
        
        similarity = 0
        
        # Same domain
        if domain1 == domain2:
            similarity += 0.3
            
        # Similar titles
        if result1.title and result2.title:
            title_similarity = self._text_similarity(result1.title, result2.title)
            similarity += title_similarity * 0.4
            
        # Similar content
        if result1.content_snippet and result2.content_snippet:
            content_similarity = self._text_similarity(
                result1.content_snippet[:100], 
                result2.content_snippet[:100]
            )
            similarity += content_similarity * 0.3
            
        return min(similarity, 1.0)
    
    def _text_similarity(self, text1: str, text2: str) -> float:
        """Calculate text similarity using Jaccard coefficient"""
        
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0
            
        intersection = words1 & words2
        union = words1 | words2
        
        return len(intersection) / len(union)
    
    def _extract_keywords(self, query: str) -> List[str]:
        """Extract keywords from query"""
        
        # Simple keyword extraction
        stopwords = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for'}
        words = query.lower().split()
        keywords = [w for w in words if w not in stopwords and len(w) > 2]
        
        return keywords
    
    def _calculate_keyword_score(self, query: str, document: Dict) -> float:
        """Calculate keyword relevance score"""
        
        keywords = self._extract_keywords(query)
        content = (document.get('title', '') + ' ' + document.get('content', '')).lower()
        
        if not keywords:
            return 0
            
        matches = sum(1 for k in keywords if k in content)
        return matches / len(keywords)
    
    def _parse_query_intent(self, query: str) -> Dict[str, Any]:
        """Parse query to understand search intent"""
        
        query_lower = query.lower()
        
        # Detect company size queries
        if any(term in query_lower for term in ['employees', 'team size', 'headcount']):
            # Extract number
            import re
            numbers = re.findall(r'\d+', query)
            return {'type': 'company_size', 'value': numbers[0] if numbers else ''}
            
        # Detect funding queries
        if any(term in query_lower for term in ['funding', 'raised', 'series', 'investment']):
            return {'type': 'funding', 'value': query}
            
        # Detect location queries
        if any(term in query_lower for term in ['located', 'based in', 'headquarters']):
            return {'type': 'location', 'value': query}
            
        return {'type': 'general', 'value': query}
    
    def _calculate_graph_relevance(self, query: str, document: Dict, 
                                  entity: str) -> float:
        """Calculate relevance score for graph search results"""
        
        # Base score on entity match
        score = 0.5
        
        # Boost if entity appears in query
        if entity.lower() in query.lower():
            score += 0.3
            
        # Boost based on entity type relevance
        entities = document.get('entities', {})
        if entities:
            relevant_entities = sum(1 for e in entities.get('organizations', []) 
                                  if e.lower() in query.lower())
            score += relevant_entities * 0.1
            
        return min(score, 1.0)
    
    def _expand_query(self, query: str) -> List[str]:
        """Expand query with synonyms and related terms"""
        
        expanded = [query]
        
        # Simple expansion rules
        expansions = {
            'ai': ['artificial intelligence', 'machine learning', 'ML', 'deep learning'],
            'startup': ['new company', 'emerging company', 'young company'],
            'funding': ['investment', 'capital', 'financing', 'raised'],
            'tech': ['technology', 'software', 'hardware', 'IT'],
            'saas': ['software as a service', 'cloud software', 'subscription software']
        }
        
        query_lower = query.lower()
        for term, synonyms in expansions.items():
            if term in query_lower:
                for synonym in synonyms[:2]:  # Limit expansions
                    expanded.append(query.replace(term, synonym))
                    
        return expanded[:3]  # Limit total expansions