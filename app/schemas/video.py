"""Video Pydantic schemas for request/response validation."""

from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, HttpUrl


class VideoCreate(BaseModel):
    """Schema for submitting a video URL."""
    url: str = Field(..., description="YouTube URL or hosted video URL")
    title: str | None = Field(None, max_length=500, description="Optional custom title for the video")


class VideoResponse(BaseModel):
    """Schema for video response."""
    id: UUID
    url: str
    title: str | None = None
    video_type: str
    status: str
    error_message: str | None = None
    duration: float | None = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class VideoListResponse(BaseModel):
    """Schema for paginated video list response."""
    videos: list[VideoResponse]
    total: int
    page: int
    per_page: int


class VideoStatusResponse(BaseModel):
    """Schema for video processing status."""
    id: UUID
    status: str
    error_message: str | None = None
