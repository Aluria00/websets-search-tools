import faiss
import numpy as np
import pickle
from typing import List, Dict, Tuple, Optional, Any
from pathlib import Path
import logging
from app.config import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class VectorIndex:
    def __init__(self, dimension: int = None, index_type: str = "flat"):
        self.dimension = dimension or config.EMBEDDING_DIM
        self.index_type = index_type
        self.index = None
        self.metadata = {}
        self.id_to_index = {}
        self.index_to_id = {}
        self.current_id = 0
        
        self._initialize_index()
    
    def _initialize_index(self):
        if self.index_type == "flat":
            self.index = faiss.IndexFlatIP(self.dimension)
        elif self.index_type == "ivf":
            quantizer = faiss.IndexFlatIP(self.dimension)
            self.index = faiss.IndexIVFFlat(quantizer, self.dimension, 100, faiss.METRIC_INNER_PRODUCT)
        elif self.index_type == "hnsw":
            self.index = faiss.IndexHNSWFlat(self.dimension, 32, faiss.METRIC_INNER_PRODUCT)
        else:
            raise ValueError(f"Unknown index type: {self.index_type}")
        
        logger.info(f"Initialized {self.index_type} index with dimension {self.dimension}")
    
    def add_embeddings(self, embeddings: np.ndarray, metadata: List[Dict[str, Any]]):
        if embeddings.shape[1] != self.dimension:
            raise ValueError(f"Embedding dimension {embeddings.shape[1]} doesn't match index dimension {self.dimension}")
        
        if len(embeddings) != len(metadata):
            raise ValueError(f"Number of embeddings {len(embeddings)} doesn't match metadata {len(metadata)}")
        
        embeddings = embeddings.astype('float32')
        
        faiss.normalize_L2(embeddings)
        
        if self.index_type == "ivf" and not self.index.is_trained:
            logger.info("Training IVF index...")
            self.index.train(embeddings)
        
        start_id = self.current_id
        for i in range(len(embeddings)):
            self.id_to_index[self.current_id] = len(self.index_to_id)
            self.index_to_id[len(self.index_to_id)] = self.current_id
            self.metadata[self.current_id] = metadata[i]
            self.current_id += 1
        
        self.index.add(embeddings)
        
        logger.info(f"Added {len(embeddings)} embeddings to index (total: {self.index.ntotal})")
    
    def search(self, query_embedding: np.ndarray, k: int = 50, threshold: float = 0.0) -> List[Dict[str, Any]]:
        if query_embedding.shape[-1] != self.dimension:
            raise ValueError(f"Query dimension {query_embedding.shape[-1]} doesn't match index dimension {self.dimension}")
        
        if self.index.ntotal == 0:
            logger.warning("Index is empty")
            return []
        
        k = min(k, self.index.ntotal)
        
        if len(query_embedding.shape) == 1:
            query_embedding = query_embedding.reshape(1, -1)
        
        query_embedding = query_embedding.astype('float32')
        faiss.normalize_L2(query_embedding)
        
        distances, indices = self.index.search(query_embedding, k)
        
        results = []
        for i, (dist_row, idx_row) in enumerate(zip(distances[0], indices[0])):
            if idx_row == -1:
                continue
            
            if dist_row < threshold:
                continue
            
            doc_id = self.index_to_id.get(idx_row)
            if doc_id is not None and doc_id in self.metadata:
                result = {
                    'id': doc_id,
                    'score': float(dist_row),
                    'metadata': self.metadata[doc_id]
                }
                results.append(result)
        
        return results
    
    def save(self, index_path: Path = None, metadata_path: Path = None):
        if index_path is None:
            index_path = config.VECTOR_DB_PATH
        if metadata_path is None:
            metadata_path = config.METADATA_PATH
        
        index_path.parent.mkdir(parents=True, exist_ok=True)
        
        faiss.write_index(self.index, str(index_path))
        
        meta_data = {
            'metadata': self.metadata,
            'id_to_index': self.id_to_index,
            'index_to_id': self.index_to_id,
            'current_id': self.current_id,
            'dimension': self.dimension,
            'index_type': self.index_type
        }
        
        with open(metadata_path, 'wb') as f:
            pickle.dump(meta_data, f)
        
        logger.info(f"Saved index to {index_path} and metadata to {metadata_path}")
    
    def load(self, index_path: Path = None, metadata_path: Path = None):
        if index_path is None:
            index_path = config.VECTOR_DB_PATH
        if metadata_path is None:
            metadata_path = config.METADATA_PATH
        
        if not index_path.exists() or not metadata_path.exists():
            logger.warning(f"Index files not found at {index_path} or {metadata_path}")
            return False
        
        self.index = faiss.read_index(str(index_path))
        
        with open(metadata_path, 'rb') as f:
            meta_data = pickle.load(f)
        
        self.metadata = meta_data['metadata']
        self.id_to_index = meta_data['id_to_index']
        self.index_to_id = meta_data['index_to_id']
        self.current_id = meta_data['current_id']
        self.dimension = meta_data['dimension']
        self.index_type = meta_data['index_type']
        
        logger.info(f"Loaded index with {self.index.ntotal} vectors")
        return True
    
    def remove(self, ids: List[int]):
        pass
    
    def update_metadata(self, doc_id: int, new_metadata: Dict[str, Any]):
        if doc_id in self.metadata:
            self.metadata[doc_id].update(new_metadata)
            return True
        return False
    
    def get_stats(self) -> Dict[str, Any]:
        return {
            'total_vectors': self.index.ntotal if self.index else 0,
            'dimension': self.dimension,
            'index_type': self.index_type,
            'metadata_count': len(self.metadata)
        }

class HybridIndex(VectorIndex):
    def __init__(self, dimension: int = None):
        super().__init__(dimension)
        self.bm25_index = None
        
    def add_text_index(self, texts: List[str]):
        try:
            from rank_bm25 import BM25Okapi
            
            tokenized_texts = [text.lower().split() for text in texts]
            self.bm25_index = BM25Okapi(tokenized_texts)
            logger.info(f"Created BM25 index with {len(texts)} documents")
        except ImportError:
            logger.warning("rank_bm25 not installed, skipping text index")
    
    def hybrid_search(self, query_embedding: np.ndarray, query_text: str, 
                     k: int = 50, alpha: float = 0.7) -> List[Dict[str, Any]]:
        
        vector_results = self.search(query_embedding, k=k*2)
        
        if self.bm25_index and query_text:
            tokenized_query = query_text.lower().split()
            bm25_scores = self.bm25_index.get_scores(tokenized_query)
            
            top_bm25_indices = np.argsort(bm25_scores)[-k*2:][::-1]
            
            combined_scores = {}
            
            for result in vector_results:
                doc_id = result['id']
                combined_scores[doc_id] = alpha * result['score']
            
            for idx in top_bm25_indices:
                if idx in self.index_to_id:
                    doc_id = self.index_to_id[idx]
                    if doc_id in combined_scores:
                        combined_scores[doc_id] += (1 - alpha) * bm25_scores[idx]
                    else:
                        combined_scores[doc_id] = (1 - alpha) * bm25_scores[idx]
            
            sorted_ids = sorted(combined_scores.keys(), 
                              key=lambda x: combined_scores[x], 
                              reverse=True)[:k]
            
            results = []
            for doc_id in sorted_ids:
                if doc_id in self.metadata:
                    results.append({
                        'id': doc_id,
                        'score': combined_scores[doc_id],
                        'metadata': self.metadata[doc_id]
                    })
            
            return results
        
        return vector_results[:k]