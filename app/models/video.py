"""Video ORM model."""

import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import Column, String, DateTime, Text, Enum, ForeignKey, Float
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class VideoStatus(str, PyEnum):
    """Video processing status enum."""
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    ERROR = "error"


class VideoType(str, PyEnum):
    """Video source type enum."""
    YOUTUBE = "youtube"
    MP4 = "mp4"
    OTHER = "other"


class Video(Base):
    __tablename__ = "videos"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    url = Column(String(2048), nullable=False)
    title = Column(String(500), nullable=True)
    video_type = Column(
        Enum(VideoType, values_callable=lambda enum: [e.value for e in enum]),
        nullable=False,
        default=VideoType.OTHER,
    )
    status = Column(
        Enum(VideoStatus, values_callable=lambda enum: [e.value for e in enum]),
        nullable=False,
        default=VideoStatus.PENDING,
    )
    error_message = Column(Text, nullable=True)
    transcript = Column(Text, nullable=True)
    duration = Column(Float, nullable=True)  # Duration in seconds
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    owner = relationship("User", back_populates="videos")
    chat_messages = relationship("ChatMessage", back_populates="video", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Video(id={self.id}, url={self.url}, status={self.status})>"
