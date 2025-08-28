import json
import pickle
from pathlib import Path
from datetime import datetime
from bs4 import BeautifulSoup
from readability import Readability
import numpy as np
from app.config import config

class CleaningPipeline:
    def process_item(self, item, spider):
        if item.get('content'):
            content = item['content']
            
            content = ' '.join(content.split())
            
            if len(content) < 100:
                spider.logger.info(f"Dropping item with short content: {item['url']}")
                return None
            
            item['content'] = content[:5000]
        
        if item.get('title'):
            item['title'] = item['title'].strip()[:200]
        
        return item

class StoragePipeline:
    def __init__(self):
        self.data_dir = config.DATA_DIR
        self.data_dir.mkdir(exist_ok=True)
        self.raw_data_file = self.data_dir / "raw_data.jsonl"
        self.items_buffer = []
        self.buffer_size = 100
    
    def open_spider(self, spider):
        self.file = open(self.raw_data_file, 'a', encoding='utf-8')
    
    def close_spider(self, spider):
        if self.items_buffer:
            self._flush_buffer()
        self.file.close()
    
    def process_item(self, item, spider):
        self.items_buffer.append(dict(item))
        
        if len(self.items_buffer) >= self.buffer_size:
            self._flush_buffer()
        
        return item
    
    def _flush_buffer(self):
        for item in self.items_buffer:
            line = json.dumps(item, ensure_ascii=False) + '\n'
            self.file.write(line)
        self.file.flush()
        self.items_buffer = []

class EmbeddingPipeline:
    def __init__(self):
        self.embeddings_cache = []
        self.cache_size = 50
        
    def process_item(self, item, spider):
        embedding_data = {
            'url': item['url'],
            'title': item.get('title', ''),
            'content': item.get('content', ''),
            'metadata': item.get('metadata', {}),
            'crawled_at': item.get('crawled_at')
        }
        
        self.embeddings_cache.append(embedding_data)
        
        if len(self.embeddings_cache) >= self.cache_size:
            self._save_for_embedding()
        
        return item
    
    def close_spider(self, spider):
        if self.embeddings_cache:
            self._save_for_embedding()
    
    def _save_for_embedding(self):
        embedding_file = config.DATA_DIR / "pending_embeddings.jsonl"
        
        with open(embedding_file, 'a', encoding='utf-8') as f:
            for data in self.embeddings_cache:
                f.write(json.dumps(data, ensure_ascii=False) + '\n')
        
        self.embeddings_cache = []

class MinIOPipeline:
    def __init__(self, minio_host=None, access_key=None, secret_key=None):
        self.enabled = False
        if minio_host and access_key and secret_key:
            try:
                from minio import Minio
                self.client = Minio(
                    minio_host,
                    access_key=access_key,
                    secret_key=secret_key,
                    secure=False
                )
                self.bucket_name = "websets-data"
                self.enabled = True
                
                if not self.client.bucket_exists(self.bucket_name):
                    self.client.make_bucket(self.bucket_name)
            except Exception as e:
                print(f"MinIO initialization failed: {e}")
    
    @classmethod
    def from_crawler(cls, crawler):
        return cls(
            minio_host=crawler.settings.get('MINIO_HOST'),
            access_key=crawler.settings.get('MINIO_ACCESS_KEY'),
            secret_key=crawler.settings.get('MINIO_SECRET_KEY')
        )
    
    def process_item(self, item, spider):
        if self.enabled:
            try:
                from io import BytesIO
                
                object_name = f"crawled/{item['domain']}/{item['url'].replace('/', '_')}.json"
                data = json.dumps(dict(item), ensure_ascii=False)
                data_stream = BytesIO(data.encode('utf-8'))
                
                self.client.put_object(
                    self.bucket_name,
                    object_name,
                    data_stream,
                    length=len(data),
                    content_type='application/json'
                )
            except Exception as e:
                spider.logger.error(f"Failed to upload to MinIO: {e}")
        
        return item