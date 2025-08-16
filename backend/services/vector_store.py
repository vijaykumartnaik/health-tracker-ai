"""
Vector store service for semantic search over health documents
"""

import faiss
import numpy as np
import json
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import logging
import pickle

from core.config import get_settings
from services.llm_service import LLMOrchestratorService

logger = logging.getLogger(__name__)
settings = get_settings()

class VectorStoreService:
    """Service for semantic search using FAISS vector store"""
    
    def __init__(self):
        self.embeddings_dir = settings.embeddings_dir
        self.dimension = 768  # nomic-embed-text embedding dimension
        self.index_file = self.embeddings_dir / "health_index.faiss"
        self.metadata_file = self.embeddings_dir / "health_metadata.json"
        
        # Initialize FAISS index
        self.index = None
        self.metadata = []
        self._load_or_create_index()
    
    def _load_or_create_index(self):
        """Load existing index or create new one"""
        
        if self.index_file.exists() and self.metadata_file.exists():
            try:
                # Load existing index
                self.index = faiss.read_index(str(self.index_file))
                with open(self.metadata_file, 'r') as f:
                    self.metadata = json.load(f)
                logger.info(f"Loaded vector index with {self.index.ntotal} documents")
            except Exception as e:
                logger.error(f"Failed to load vector index: {e}")
                self._create_new_index()
        else:
            self._create_new_index()
    
    def _create_new_index(self):
        """Create new FAISS index"""
        self.index = faiss.IndexFlatIP(self.dimension)  # Inner product for normalized vectors
        self.metadata = []
        logger.info("Created new vector index")
    
    async def add_document(
        self, 
        content: str, 
        doc_type: str,
        source: str,
        metadata: Dict[str, Any]
    ) -> str:
        """Add document to vector store"""
        
        try:
            # Generate embedding
            embedding = await self._get_embedding(content)
            
            # Normalize embedding for cosine similarity
            embedding = embedding / np.linalg.norm(embedding)
            
            # Add to index
            self.index.add(embedding.reshape(1, -1))
            
            # Store metadata
            doc_id = f"{doc_type}_{len(self.metadata)}"
            doc_metadata = {
                "id": doc_id,
                "content": content,
                "type": doc_type,
                "source": source,
                "metadata": metadata,
                "added_at": str(np.datetime64('now'))
            }
            self.metadata.append(doc_metadata)
            
            # Save index
            await self._save_index()
            
            return doc_id
            
        except Exception as e:
            logger.error(f"Failed to add document to vector store: {e}")
            raise
    
    async def search_similar(
        self, 
        query: str, 
        top_k: int = 5,
        doc_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Search for similar documents"""
        
        try:
            if self.index.ntotal == 0:
                return []
            
            # Generate query embedding
            query_embedding = await self._get_embedding(query)
            query_embedding = query_embedding / np.linalg.norm(query_embedding)
            
            # Search
            scores, indices = self.index.search(query_embedding.reshape(1, -1), top_k)
            
            results = []
            for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
                if idx >= 0 and idx < len(self.metadata):
                    doc_metadata = self.metadata[idx]
                    
                    # Filter by doc_type if specified
                    if doc_type and doc_metadata["type"] != doc_type:
                        continue
                    
                    results.append({
                        "id": doc_metadata["id"],
                        "content": doc_metadata["content"],
                        "score": float(score),
                        "type": doc_metadata["type"],
                        "source": doc_metadata["source"],
                        "metadata": doc_metadata["metadata"]
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"Failed to search vector store: {e}")
            return []
    
    async def _get_embedding(self, text: str) -> np.ndarray:
        """Generate embedding for text using Ollama"""
        
        try:
            import httpx
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{settings.ollama_base_url}/api/embeddings",
                    json={
                        "model": settings.ollama_embedding_model,
                        "prompt": text
                    }
                )
                response.raise_for_status()
                
                result = response.json()
                embedding = np.array(result["embedding"], dtype=np.float32)
                
                return embedding
                
        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            # Return random embedding as fallback
            return np.random.randn(self.dimension).astype(np.float32)
    
    async def _save_index(self):
        """Save index and metadata to disk"""
        
        try:
            faiss.write_index(self.index, str(self.index_file))
            
            with open(self.metadata_file, 'w') as f:
                json.dump(self.metadata, f, indent=2)
                
        except Exception as e:
            logger.error(f"Failed to save vector index: {e}")
    
    async def add_pdf_content(self, pdf_content: str, filename: str) -> str:
        """Add PDF content to vector store"""
        
        # Split content into chunks
        chunks = self._split_text(pdf_content)
        
        doc_ids = []
        for i, chunk in enumerate(chunks):
            doc_id = await self.add_document(
                content=chunk,
                doc_type="pdf_chunk",
                source=filename,
                metadata={
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "filename": filename
                }
            )
            doc_ids.append(doc_id)
        
        return f"Added {len(doc_ids)} chunks from {filename}"
    
    async def add_insight_content(self, insight_text: str, insight_id: str) -> str:
        """Add AI insight to vector store"""
        
        return await self.add_document(
            content=insight_text,
            doc_type="ai_insight", 
            source="llm_generated",
            metadata={
                "insight_id": insight_id,
                "generated_at": str(np.datetime64('now'))
            }
        )
    
    def _split_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """Split text into overlapping chunks"""
        
        words = text.split()
        chunks = []
        
        for i in range(0, len(words), chunk_size - overlap):
            chunk_words = words[i:i + chunk_size]
            chunk = " ".join(chunk_words)
            chunks.append(chunk)
            
            if i + chunk_size >= len(words):
                break
        
        return chunks
    
    async def get_document_stats(self) -> Dict[str, Any]:
        """Get statistics about stored documents"""
        
        stats = {
            "total_documents": len(self.metadata),
            "by_type": {},
            "index_size": self.index.ntotal if self.index else 0
        }
        
        # Count by type
        for doc in self.metadata:
            doc_type = doc["type"]
            stats["by_type"][doc_type] = stats["by_type"].get(doc_type, 0) + 1
        
        return stats

# Service instance
vector_store = VectorStoreService()