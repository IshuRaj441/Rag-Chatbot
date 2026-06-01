import os
import uuid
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
        self.model = SentenceTransformer("all-MiniLM-L6-v2")

        self.qdrant_host = os.getenv("QDRANT_HOST", "localhost")
        self.qdrant_port = int(os.getenv("QDRANT_PORT", "6333"))
        self.collection_name = os.getenv("QDRANT_COLLECTION", "rag_videos")

        print(f"Connecting to Qdrant at {self.qdrant_host}:{self.qdrant_port}...")
        self.client = QdrantClient(host=self.qdrant_host, port=self.qdrant_port, https=False)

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
                    size=384,  # all-MiniLM-L6-v2 embedding dimension
                    distance=Distance.COSINE
                )
            )
            print(f"Collection '{self.collection_name}' created.")
        else:
            # Check if existing collection has wrong vector size and recreate it
            collection_info = self.client.get_collection(self.collection_name)
            vectors = collection_info.config.params.vectors
            existing_size = None
            if hasattr(vectors, "size"):
                existing_size = getattr(vectors, "size")
            elif isinstance(vectors, dict):
                existing_size = vectors.get("size")
            if existing_size != 384:
                print(f"Collection has wrong vector size ({existing_size}), recreating with size 384...")
                self.client.delete_collection(collection_name=self.collection_name)
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=384,
                        distance=Distance.COSINE
                    )
                )
                print(f"Collection '{self.collection_name}' recreated with correct size.")
            else:
                print(f"Collection '{self.collection_name}' already exists.")

    def chunk_transcript(self, transcript: str, video_meta: Dict[str, Any],
                         chunk_size: int = 512, overlap: int = 50) -> List[Dict[str, Any]]:
        """
        Split transcript into overlapping chunks with metadata.

        Args:
            transcript: Full transcript text
            video_meta: Video metadata dictionary
            chunk_size: Target chunk size in words
            overlap: Overlap between chunks in words

        Returns:
            List of chunk dictionaries with metadata
        """
        words = transcript.split()
        chunks = []

        total_chunks = max(1, (len(words) - overlap) // max(1, chunk_size - overlap))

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

        texts = [chunk["text"] for chunk in chunks]

        print(f"Generating embeddings for {len(texts)} chunks...")
        embeddings = self.model.encode(texts, normalize_embeddings=True)

        points = []
        for chunk, embedding in zip(chunks, embeddings):
            point = PointStruct(
                id=int(uuid.uuid4().int % (2**63 - 1)),
                vector=embedding.tolist(),
                payload=chunk
            )
            points.append(point)

        print(f"Storing {len(points)} points in Qdrant...")
        self.client.upsert(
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
        query_embedding = self.model.encode(query, normalize_embeddings=True)

        filter_condition = None
        if video_id_filter:
            filter_condition = Filter(
                must=[FieldCondition(
                    key="video_id",
                    match=MatchValue(value=video_id_filter)
                )]
            )

        search_result = self.client.query_points(
            collection_name=self.collection_name,
            query=query_embedding.tolist(),
            query_filter=filter_condition,
            limit=top_k,
            with_payload=True
        )

        results = []
        for hit in search_result.points:
            payload = hit.payload or {}
            result = {
                "text": payload.get("text", ""),
                "video_id": payload.get("video_id", ""),
                "creator": payload.get("creator", ""),
                "chunk_index": payload.get("chunk_index", 0),
                "score": hit.score,
                "title": payload.get("title", ""),
                "engagement_rate": payload.get("engagement_rate", 0.0),
                "upload_date": payload.get("upload_date", "")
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
                "vectors_count": collection_info.points_count,
                "indexed_vectors_count": collection_info.indexed_vectors_count,
                "points_count": collection_info.points_count,
                "status": "ok"
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}


