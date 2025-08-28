import json
import numpy as np
from typing import List, Dict, Any, Optional
from sentence_transformers import SentenceTransformer
from pathlib import Path
import pickle
import torch
from tqdm import tqdm
from app.config import config
import hashlib
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EmbeddingGenerator:
    def __init__(self, model_name: str = None):
        self.model_name = model_name or config.EMBEDDING_MODEL
        self.model = SentenceTransformer(self.model_name)
        self.dimension = config.EMBEDDING_DIM
        
        if torch.cuda.is_available():
            self.device = 'cuda'
            self.model = self.model.to('cuda')
            logger.info("Using GPU for embeddings")
        else:
            self.device = 'cpu'
            logger.info("Using CPU for embeddings")
        
        self.embeddings_cache = {}
        self.processed_urls = set()
    
    def generate_embedding(self, text: str) -> np.ndarray:
        if not text or len(text.strip()) < 10:
            return np.zeros(self.dimension)
        
        text_hash = hashlib.md5(text.encode()).hexdigest()
        if text_hash in self.embeddings_cache:
            return self.embeddings_cache[text_hash]
        
        embedding = self.model.encode(
            text,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False
        )
        
        self.embeddings_cache[text_hash] = embedding
        return embedding
    
    def batch_generate_embeddings(self, texts: List[str], batch_size: int = 32) -> np.ndarray:
        valid_texts = []
        valid_indices = []
        
        for i, text in enumerate(texts):
            if text and len(text.strip()) > 10:
                valid_texts.append(text)
                valid_indices.append(i)
        
        if not valid_texts:
            return np.zeros((len(texts), self.dimension))
        
        embeddings = self.model.encode(
            valid_texts,
            batch_size=batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=True,
            device=self.device
        )
        
        result = np.zeros((len(texts), self.dimension))
        for i, idx in enumerate(valid_indices):
            result[idx] = embeddings[i]
        
        return result
    
    def process_crawled_data(self, input_file: Path = None, output_file: Path = None):
        if input_file is None:
            input_file = config.DATA_DIR / "pending_embeddings.jsonl"
        if output_file is None:
            output_file = config.DATA_DIR / "embeddings.pkl"
        
        if not input_file.exists():
            logger.warning(f"Input file {input_file} does not exist")
            return []
        
        data_items = []
        with open(input_file, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    item = json.loads(line.strip())
                    if item['url'] not in self.processed_urls:
                        data_items.append(item)
                        self.processed_urls.add(item['url'])
                except json.JSONDecodeError:
                    continue
        
        if not data_items:
            logger.info("No new items to process")
            return []
        
        logger.info(f"Processing {len(data_items)} items for embeddings")
        
        texts = []
        for item in data_items:
            combined_text = f"{item.get('title', '')} {item.get('content', '')}"
            texts.append(combined_text)
        
        embeddings = self.batch_generate_embeddings(texts)
        
        processed_items = []
        for i, item in enumerate(data_items):
            processed_item = {
                'url': item['url'],
                'title': item.get('title', ''),
                'content': item.get('content', '')[:1000],
                'embedding': embeddings[i].tolist(),
                'metadata': item.get('metadata', {}),
                'crawled_at': item.get('crawled_at')
            }
            processed_items.append(processed_item)
        
        existing_items = []
        if output_file.exists():
            with open(output_file, 'rb') as f:
                existing_items = pickle.load(f)
        
        all_items = existing_items + processed_items
        
        with open(output_file, 'wb') as f:
            pickle.dump(all_items, f)
        
        logger.info(f"Saved {len(processed_items)} new embeddings to {output_file}")
        
        return processed_items
    
    def query_embedding(self, query: str) -> np.ndarray:
        return self.generate_embedding(query)
    
    def save_embeddings_numpy(self, embeddings: List[Dict], output_file: Path = None):
        if output_file is None:
            output_file = config.EMBEDDINGS_PATH
        
        if not embeddings:
            logger.warning("No embeddings to save")
            return
        
        embeddings_array = np.array([item['embedding'] for item in embeddings])
        np.save(output_file, embeddings_array)
        
        metadata_file = output_file.with_suffix('.meta.pkl')
        metadata = [{k: v for k, v in item.items() if k != 'embedding'} 
                   for item in embeddings]
        
        with open(metadata_file, 'wb') as f:
            pickle.dump(metadata, f)
        
        logger.info(f"Saved {len(embeddings)} embeddings to {output_file}")

class TextPreprocessor:
    @staticmethod
    def clean_text(text: str) -> str:
        if not text:
            return ""
        
        text = ' '.join(text.split())
        
        text = text.strip()
        
        if len(text) > 10000:
            text = text[:10000]
        
        return text
    
    @staticmethod
    def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        if not text or len(text) <= chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = min(start + chunk_size, len(text))
            
            if end < len(text):
                last_period = text.rfind('.', start, end)
                if last_period > start:
                    end = last_period + 1
            
            chunks.append(text[start:end])
            start = end - overlap if end < len(text) else end
        
        return chunks
    
    @staticmethod
    def extract_key_sentences(text: str, num_sentences: int = 5) -> str:
        sentences = text.split('.')
        sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
        
        if len(sentences) <= num_sentences:
            return '. '.join(sentences)
        
        scores = []
        for sentence in sentences:
            word_count = len(sentence.split())
            has_numbers = any(char.isdigit() for char in sentence)
            score = word_count + (10 if has_numbers else 0)
            scores.append(score)
        
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:num_sentences]
        top_indices.sort()
        
        selected = [sentences[i] for i in top_indices]
        return '. '.join(selected)