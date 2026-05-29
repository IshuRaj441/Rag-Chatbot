from typing import List, Literal, Optional
from pydantic import BaseModel, Field
from datetime import datetime


class VideoMeta(BaseModel):
    """Metadata for a video (YouTube or Instagram)"""
    video_id: Literal["A", "B"] = Field(..., description="Video identifier: A for YouTube, B for Instagram")
    url: str = Field(..., description="Original video URL")
    title: str = Field(..., description="Video title or caption")
    creator: str = Field(..., description="Creator/channel/account name")
    follower_count: int = Field(..., description="Number of followers/subscribers")
    views: int = Field(..., description="View count")
    likes: int = Field(..., description="Like count")
    comments: int = Field(..., description="Comment count")
    hashtags: List[str] = Field(default_factory=list, description="List of hashtags")
    upload_date: str = Field(..., description="Upload date in ISO format")
    duration_seconds: int = Field(..., description="Duration in seconds")
    engagement_rate: float = Field(..., description="Engagement rate as percentage")


class IngestRequest(BaseModel):
    """Request model for video ingestion"""
    youtube_url: str = Field(..., description="YouTube video URL")
    instagram_url: str = Field(..., description="Instagram Reel URL")


class IngestResponse(BaseModel):
    """Response model for video ingestion"""
    job_id: str = Field(..., description="Unique job identifier")
    status: str = Field(..., description="Ingestion status")
    video_a: VideoMeta = Field(..., description="YouTube video metadata")
    video_b: VideoMeta = Field(..., description="Instagram video metadata")
    chunks_stored: int = Field(..., description="Number of transcript chunks stored in vector DB")


class ChatRequest(BaseModel):
    """Request model for chat queries"""
    session_id: str = Field(..., description="Session identifier for conversation memory")
    question: str = Field(..., description="User's question")


class ChatMessage(BaseModel):
    """Message model for chat history"""
    role: str = Field(..., description="Message role: 'user' or 'assistant'")
    content: str = Field(..., description="Message content")
    timestamp: datetime = Field(default_factory=datetime.now, description="Message timestamp")


class ChatResponse(BaseModel):
    """Response model for chat queries (non-streaming)"""
    answer: str = Field(..., description="Assistant's response")
    sources: List[dict] = Field(default_factory=list, description="Source citations")
    session_id: str = Field(..., description="Session identifier")


class HealthResponse(BaseModel):
    """Health check response"""
    status: str = Field(default="ok", description="Service status")
    qdrant_connected: bool = Field(..., description="Qdrant connection status")
    openai_configured: bool = Field(..., description="OpenAI API configuration status")