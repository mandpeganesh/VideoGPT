"""Chat Pydantic schemas for request/response validation."""

from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field


class ChatQuery(BaseModel):
    """Schema for asking a question about a video."""
    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Question about the video content"
    )


class ChatSource(BaseModel):
    """Schema for a source reference in the answer."""
    text: str
    start_time: float | None = None
    end_time: float | None = None


class ChatResponse(BaseModel):
    """Schema for Q&A response."""
    answer: str
    sources: list[ChatSource] = []
    video_id: UUID
    message_id: UUID


class ChatMessageResponse(BaseModel):
    """Schema for a single chat message in history."""
    id: UUID
    role: str
    content: str
    sources: str | None = None
    created_at: datetime

    class Config:
        from_attributes = True


class ChatHistoryResponse(BaseModel):
    """Schema for chat history response."""
    messages: list[ChatMessageResponse]
    video_id: UUID
    total: int
