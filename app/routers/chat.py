"""Chat router - Q&A queries and chat history."""

import json
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.video import Video, VideoStatus
from app.models.chat import ChatMessage
from app.schemas.chat import (
    ChatQuery,
    ChatResponse,
    ChatSource,
    ChatHistoryResponse,
    ChatMessageResponse,
)
from app.services.vector_store import query_video_embeddings
from app.services.llm_service import generate_answer
from app.utils.dependencies import get_current_user

router = APIRouter(prefix="/api/v1/chat", tags=["Chat"])


@router.post("/{video_id}/query", response_model=ChatResponse)
def ask_question(
    video_id: UUID,
    query: ChatQuery,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Ask a question about a specific video's content.
    Uses RAG (Retrieval-Augmented Generation) to find relevant transcript
    segments and generate an answer.
    """
    # Verify video exists and belongs to the user
    video = (
        db.query(Video)
        .filter(Video.id == video_id, Video.user_id == current_user.id)
        .first()
    )
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )

    # Ensure video has been processed
    if video.status != VideoStatus.READY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Video is not ready for queries. Current status: {video.status.value}",
        )

    # Retrieve relevant transcript chunks from ChromaDB
    relevant_chunks = query_video_embeddings(
        video_id=str(video_id),
        query_text=query.question,
        n_results=5,
    )

    if not relevant_chunks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No relevant content found in the video transcript",
        )

    # Get recent chat history for conversational context
    recent_messages = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.video_id == video_id,
            ChatMessage.user_id == current_user.id,
        )
        .order_by(ChatMessage.created_at.desc())
        .limit(10)
        .all()
    )
    # Reverse to chronological order
    recent_messages.reverse()
    chat_history = [
        {"role": msg.role, "content": msg.content}
        for msg in recent_messages
    ]

    # Generate answer using LLM
    try:
        result = generate_answer(
            question=query.question,
            relevant_chunks=relevant_chunks,
            chat_history=chat_history,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )

    # Save user question to chat history
    user_message = ChatMessage(
        user_id=current_user.id,
        video_id=video_id,
        role="user",
        content=query.question,
    )
    db.add(user_message)

    # Save assistant answer to chat history
    assistant_message = ChatMessage(
        user_id=current_user.id,
        video_id=video_id,
        role="assistant",
        content=result["answer"],
        sources=json.dumps(result["sources"]),
    )
    db.add(assistant_message)
    db.commit()
    db.refresh(assistant_message)

    # Build response
    sources = [
        ChatSource(
            text=s["text"],
            start_time=s.get("start_time"),
            end_time=s.get("end_time"),
        )
        for s in result["sources"]
    ]

    return ChatResponse(
        answer=result["answer"],
        sources=sources,
        video_id=video_id,
        message_id=assistant_message.id,
    )


@router.get("/{video_id}/history", response_model=ChatHistoryResponse)
def get_chat_history(
    video_id: UUID,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get chat history for a specific video."""
    # Verify video exists and belongs to the user
    video = (
        db.query(Video)
        .filter(Video.id == video_id, Video.user_id == current_user.id)
        .first()
    )
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )

    query = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.video_id == video_id,
            ChatMessage.user_id == current_user.id,
        )
    )
    total = query.count()
    messages = (
        query.order_by(ChatMessage.created_at.asc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    return ChatHistoryResponse(
        messages=[ChatMessageResponse.model_validate(m) for m in messages],
        video_id=video_id,
        total=total,
    )


@router.delete("/{video_id}/history", status_code=status.HTTP_204_NO_CONTENT)
def clear_chat_history(
    video_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Clear all chat history for a specific video."""
    video = (
        db.query(Video)
        .filter(Video.id == video_id, Video.user_id == current_user.id)
        .first()
    )
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )

    db.query(ChatMessage).filter(
        ChatMessage.video_id == video_id,
        ChatMessage.user_id == current_user.id,
    ).delete()
    db.commit()
    return None
