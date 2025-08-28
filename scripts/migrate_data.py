#!/usr/bin/env python3
"""
Migration script to convert existing FAISS index and data to txtai embeddings database
"""

import json
import pickle
import logging
from pathlib import Path
from typing import List, Dict, Any
import numpy as np
import sys

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from app.config import config
from search.txtai_embeddings import TxtaiEmbeddingsDatabase
from search.embeddings import EmbeddingGenerator

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DataMigration:
    """
    Migrate existing data to new txtai-based system
    """
    
    def __init__(self):
        self.old_embeddings_path = config.EMBEDDINGS_PATH
        self.old_metadata_path = config.METADATA_PATH
        self.old_vector_db_path = config.VECTOR_DB_PATH
        self.pending_embeddings_path = config.DATA_DIR / "pending_embeddings.jsonl"
        
        self.txtai_db = TxtaiEmbeddingsDatabase(
            embedding_model=config.TXTAI_EMBEDDING_MODEL,
            content_path=config.TXTAI_INDEX_PATH,
            hybrid_search=config.TXTAI_HYBRID_SEARCH
        )
        
    def migrate_embeddings(self):
        """
        Migrate existing embeddings to txtai database
        """
        logger.info("Starting embeddings migration...")
        
        # Check for existing embeddings file
        if self.old_embeddings_path.exists():
            logger.info(f"Found embeddings at {self.old_embeddings_path}")
            
            # Load numpy embeddings
            embeddings_array = np.load(self.old_embeddings_path)
            logger.info(f"Loaded {len(embeddings_array)} embeddings")
            
            # Load metadata
            metadata = []
            if self.old_metadata_path.exists():
                with open(self.old_metadata_path, 'rb') as f:
                    metadata = pickle.load(f)
                logger.info(f"Loaded metadata for {len(metadata)} documents")
            
            # Migrate to txtai
            documents = []
            for i, embedding in enumerate(embeddings_array):
                if i < len(metadata):
                    doc = {
                        'url': metadata[i].get('url', f'unknown_{i}'),
                        'title': metadata[i].get('title', ''),
                        'content': metadata[i].get('content', ''),
                        'metadata': metadata[i].get('metadata', {}),
                        'embedding': embedding.tolist()
                    }
                    documents.append(doc)
            
            # Index documents in batches
            if documents:
                logger.info(f"Indexing {len(documents)} documents into txtai...")
                self.txtai_db.batch_index(documents, batch_size=100)
                self.txtai_db.save()
                logger.info("Migration of embeddings completed")
            else:
                logger.warning("No documents to migrate")
                
        else:
            logger.info("No existing embeddings found to migrate")
    
    def migrate_crawled_data(self):
        """
        Migrate pending crawled data to txtai database
        """
        logger.info("Migrating crawled data...")
        
        if self.pending_embeddings_path.exists():
            logger.info(f"Found pending data at {self.pending_embeddings_path}")
            
            documents = []
            with open(self.pending_embeddings_path, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        item = json.loads(line.strip())
                        doc = {
                            'url': item.get('url', ''),
                            'title': item.get('title', ''),
                            'content': item.get('content', ''),
                            'metadata': item.get('metadata', {})
                        }
                        documents.append(doc)
                    except json.JSONDecodeError:
                        continue
            
            if documents:
                logger.info(f"Indexing {len(documents)} crawled documents...")
                self.txtai_db.batch_index(documents, batch_size=100)
                self.txtai_db.save()
                logger.info("Migration of crawled data completed")
            else:
                logger.warning("No crawled data to migrate")
                
        else:
            logger.info("No pending crawled data found")
    
    def verify_migration(self):
        """
        Verify that migration was successful
        """
        logger.info("Verifying migration...")
        
        # Load txtai database
        self.txtai_db.load()
        
        # Check document count
        doc_count = len(self.txtai_db.processed_ids)
        logger.info(f"txtai database contains {doc_count} documents")
        
        # Test search
        test_queries = [
            "AI startups",
            "machine learning",
            "funding series A"
        ]
        
        for query in test_queries:
            results = self.txtai_db.search(query, limit=5)
            logger.info(f"Query '{query}' returned {len(results)} results")
        
        # Check graph
        if self.txtai_db.graph:
            node_count = self.txtai_db.graph.number_of_nodes()
            edge_count = self.txtai_db.graph.number_of_edges()
            logger.info(f"Graph contains {node_count} nodes and {edge_count} edges")
        
        logger.info("Migration verification completed")
    
    def backup_old_data(self):
        """
        Create backup of old data before migration
        """
        backup_dir = config.DATA_DIR / "backup_pre_migration"
        backup_dir.mkdir(exist_ok=True)
        
        files_to_backup = [
            self.old_embeddings_path,
            self.old_metadata_path,
            self.old_vector_db_path,
            self.pending_embeddings_path
        ]
        
        for file_path in files_to_backup:
            if file_path.exists():
                backup_path = backup_dir / file_path.name
                logger.info(f"Backing up {file_path} to {backup_path}")
                
                import shutil
                shutil.copy2(file_path, backup_path)
        
        logger.info("Backup completed")
    
    def run_full_migration(self):
        """
        Run complete migration process
        """
        logger.info("=== Starting Full Data Migration ===")
        
        # Step 1: Backup
        logger.info("Step 1: Creating backup...")
        self.backup_old_data()
        
        # Step 2: Migrate embeddings
        logger.info("Step 2: Migrating embeddings...")
        self.migrate_embeddings()
        
        # Step 3: Migrate crawled data
        logger.info("Step 3: Migrating crawled data...")
        self.migrate_crawled_data()
        
        # Step 4: Verify
        logger.info("Step 4: Verifying migration...")
        self.verify_migration()
        
        logger.info("=== Migration Completed Successfully ===")
        
        # Print summary
        self.print_summary()
    
    def print_summary(self):
        """
        Print migration summary
        """
        print("\n" + "="*50)
        print("MIGRATION SUMMARY")
        print("="*50)
        print(f"Documents indexed: {len(self.txtai_db.processed_ids)}")
        print(f"Index location: {config.TXTAI_INDEX_PATH}")
        print(f"Backup location: {config.DATA_DIR / 'backup_pre_migration'}")
        print("\nNext steps:")
        print("1. Test the new API endpoints at port 8001")
        print("2. Update your application to use the new endpoints")
        print("3. Monitor performance and adjust search weights if needed")
        print("="*50)


def main():
    """
    Main migration function
    """
    migration = DataMigration()
    
    # Check if user wants to proceed
    print("This script will migrate your existing data to the new txtai-based system.")
    print("A backup will be created before migration.")
    response = input("Do you want to proceed? (yes/no): ")
    
    if response.lower() in ['yes', 'y']:
        migration.run_full_migration()
    else:
        print("Migration cancelled.")


if __name__ == "__main__":
    main()