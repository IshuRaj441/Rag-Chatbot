from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import json
import uuid
from typing import Optional
import asyncio

from models import IngestRequest, IngestResponse, ChatRequest, HealthResponse
from ingest import run_ingest
from rag_chain import RAGChain

# Initialize FastAPI app
app = FastAPI(
    title="Social Media RAG Chatbot API",
    description="API for ingesting and querying YouTube and Instagram videos",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize RAG chain
rag_chain = RAGChain()

# In-memory storage for video metadata (for demo purposes)
# In production, use a database
video_metadata_store = {}


@app.get("/health")
async def health_check() -> HealthResponse:
    """Health check endpoint"""
    from embedder import VideoEmbedder
    
    try:
        embedder = VideoEmbedder()
        stats = embedder.get_collection_stats()
        qdrant_connected = stats.get("status") == "ok"
    except:
        qdrant_connected = False
    
    openai_configured = bool(os.getenv("OPENAI_API_KEY"))
    
    return HealthResponse(
        status="ok",
        qdrant_connected=qdrant_connected,
        openai_configured=openai_configured
    )


@app.post("/ingest", response_model=IngestResponse)
async def ingest_videos(request: IngestRequest):
    """
    Ingest YouTube and Instagram videos.
    
    Downloads audio, transcribes, extracts metadata, and stores embeddings.
    """
    try:
        result = await run_ingest(request.youtube_url, request.instagram_url)
        
        if result["status"] == "failed":
            raise HTTPException(status_code=500, detail=result.get("error", "Ingestion failed"))
        
        # Store metadata for chat sessions
        session_id = str(uuid.uuid4())
        video_metadata_store[session_id] = {
            "video_a": result["video_a"],
            "video_b": result["video_b"]
        }
        
        return IngestResponse(
            job_id=result["job_id"],
            status=result["status"],
            video_a=result["video_a"],
            video_b=result["video_b"],
            chunks_stored=result["chunks_stored"]
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/chat/stream")
async def stream_chat(
    session_id: str = Query(..., description="Session identifier"),
    question: str = Query(..., description="User's question"),
    video_meta_a: Optional[str] = Query(None, description="Video A metadata as JSON string"),
    video_meta_b: Optional[str] = Query(None, description="Video B metadata as JSON string")
):
    """
    Stream chat responses with Server-Sent Events (SSE).
    
    Either uses session_id to retrieve stored metadata or accepts metadata directly.
    """
    try:
        # Get video metadata
        video_meta_a_dict = None
        video_meta_b_dict = None
        
        if session_id in video_metadata_store:
            # Use stored metadata
            stored_meta = video_metadata_store[session_id]
            video_meta_a_dict = stored_meta["video_a"]
            video_meta_b_dict = stored_meta["video_b"]
        elif video_meta_a and video_meta_b:
            # Parse metadata from query params
            video_meta_a_dict = json.loads(video_meta_a)
            video_meta_b_dict = json.loads(video_meta_b)
        else:
            raise HTTPException(
                status_code=400,
                detail="Either provide session_id with stored metadata or video_meta_a and video_meta_b as JSON"
            )
        
        # Validate metadata has required fields
        required_fields = ["video_id", "title", "creator", "engagement_rate", "upload_date"]
        for field in required_fields:
            if field not in video_meta_a_dict or field not in video_meta_b_dict:
                raise HTTPException(
                    status_code=400,
                    detail=f"Missing required field '{field}' in video metadata"
                )
        
        async def event_generator():
            """Generator for SSE events"""
            try:
                async for token in rag_chain.stream_chat(
                    session_id=session_id,
                    question=question,
                    video_meta_a=video_meta_a_dict,
                    video_meta_b=video_meta_b_dict
                ):
                    if token.startswith("{"):
                        # Final JSON chunk
                        yield f"data: {token}\n\n"
                    else:
                        # Streaming token
                        yield f"data: {json.dumps({'token': token, 'done': False})}\n\n"
                        
            except Exception as e:
                error_msg = json.dumps({
                    "token": f"Error: {str(e)}",
                    "done": True,
                    "sources": []
                })
                yield f"data: {error_msg}\n\n"
        
        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
            }
        )
        
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON in video metadata")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/session/{session_id}")
async def clear_session(session_id: str):
    """
    Clear conversation memory for a session.
    
    Also clears stored video metadata for the session.
    """
    try:
        # Clear RAG chain memory
        rag_chain.clear_session(session_id)
        
        # Clear stored metadata
        if session_id in video_metadata_store:
            del video_metadata_store[session_id]
        
        return {"status": "success", "message": f"Session {session_id} cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/session/{session_id}/history")
async def get_session_history(session_id: str):
    """
    Get conversation history for a session.
    """
    history = rag_chain.get_session_history(session_id)
    return {"session_id": session_id, "history": history}


@app.get("/metadata/{session_id}")
async def get_session_metadata(session_id: str):
    """
    Get stored video metadata for a session.
    """
    if session_id not in video_metadata_store:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return video_metadata_store[session_id]


if __name__ == "__main__":
    import uvicorn
    import os
    
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)