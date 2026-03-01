"""LLM service - RAG-based Q&A with OpenAI GPT."""

import json
import logging
from typing import Optional

from openai import OpenAI

from app.config import settings

logger = logging.getLogger(__name__)

# Initialize OpenAI client
client = OpenAI(api_key=settings.OPENAI_API_KEY)

SYSTEM_PROMPT = """You are VideoGPT, an AI assistant that answers questions about video content based on the provided transcript excerpts.

Instructions:
- Answer the user's question based ONLY on the provided transcript context.
- If the answer is not found in the provided context, say so clearly. Do not make up information.
- When referencing specific parts of the video, mention the approximate timestamp (e.g., "Around 2:30...").
- Be concise and direct in your answers.
- If the question is vague, provide the most relevant information from the context.
"""


def build_context_prompt(relevant_chunks: list[dict]) -> str:
    """Build the context section of the prompt from retrieved chunks."""
    if not relevant_chunks:
        return "No relevant transcript context found."

    context_parts = []
    for i, chunk in enumerate(relevant_chunks, 1):
        start = chunk.get("start_time", 0.0)
        end = chunk.get("end_time", 0.0)
        start_min, start_sec = int(start // 60), int(start % 60)
        end_min, end_sec = int(end // 60), int(end % 60)

        timestamp = f"[{start_min:02d}:{start_sec:02d} - {end_min:02d}:{end_sec:02d}]"
        context_parts.append(f"Excerpt {i} {timestamp}:\n{chunk['text']}")

    return "\n\n".join(context_parts)


def generate_answer(
    question: str,
    relevant_chunks: list[dict],
    chat_history: Optional[list[dict]] = None,
) -> dict:
    """
    Generate an answer to the user's question using RAG.

    Args:
        question: User's question about the video
        relevant_chunks: Retrieved transcript chunks from ChromaDB
        chat_history: Optional previous messages for context

    Returns:
        dict with keys: answer, sources
    """
    context = build_context_prompt(relevant_chunks)

    # Build messages
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
    ]

    # Add chat history for conversational context (last 6 messages max)
    if chat_history:
        for msg in chat_history[-6:]:
            messages.append({
                "role": msg["role"],
                "content": msg["content"],
            })

    # Add the current question with context
    user_message = f"""Based on the following transcript excerpts from the video, please answer my question.

--- TRANSCRIPT CONTEXT ---
{context}
--- END CONTEXT ---

My question: {question}"""

    messages.append({"role": "user", "content": user_message})

    try:
        response = client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=messages,
            temperature=0.3,
            max_tokens=1000,
        )

        answer = response.choices[0].message.content.strip()

        # Build sources list
        sources = []
        for chunk in relevant_chunks:
            sources.append({
                "text": chunk["text"][:200] + "..." if len(chunk["text"]) > 200 else chunk["text"],
                "start_time": chunk.get("start_time", 0.0),
                "end_time": chunk.get("end_time", 0.0),
            })

        return {
            "answer": answer,
            "sources": sources,
        }

    except Exception as e:
        logger.error(f"OpenAI API error: {e}")
        raise ValueError(f"Failed to generate answer: {str(e)}")
