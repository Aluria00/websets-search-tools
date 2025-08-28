"""
Advanced Embeddings Database using txtai
Replaces FAISS with a more powerful multimodal embeddings system
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Union, Tuple
import numpy as np
from datetime import datetime
import hashlib

from txtai import Embeddings
from txtai.graph import Graph
try:
    from txtai.pipeline import Textractor, Summary, Labels, Entity
except ImportError:
    # Handle different txtai versions
    Textractor = Summary = Labels = Entity = None
try:
    from txtai.scoring import ScoringFactory
except ImportError:
    ScoringFactory = None

from app.config import config
from app.models import SearchResult

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TxtaiEmbeddingsDatabase:
    """
    Advanced embeddings database with vector search, SQL queries, and graph relationships
    """
    
    def __init__(self, 
                 embedding_model: str = None,
                 content_path: Optional[Path] = None,
                 hybrid_search: bool = True):
        """
        Initialize txtai embeddings database
        
        Args:
            embedding_model: Model for embeddings (default: sentence-transformers/all-MiniLM-L6-v2)
            content_path: Path to store content/indexes
            hybrid_search: Enable hybrid search (vector + BM25)
        """
        self.embedding_model = embedding_model or "sentence-transformers/all-MiniLM-L6-v2"
        self.content_path = content_path or config.DATA_DIR / "txtai_index"
        self.hybrid_search = hybrid_search
        
        # Ensure content directory exists
        self.content_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize embeddings database
        self._init_embeddings()
        
        # Initialize pipelines
        self._init_pipelines()
        
        # Initialize graph for entity relationships
        self.graph = Graph()
        
        # Track processed documents
        self.processed_ids = set()
        self.document_metadata = {}
        
    def _init_embeddings(self):
        """Initialize the embeddings database with configuration"""
        
        config_dict = {
            "path": self.embedding_model,
            "content": True,  # Store content with embeddings
            "scoring": {
                "method": "bm25" if self.hybrid_search else None,
                "terms": True  # Enable term indexing for keyword search
            },
            "graph": {
                "backend": "networkx",  # Use NetworkX for graph operations
                "approximate": False,
                "minscore": 0.5
            }
        }
        
        self.embeddings = Embeddings(config_dict)
        
        # Load existing index if available
        index_path = self.content_path / "embeddings"
        if index_path.exists():
            try:
                self.embeddings.load(str(index_path))
                logger.info(f"Loaded existing embeddings from {index_path}")
            except Exception as e:
                logger.warning(f"Could not load existing index: {e}")
                
    def _init_pipelines(self):
        """Initialize text processing pipelines"""
        
        # Initialize pipelines if available
        if Textractor:
            self.textractor = Textractor()
        else:
            self.textractor = None
            
        if Summary:
            try:
                self.summarizer = Summary("sshleifer/distilbart-cnn-12-6")
            except:
                self.summarizer = None
        else:
            self.summarizer = None
            
        if Entity:
            try:
                self.entity_extractor = Entity("dslim/bert-base-NER")
            except:
                self.entity_extractor = None
        else:
            self.entity_extractor = None
            
        if Labels:
            self.labeler = Labels()
        else:
            self.labeler = None
        
    def index_document(self, document: Dict[str, Any]) -> str:
        """
        Index a single document with metadata
        
        Args:
            document: Dictionary with url, title, content, metadata
            
        Returns:
            Document ID
        """
        # Generate unique ID
        doc_id = self._generate_id(document['url'])
        
        if doc_id in self.processed_ids:
            logger.info(f"Document already indexed: {doc_id}")
            return doc_id
            
        # Prepare text for indexing
        text = self._prepare_text(document)
        
        # Extract entities
        entities = self.extract_entities(text)
        
        # Prepare document for indexing
        indexed_doc = {
            "id": doc_id,
            "text": text,
            "url": document['url'],
            "title": document.get('title', ''),
            "metadata": json.dumps(document.get('metadata', {})),
            "entities": json.dumps(entities),
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Store metadata separately
        self.document_metadata[doc_id] = {
            "url": document['url'],
            "title": document.get('title', ''),
            "metadata": document.get('metadata', {}),
            "entities": entities,
            "timestamp": indexed_doc['timestamp']
        }
        
        # Index the document
        self.embeddings.index([(doc_id, text, None)])
        
        # Add to graph if entities exist
        if entities:
            self._add_to_graph(doc_id, entities)
            
        self.processed_ids.add(doc_id)
        logger.info(f"Indexed document: {doc_id}")
        
        return doc_id
    
    def batch_index(self, documents: List[Dict[str, Any]], batch_size: int = 100) -> List[str]:
        """
        Index multiple documents in batch
        
        Args:
            documents: List of documents to index
            batch_size: Batch size for indexing
            
        Returns:
            List of document IDs
        """
        doc_ids = []
        batch_data = []
        
        for doc in documents:
            doc_id = self._generate_id(doc['url'])
            
            if doc_id in self.processed_ids:
                continue
                
            text = self._prepare_text(doc)
            entities = self.extract_entities(text)
            
            # Prepare for batch indexing
            batch_data.append((doc_id, text, None))
            
            # Store metadata
            self.document_metadata[doc_id] = {
                "url": doc['url'],
                "title": doc.get('title', ''),
                "metadata": doc.get('metadata', {}),
                "entities": entities,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Add to graph
            if entities:
                self._add_to_graph(doc_id, entities)
                
            doc_ids.append(doc_id)
            self.processed_ids.add(doc_id)
            
            # Process batch when full
            if len(batch_data) >= batch_size:
                self.embeddings.index(batch_data)
                batch_data = []
                
        # Index remaining documents
        if batch_data:
            self.embeddings.index(batch_data)
            
        logger.info(f"Indexed {len(doc_ids)} documents")
        return doc_ids
    
    def search(self, query: str, limit: int = 10, 
              filters: Optional[Dict] = None,
              rerank: bool = True) -> List[SearchResult]:
        """
        Perform semantic search with optional filters and reranking
        
        Args:
            query: Search query
            limit: Number of results
            filters: SQL-like filters
            rerank: Whether to rerank results
            
        Returns:
            List of search results
        """
        # Build SQL WHERE clause if filters provided
        where_clause = self._build_where_clause(filters) if filters else None
        
        # Perform search
        results = self.embeddings.search(
            query,
            limit=limit * 2 if rerank else limit,  # Get more for reranking
            where=where_clause
        )
        
        # Rerank if requested
        if rerank and len(results) > limit:
            results = self._rerank_results(query, results)[:limit]
            
        # Convert to SearchResult objects
        search_results = []
        for score, doc_id in results:
            metadata = self.document_metadata.get(doc_id, {})
            
            search_result = SearchResult(
                url=metadata.get('url', ''),
                title=metadata.get('title', ''),
                content_snippet=self._get_snippet(doc_id, query),
                score=float(score),
                metadata=metadata.get('metadata', {}),
                source='txtai',
                timestamp=metadata.get('timestamp')
            )
            search_results.append(search_result)
            
        return search_results
    
    def sql_search(self, sql_query: str) -> List[Dict[str, Any]]:
        """
        Execute SQL query on the embeddings database
        
        Args:
            sql_query: SQL query string
            
        Returns:
            Query results
        """
        try:
            results = self.embeddings.search(sql_query)
            
            formatted_results = []
            for row in results:
                if isinstance(row, tuple) and len(row) >= 2:
                    doc_id = row[1] if len(row) > 1 else row[0]
                    metadata = self.document_metadata.get(doc_id, {})
                    formatted_results.append(metadata)
                    
            return formatted_results
            
        except Exception as e:
            logger.error(f"SQL search error: {e}")
            return []
    
    def graph_search(self, start_entity: str, relationship: str = None, 
                    max_depth: int = 2) -> List[Dict[str, Any]]:
        """
        Search using graph relationships
        
        Args:
            start_entity: Starting entity (company, person, technology)
            relationship: Type of relationship to follow
            max_depth: Maximum traversal depth
            
        Returns:
            Related documents and entities
        """
        if not self.graph:
            return []
            
        try:
            # Find nodes containing the entity
            related_nodes = []
            
            for node in self.graph.nodes():
                node_data = self.graph.nodes[node]
                if start_entity.lower() in str(node_data).lower():
                    # Traverse from this node
                    neighbors = self._traverse_graph(node, max_depth, relationship)
                    related_nodes.extend(neighbors)
                    
            # Get documents for related nodes
            results = []
            for node in set(related_nodes):
                if node in self.document_metadata:
                    results.append(self.document_metadata[node])
                    
            return results
            
        except Exception as e:
            logger.error(f"Graph search error: {e}")
            return []
    
    def similar_documents(self, doc_id: str, limit: int = 10) -> List[SearchResult]:
        """
        Find similar documents to a given document
        
        Args:
            doc_id: Document ID
            limit: Number of similar documents
            
        Returns:
            List of similar documents
        """
        if doc_id not in self.document_metadata:
            return []
            
        # Get document text
        doc_text = self._get_document_text(doc_id)
        if not doc_text:
            return []
            
        # Search for similar
        return self.search(doc_text[:500], limit=limit)
    
    def extract_entities(self, text: str) -> Dict[str, List[str]]:
        """
        Extract named entities from text
        
        Args:
            text: Input text
            
        Returns:
            Dictionary of entity types and values
        """
        if not self.entity_extractor:
            return {
                'people': [],
                'organizations': [],
                'locations': [],
                'technologies': [],
                'dates': [],
                'money': [],
                'misc': []
            }
            
        try:
            entities = self.entity_extractor(text)
            
            # Organize by entity type
            organized = {
                'people': [],
                'organizations': [],
                'locations': [],
                'technologies': [],
                'dates': [],
                'money': [],
                'misc': []
            }
            
            for entity in entities:
                entity_text = entity.get('text', '')
                entity_type = entity.get('type', 'misc').lower()
                
                if 'per' in entity_type:
                    organized['people'].append(entity_text)
                elif 'org' in entity_type:
                    organized['organizations'].append(entity_text)
                elif 'loc' in entity_type or 'gpe' in entity_type:
                    organized['locations'].append(entity_text)
                elif 'date' in entity_type or 'time' in entity_type:
                    organized['dates'].append(entity_text)
                elif 'money' in entity_type:
                    organized['money'].append(entity_text)
                else:
                    organized['misc'].append(entity_text)
                    
            # Deduplicate
            for key in organized:
                organized[key] = list(set(organized[key]))
                
            return organized
            
        except Exception as e:
            logger.error(f"Entity extraction error: {e}")
            return {}
    
    def summarize(self, text: str, max_length: int = 150) -> str:
        """
        Generate summary of text
        
        Args:
            text: Input text
            max_length: Maximum summary length
            
        Returns:
            Summary text
        """
        if not self.summarizer:
            return text[:max_length]
            
        try:
            summary = self.summarizer(text, maxlength=max_length)
            return summary
        except Exception as e:
            logger.error(f"Summarization error: {e}")
            return text[:max_length]
    
    def classify(self, text: str, labels: List[str]) -> List[Tuple[str, float]]:
        """
        Classify text into provided labels
        
        Args:
            text: Input text
            labels: List of label options
            
        Returns:
            List of (label, confidence) tuples
        """
        if not self.labeler:
            return [(label, 0.5) for label in labels[:1]]  # Return first label with default confidence
            
        try:
            results = self.labeler(text, labels)
            return [(label, score) for label, score in results]
        except Exception as e:
            logger.error(f"Classification error: {e}")
            return []
    
    def save(self):
        """Save embeddings database to disk"""
        save_path = self.content_path / "embeddings"
        self.embeddings.save(str(save_path))
        
        # Save metadata
        metadata_path = self.content_path / "metadata.json"
        with open(metadata_path, 'w') as f:
            json.dump({
                'processed_ids': list(self.processed_ids),
                'document_metadata': self.document_metadata
            }, f, indent=2)
            
        # Save graph
        if self.graph:
            graph_path = self.content_path / "graph.json"
            # Convert graph to JSON-serializable format
            graph_data = {
                'nodes': list(self.graph.nodes()),
                'edges': list(self.graph.edges())
            }
            with open(graph_path, 'w') as f:
                json.dump(graph_data, f, indent=2)
                
        logger.info(f"Saved embeddings database to {self.content_path}")
    
    def load(self):
        """Load embeddings database from disk"""
        save_path = self.content_path / "embeddings"
        if save_path.exists():
            self.embeddings.load(str(save_path))
            
        # Load metadata
        metadata_path = self.content_path / "metadata.json"
        if metadata_path.exists():
            with open(metadata_path, 'r') as f:
                data = json.load(f)
                self.processed_ids = set(data.get('processed_ids', []))
                self.document_metadata = data.get('document_metadata', {})
                
        # Load graph
        graph_path = self.content_path / "graph.json"
        if graph_path.exists():
            with open(graph_path, 'r') as f:
                graph_data = json.load(f)
                self.graph.add_nodes_from(graph_data.get('nodes', []))
                self.graph.add_edges_from(graph_data.get('edges', []))
                
        logger.info(f"Loaded embeddings database from {self.content_path}")
    
    def _prepare_text(self, document: Dict[str, Any]) -> str:
        """Prepare document text for indexing"""
        parts = []
        
        # Add title with higher weight
        if document.get('title'):
            parts.append(document['title'] * 2)  # Double weight for title
            
        # Add main content
        if document.get('content'):
            parts.append(document['content'])
            
        # Add metadata as text
        if document.get('metadata'):
            metadata_text = ' '.join([f"{k}: {v}" for k, v in document['metadata'].items()])
            parts.append(metadata_text)
            
        return ' '.join(parts)
    
    def _generate_id(self, url: str) -> str:
        """Generate unique ID for document"""
        return hashlib.md5(url.encode()).hexdigest()
    
    def _build_where_clause(self, filters: Dict) -> str:
        """Build SQL WHERE clause from filters"""
        conditions = []
        
        for key, value in filters.items():
            if isinstance(value, str):
                conditions.append(f"{key} = '{value}'")
            elif isinstance(value, (int, float)):
                conditions.append(f"{key} = {value}")
            elif isinstance(value, list):
                values = ', '.join([f"'{v}'" if isinstance(v, str) else str(v) for v in value])
                conditions.append(f"{key} IN ({values})")
                
        return ' AND '.join(conditions) if conditions else None
    
    def _rerank_results(self, query: str, results: List[Tuple[float, str]]) -> List[Tuple[float, str]]:
        """Rerank search results using additional signals"""
        # Simple reranking based on metadata quality
        reranked = []
        
        for score, doc_id in results:
            metadata = self.document_metadata.get(doc_id, {})
            
            # Boost score based on metadata completeness
            boost = 1.0
            if metadata.get('title'):
                boost += 0.1
            if metadata.get('entities'):
                boost += 0.2
            if metadata.get('metadata'):
                boost += 0.1
                
            reranked.append((score * boost, doc_id))
            
        return sorted(reranked, key=lambda x: x[0], reverse=True)
    
    def _get_snippet(self, doc_id: str, query: str, max_length: int = 200) -> str:
        """Get relevant snippet from document"""
        text = self._get_document_text(doc_id)
        if not text:
            return ""
            
        # Simple snippet extraction - find query terms
        query_terms = query.lower().split()
        sentences = text.split('.')
        
        best_sentence = ""
        best_score = 0
        
        for sentence in sentences:
            sentence_lower = sentence.lower()
            score = sum(1 for term in query_terms if term in sentence_lower)
            
            if score > best_score:
                best_score = score
                best_sentence = sentence
                
        return best_sentence[:max_length].strip()
    
    def _get_document_text(self, doc_id: str) -> Optional[str]:
        """Get full text for a document"""
        # This would retrieve from storage
        metadata = self.document_metadata.get(doc_id, {})
        return metadata.get('text', '')
    
    def _add_to_graph(self, doc_id: str, entities: Dict[str, List[str]]):
        """Add document and its entities to graph"""
        # Add document node
        self.graph.add_node(doc_id, type='document')
        
        # Add entity nodes and edges
        for entity_type, entity_list in entities.items():
            for entity in entity_list:
                entity_id = f"{entity_type}:{entity}"
                
                # Add entity node if not exists
                if entity_id not in self.graph:
                    self.graph.add_node(entity_id, type=entity_type, name=entity)
                    
                # Add edge between document and entity
                self.graph.add_edge(doc_id, entity_id, relationship='contains')
    
    def _traverse_graph(self, start_node: str, max_depth: int, 
                       relationship: Optional[str] = None) -> List[str]:
        """Traverse graph from starting node"""
        visited = set()
        to_visit = [(start_node, 0)]
        related = []
        
        while to_visit:
            node, depth = to_visit.pop(0)
            
            if node in visited or depth > max_depth:
                continue
                
            visited.add(node)
            related.append(node)
            
            # Get neighbors
            for neighbor in self.graph.neighbors(node):
                if relationship:
                    edge_data = self.graph.edges[node, neighbor]
                    if edge_data.get('relationship') != relationship:
                        continue
                        
                to_visit.append((neighbor, depth + 1))
                
        return related


class HybridSearch:
    """
    Hybrid search combining multiple search strategies
    """
    
    def __init__(self, embeddings_db: TxtaiEmbeddingsDatabase):
        self.embeddings_db = embeddings_db
        
    def search(self, query: str, limit: int = 10, 
              search_types: List[str] = None) -> List[SearchResult]:
        """
        Perform hybrid search using multiple strategies
        
        Args:
            query: Search query
            limit: Number of results
            search_types: List of search types to use (vector, sql, graph, keyword)
            
        Returns:
            Combined and ranked search results
        """
        search_types = search_types or ['vector', 'keyword']
        all_results = {}
        
        # Vector search
        if 'vector' in search_types:
            vector_results = self.embeddings_db.search(query, limit=limit)
            for result in vector_results:
                all_results[result.url] = result
                
        # SQL search
        if 'sql' in search_types:
            sql_query = f"SELECT * FROM sections WHERE text LIKE '%{query}%' LIMIT {limit}"
            sql_results = self.embeddings_db.sql_search(sql_query)
            for result in sql_results:
                if result.get('url') not in all_results:
                    all_results[result['url']] = SearchResult(
                        url=result['url'],
                        title=result.get('title', ''),
                        content_snippet='',
                        score=0.5,
                        metadata=result.get('metadata', {}),
                        source='sql'
                    )
                    
        # Graph search for entities
        if 'graph' in search_types:
            # Extract entities from query
            entities = self.embeddings_db.extract_entities(query)
            for entity_type, entity_list in entities.items():
                for entity in entity_list[:2]:  # Limit entities
                    graph_results = self.embeddings_db.graph_search(entity)
                    for result in graph_results[:5]:  # Limit per entity
                        if result.get('url') not in all_results:
                            all_results[result['url']] = SearchResult(
                                url=result['url'],
                                title=result.get('title', ''),
                                content_snippet='',
                                score=0.3,
                                metadata=result.get('metadata', {}),
                                source='graph'
                            )
                            
        # Combine and rank results
        final_results = list(all_results.values())
        final_results.sort(key=lambda x: x.score, reverse=True)
        
        return final_results[:limit]