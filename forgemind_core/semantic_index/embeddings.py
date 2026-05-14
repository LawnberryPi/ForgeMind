"""Semantic index and embedding storage for ForgeMind."""

import logging
import sqlite3
import numpy as np
import pickle
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, List, Tuple
from contextlib import contextmanager

from sentence_transformers import SentenceTransformer, util

logger = logging.getLogger(__name__)


class EmbeddingStore:
    """Manages text embeddings and semantic search."""
    
    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        cache_dir: str = ".forgemind/embeddings_cache",
        device: str = "cpu",
        db_path: str = ".forgemind/embeddings.db",
    ):
        """Initialize embedding store with specified model."""
        self.model_name = model_name
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.device = device
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Load model
        logger.info(f"Loading embedding model: {model_name}")
        self.model = SentenceTransformer(
            model_name,
            cache_folder=str(self.cache_dir),
            device=device
        )
        
        # Initialize database
        self._initialize_db()
        logger.info(f"Embedding store initialized with model {model_name}")
    
    @contextmanager
    def _get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            conn.close()
    
    def _initialize_db(self):
        """Initialize embeddings database."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS embeddings (
                    text_id TEXT PRIMARY KEY,
                    text TEXT NOT NULL,
                    embedding BLOB NOT NULL,
                    created_at TEXT NOT NULL
                )
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_embeddings_text_id
                ON embeddings(text_id)
            ''')
            conn.commit()
    
    def embed_text(self, text: str, text_id: Optional[str] = None) -> np.ndarray:
        """Compute embedding for text and cache it.
        
        Args:
            text: Text to embed
            text_id: Optional ID for caching
            
        Returns:
            Embedding vector (np.ndarray)
        """
        from datetime import datetime
        
        if text_id:
            # Check if already cached
            embedding = self._get_cached_embedding(text_id)
            if embedding is not None:
                logger.debug(f"Using cached embedding for {text_id}")
                return embedding
        
        # Compute embedding
        embedding = self.model.encode(text, convert_to_tensor=False)
        
        # Cache if ID provided
        if text_id:
            self._cache_embedding(text_id, text, embedding)
        
        return embedding
    
    def _cache_embedding(self, text_id: str, text: str, embedding: np.ndarray) -> None:
        """Store embedding in cache."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            embedding_blob = pickle.dumps(embedding)
            cursor.execute('''
                INSERT OR REPLACE INTO embeddings
                (text_id, text, embedding, created_at)
                VALUES (?, ?, ?, ?)
            ''', (
                text_id,
                text,
                embedding_blob,
                datetime.now(timezone.utc).isoformat(),
            ))
            conn.commit()
    
    def _get_cached_embedding(self, text_id: str) -> Optional[np.ndarray]:
        """Retrieve cached embedding."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT embedding FROM embeddings WHERE text_id = ?',
                (text_id,)
            )
            row = cursor.fetchone()
            
            if row is None:
                return None
            
            return pickle.loads(row['embedding'])
    
    def compute_similarity(self, text1: str, text2: str) -> float:
        """Compute cosine similarity between two texts.
        
        Returns:
            Similarity score between 0 and 1 (where 1 is identical).
        """
        embedding1 = self.embed_text(text1)
        embedding2 = self.embed_text(text2)
        
        # Cosine similarity using sklearn formula
        similarity = util.cos_sim(
            embedding1.reshape(1, -1),
            embedding2.reshape(1, -1)
        ).item()
        
        # Normalize to 0-1 range (cosine similarity is -1 to 1)
        normalized = (similarity + 1) / 2
        return float(normalized)
    
    def search(
        self,
        query: str,
        candidates: List[str],
        top_k: int = 10,
    ) -> List[Tuple[str, float]]:
        """Find top-k most similar candidates to query.
        
        Args:
            query: Query text
            candidates: List of candidate texts to search
            top_k: Number of top results to return
            
        Returns:
            List of (candidate, similarity_score) tuples, sorted by score descending.
        """
        query_embedding = self.embed_text(query)
        
        # Embed all candidates
        candidate_embeddings = self.model.encode(
            candidates,
            convert_to_tensor=False
        )
        
        # Compute similarities
        similarities = util.cos_sim(
            query_embedding.reshape(1, -1),
            candidate_embeddings
        ).flatten()
        
        # Get top-k
        top_k_indices = np.argsort(-similarities)[:top_k]
        
        results = [
            (candidates[idx], float((similarities[idx] + 1) / 2))
            for idx in top_k_indices
        ]
        
        return results
    
    def batch_embed(
        self,
        texts: List[str],
        text_ids: Optional[List[str]] = None,
    ) -> List[np.ndarray]:
        """Embed multiple texts at once for efficiency.
        
        Args:
            texts: List of texts to embed
            text_ids: Optional list of IDs for caching
            
        Returns:
            List of embeddings
        """
        embeddings = self.model.encode(texts, convert_to_tensor=False)
        
        # Cache if IDs provided
        if text_ids:
            for text_id, text, embedding in zip(text_ids, texts, embeddings):
                self._cache_embedding(text_id, text, embedding)
        
        return embeddings
    
    def clear_cache(self) -> None:
        """Clear all cached embeddings."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM embeddings')
            conn.commit()
        logger.info("Cleared embedding cache")
    
    def get_cache_stats(self) -> dict:
        """Get statistics about cached embeddings."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) as count FROM embeddings')
            count = cursor.fetchone()['count']
            cursor.execute('SELECT SUM(length(embedding)) as size FROM embeddings')
            size = cursor.fetchone()['size'] or 0
        
        return {
            'cached_embeddings': count,
            'cache_size_bytes': size,
        }
