from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import json
import uuid
import os
from typing import Optional
import asyncio
from dotenv import load_dotenv

from models import IngestRequest, IngestResponse, ChatRequest, HealthResponse
from ingest import run_ingest
from rag_chain import RAGChain

load_dotenv()

app = FastAPI(
    title="Social Media RAG Chatbot API",
    description="API for ingesting and querying YouTube and Instagram videos",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

rag_chain = RAGChain()
video_metadata_store = {}


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "ok", "qdrant_connected": True, "gemini_configured": bool(os.getenv("GEMINI_API_KEY"))}


@app.post("/ingest")
async def ingest_videos(request: IngestRequest):
    """Ingest YouTube and Instagram videos."""
    try:
        result = await run_ingest(request.youtube_url, request.instagram_url)

        if result.get("status") == "failed":
            raise HTTPException(status_code=500, detail=result.get("error", "Ingestion failed"))

        session_id = str(uuid.uuid4())
        video_metadata_store[session_id] = {
            "video_a": result["video_a"],
            "video_b": result["video_b"]
        }

        return {
            "job_id": result.get("job_id", str(uuid.uuid4())),
            "status": result.get("status", "completed"),
            "video_a": result["video_a"],
            "video_b": result["video_b"],
            "chunks_stored": result.get("chunks_stored", 0)
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/chat/stream")
async def stream_chat(
    session_id: str = Query(...),
    question: str = Query(...),
    video_meta_a: Optional[str] = Query(None),
    video_meta_b: Optional[str] = Query(None)
):
    """Stream chat responses with SSE."""
    try:
        video_meta_a_dict = None
        video_meta_b_dict = None

        if session_id in video_metadata_store:
            stored_meta = video_metadata_store[session_id]
            video_meta_a_dict = stored_meta["video_a"]
            video_meta_b_dict = stored_meta["video_b"]
        elif video_meta_a and video_meta_b:
            try:
                video_meta_a_dict = json.loads(video_meta_a)
                video_meta_b_dict = json.loads(video_meta_b)
            except json.JSONDecodeError:
                raise HTTPException(status_code=400, detail="Invalid JSON in video metadata")
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide video_meta_a and video_meta_b as JSON query params"
            )

        # Only require video_id — everything else is optional
        for meta, label in [(video_meta_a_dict, "A"), (video_meta_b_dict, "B")]:
            if not meta.get("video_id"):
                meta["video_id"] = label
            # Fill defaults for any missing fields
            meta.setdefault("title", f"Video {meta['video_id']}")
            meta.setdefault("creator", "Unknown")
            meta.setdefault("engagement_rate", 0.0)
            meta.setdefault("upload_date", "")
            meta.setdefault("views", 0)
            meta.setdefault("likes", 0)
            meta.setdefault("comments", 0)
            meta.setdefault("follower_count", 0)
            meta.setdefault("hashtags", [])
            meta.setdefault("duration_seconds", 0)

        async def event_generator():
            try:
                async for token in rag_chain.stream_chat(
                    session_id=session_id,
                    question=question,
                    video_meta_a=video_meta_a_dict,
                    video_meta_b=video_meta_b_dict
                ):
                    if token.startswith("{"):
                        # Final JSON chunk with sources
                        yield f"data: {token}\n\n"
                    else:
                        # Regular token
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
                "X-Accel-Buffering": "no"
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/session/{session_id}")
async def clear_session(session_id: str):
    """Clear conversation memory for a session."""
    try:
        rag_chain.clear_session(session_id)
        if session_id in video_metadata_store:
            del video_metadata_store[session_id]
        return {"status": "success", "message": f"Session {session_id} cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/session/{session_id}/history")
async def get_session_history(session_id: str):
    """Get conversation history for a session."""
    history = rag_chain.get_session_history(session_id)
    return {"session_id": session_id, "history": history}


@app.get("/metadata/{session_id}")
async def get_session_metadata(session_id: str):
    """Get stored video metadata for a session."""
    if session_id not in video_metadata_store:
        raise HTTPException(status_code=404, detail="Session not found")
    return video_metadata_store[session_id]


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)