import asyncio
import uuid
from typing import Dict, Any
from datetime import datetime

from metadata_extractor import extract_youtube_metadata, extract_instagram_metadata, transcribe_video
from embedder import VideoEmbedder
from models import VideoMeta


async def run_ingest(youtube_url: str, instagram_url: str) -> Dict[str, Any]:
    """
    Run the complete ingestion pipeline for YouTube and Instagram videos.
    
    Args:
        youtube_url: YouTube video URL
        instagram_url: Instagram Reel URL
        
    Returns:
        Dictionary with video metadata and ingestion results
    """
    job_id = str(uuid.uuid4())[:8]
    print(f"Starting ingestion job {job_id}...")
    
    try:
        # Step 1: Extract metadata concurrently
        print("Extracting metadata from YouTube and Instagram...")
        youtube_meta_task = extract_youtube_metadata(youtube_url)
        instagram_meta_task = extract_instagram_metadata(instagram_url)
        
        youtube_meta_raw, instagram_meta_raw = await asyncio.gather(
            youtube_meta_task, instagram_meta_task
        )
        
        # Add video_id to metadata
        youtube_meta_raw["video_id"] = "A"
        youtube_meta_raw["url"] = youtube_url
        
        instagram_meta_raw["video_id"] = "B"
        instagram_meta_raw["url"] = instagram_url
        
        # Convert to VideoMeta objects for validation
        video_a = VideoMeta(**youtube_meta_raw)
        video_b = VideoMeta(**instagram_meta_raw)
        
        print(f"YouTube metadata extracted: {video_a.title}")
        print(f"Instagram metadata extracted: {video_b.title}")
        
        # Step 2: Transcribe videos concurrently
        print("Transcribing videos...")
        youtube_transcript_task = transcribe_video(youtube_url, "video_a")
        instagram_transcript_task = transcribe_video(instagram_url, "video_b")
        
        youtube_transcript, instagram_transcript = await asyncio.gather(
            youtube_transcript_task, instagram_transcript_task
        )
        
        print(f"YouTube transcript length: {len(youtube_transcript)} characters")
        print(f"Instagram transcript length: {len(instagram_transcript)} characters")
        
        # Step 3: Chunk and embed transcripts
        print("Chunking and embedding transcripts...")
        embedder = VideoEmbedder()
        
        # Chunk YouTube transcript
        youtube_chunks = embedder.chunk_transcript(
            youtube_transcript, 
            youtube_meta_raw,
            chunk_size=512,
            overlap=50
        )
        
        # Chunk Instagram transcript
        instagram_chunks = embedder.chunk_transcript(
            instagram_transcript,
            instagram_meta_raw,
            chunk_size=512,
            overlap=50
        )
        
        # Combine and store chunks
        all_chunks = youtube_chunks + instagram_chunks
        chunks_stored = embedder.embed_and_store(all_chunks)
        
        print(f"Stored {chunks_stored} chunks in vector database")
        
        # Step 4: Return results
        return {
            "job_id": job_id,
            "status": "completed",
            "video_a": video_a.dict(),
            "video_b": video_b.dict(),
            "chunks_stored": chunks_stored,
            "transcript_stats": {
                "youtube_length": len(youtube_transcript),
                "instagram_length": len(instagram_transcript),
                "youtube_chunks": len(youtube_chunks),
                "instagram_chunks": len(instagram_chunks)
            }
        }
        
    except Exception as e:
        print(f"Ingestion failed: {e}")
        return {
            "job_id": job_id,
            "status": "failed",
            "error": str(e),
            "video_a": None,
            "video_b": None,
            "chunks_stored": 0
        }


async def test_ingestion():
    """Test the ingestion pipeline with sample URLs"""
    # Sample URLs (these won't actually work without real videos)
    youtube_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    instagram_url = "https://www.instagram.com/reel/Cxample123/"
    
    print("Testing ingestion pipeline...")
    print(f"YouTube URL: {youtube_url}")
    print(f"Instagram URL: {instagram_url}")
    
    try:
        result = await run_ingest(youtube_url, instagram_url)
        print(f"\nIngestion result:")
        print(f"Job ID: {result['job_id']}")
        print(f"Status: {result['status']}")
        
        if result['status'] == 'completed':
            print(f"\nVideo A (YouTube):")
            print(f"  Title: {result['video_a']['title']}")
            print(f"  Creator: {result['video_a']['creator']}")
            print(f"  Views: {result['video_a']['views']}")
            print(f"  Engagement Rate: {result['video_a']['engagement_rate']}%")
            
            print(f"\nVideo B (Instagram):")
            print(f"  Title: {result['video_b']['title']}")
            print(f"  Creator: {result['video_b']['creator']}")
            print(f"  Views: {result['video_b']['views']}")
            print(f"  Engagement Rate: {result['video_b']['engagement_rate']}%")
            
            print(f"\nChunks stored: {result['chunks_stored']}")
            if 'transcript_stats' in result:
                stats = result['transcript_stats']
                print(f"YouTube transcript: {stats['youtube_length']} chars, {stats['youtube_chunks']} chunks")
                print(f"Instagram transcript: {stats['instagram_length']} chars, {stats['instagram_chunks']} chunks")
        else:
            print(f"Error: {result.get('error', 'Unknown error')}")
            
    except Exception as e:
        print(f"Test failed: {e}")


if __name__ == "__main__":
    # Run test
    asyncio.run(test_ingestion())