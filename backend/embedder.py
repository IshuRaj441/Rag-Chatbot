import os
from typing import List, Dict, Any, Optional
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue
import numpy as np
from dotenv import load_dotenv

load_dotenv()


class VideoEmbedder:
    """Handles embedding generation and vector storage for video transcripts"""
    
    def __init__(self):
        """Initialize the embedder with SentenceTransformer and Qdrant connection"""
        # Load embedding model
        print("Loading BGE-M3 embedding model...")
        self.model = SentenceTransformer("BAAI/bge-m3")
        
        # Connect to Qdrant
        self.qdrant_host = os.getenv("QDRANT_HOST", "localhost")
        self.qdrant_port = int(os.getenv("QDRANT_PORT", "6333"))
        self.collection_name = os.getenv("QDRANT_COLLECTION", "rag_videos")
        
        print(f"Connecting to Qdrant at {self.qdrant_host}:{self.qdrant_port}...")
        self.client = QdrantClient(host=self.qdrant_host, port=self.qdrant_port)
        
        # Create collection if it doesn't exist
        self._ensure_collection()
        
    def _ensure_collection(self):
        """Create Qdrant collection if it doesn't exist"""
        collections = self.client.get_collections().collections
        collection_names = [c.name for c in collections]
        
        if self.collection_name not in collection_names:
            print(f"Creating collection '{self.collection_name}'...")
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=1024,  # BGE-M3 embedding dimension
                    distance=Distance.COSINE
                )
            )
            print(f"Collection '{self.collection_name}' created.")
        else:
            print(f"Collection '{self.collection_name}' already exists.")
    
    def chunk_transcript(self, transcript: str, video_meta: Dict[str, Any], 
                         chunk_size: int = 512, overlap: int = 50) -> List[Dict[str, Any]]:
        """
        Split transcript into overlapping chunks with metadata.
        
        Args:
            transcript: Full transcript text
            video_meta: Video metadata dictionary
            chunk_size: Target chunk size in tokens (approximate)
            overlap: Overlap between chunks in tokens
            
        Returns:
            List of chunk dictionaries with metadata
        """
        # Simple word-based chunking (for production, use better tokenization)
        words = transcript.split()
        chunks = []
        
        # Calculate total chunks
        total_chunks = max(1, (len(words) - overlap) // (chunk_size - overlap))
        
        for i in range(0, len(words), chunk_size - overlap):
            chunk_words = words[i:i + chunk_size]
            if not chunk_words:
                break
                
            chunk_text = " ".join(chunk_words)
            
            chunk_data = {
                "text": chunk_text,
                "video_id": video_meta.get("video_id", "unknown"),
                "creator": video_meta.get("creator", "unknown"),
                "title": video_meta.get("title", "unknown"),
                "engagement_rate": video_meta.get("engagement_rate", 0.0),
                "upload_date": video_meta.get("upload_date", ""),
                "chunk_index": len(chunks),
                "total_chunks": total_chunks,
                # Include additional metadata for filtering
                "views": video_meta.get("views", 0),
                "likes": video_meta.get("likes", 0),
                "comments": video_meta.get("comments", 0),
                "hashtags": video_meta.get("hashtags", []),
                "duration_seconds": video_meta.get("duration_seconds", 0),
                "url": video_meta.get("url", "")
            }
            chunks.append(chunk_data)
            
        return chunks
    
    def embed_and_store(self, chunks: List[Dict[str, Any]]) -> int:
        """
        Embed chunks and store in Qdrant.
        
        Args:
            chunks: List of chunk dictionaries from chunk_transcript
            
        Returns:
            Number of chunks successfully stored
        """
        if not chunks:
            return 0
            
        # Extract text for embedding
        texts = [chunk["text"] for chunk in chunks]
        
        # Generate embeddings
        print(f"Generating embeddings for {len(texts)} chunks...")
        embeddings = self.model.encode(texts, normalize_embeddings=True)
        
        # Prepare points for Qdrant
        points = []
        for idx, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
            point = PointStruct(
                id=idx,  # Simple ID - in production use UUID
                vector=embedding.tolist(),
                payload=chunk
            )
            points.append(point)
        
        # Upsert to Qdrant
        print(f"Storing {len(points)} points in Qdrant...")
        operation_info = self.client.upsert(
            collection_name=self.collection_name,
            points=points
        )
        
        print(f"Successfully stored {len(points)} chunks.")
        return len(points)
    
    def retrieve(self, query: str, video_id_filter: Optional[str] = None, top_k: int = 6) -> List[Dict[str, Any]]:
        """
        Retrieve relevant chunks for a query.
        
        Args:
            query: Search query
            video_id_filter: Optional filter by video_id ("A" or "B")
            top_k: Number of results to return
            
        Returns:
            List of relevant chunks with scores
        """
        # Generate query embedding
        query_embedding = self.model.encode(query, normalize_embeddings=True)
        
        # Build filter if video_id_filter provided
        filter_condition = None
        if video_id_filter:
            filter_condition = Filter(
                must=[FieldCondition(
                    key="video_id",
                    match=MatchValue(value=video_id_filter)
                )]
            )
        
        # Search in Qdrant
        search_result = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_embedding.tolist(),
            query_filter=filter_condition,
            limit=top_k
        )
        
        # Format results
        results = []
        for hit in search_result:
            result = {
                "text": hit.payload.get("text", ""),
                "video_id": hit.payload.get("video_id", ""),
                "creator": hit.payload.get("creator", ""),
                "chunk_index": hit.payload.get("chunk_index", 0),
                "score": hit.score,
                "title": hit.payload.get("title", ""),
                "engagement_rate": hit.payload.get("engagement_rate", 0.0),
                "upload_date": hit.payload.get("upload_date", "")
            }
            results.append(result)
        
        return results
    
    def clear_collection(self):
        """Clear all vectors from the collection"""
        self.client.delete_collection(collection_name=self.collection_name)
        self._ensure_collection()
        print(f"Collection '{self.collection_name}' cleared and recreated.")
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the collection"""
        try:
            collection_info = self.client.get_collection(collection_name=self.collection_name)
            return {
                "vectors_count": collection_info.vectors_count,
                "indexed_vectors_count": collection_info.indexed_vectors_count,
                "points_count": collection_info.points_count,
                "status": "ok"
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}


# Test the embedder
if __name__ == "__main__":
    # Initialize embedder
    embedder = VideoEmbedder()
    
    # Test chunking
    test_transcript = """
    This is a test transcript for a video about artificial intelligence and machine learning.
    Artificial intelligence is transforming many industries today. Machine learning algorithms 
    can now recognize patterns in data that humans might miss. Deep learning has enabled 
    breakthroughs in computer vision and natural language processing. The future of AI looks 
    promising with advancements in reinforcement learning and generative models.
    """
    
    test_meta = {
        "video_id": "A",
        "creator": "Test Creator",
        "title": "Test Video About AI",
        "engagement_rate": 4.2,
        "upload_date": "2024-01-15",
        "views": 10000,
        "likes": 420,
        "comments": 58,
        "hashtags": ["ai", "machinelearning", "tech"],
        "duration_seconds": 300,
        "url": "https://example.com/test"
    }
    
    print("Testing chunk_transcript...")
    chunks = embedder.chunk_transcript(test_transcript, test_meta, chunk_size=50, overlap=10)
    print(f"Created {len(chunks)} chunks")
    print(f"First chunk: {chunks[0]['text'][:100]}...")
    
    # Test embedding and storage
    print("\nTesting embed_and_store...")
    stored_count = embedder.embed_and_store(chunks[:3])  # Store first 3 chunks for test
    print(f"Stored {stored_count} chunks")
    
    # Test retrieval
    print("\nTesting retrieve...")
    results = embedder.retrieve("artificial intelligence machine learning", top_k=2)
    print(f"Retrieved {len(results)} results")
    for i, result in enumerate(results):
        print(f"Result {i+1}: Score={result['score']:.4f}, Video={result['video_id']}, "
              f"Chunk={result['chunk_index']}, Text={result['text'][:80]}...")
    
    # Test collection stats
    print("\nTesting get_collection_stats...")
    stats = embedder.get_collection_stats()
    print(f"Collection stats: {stats}")