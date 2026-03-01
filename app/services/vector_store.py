"""ChromaDB vector store service - store and query transcript embeddings."""

import logging
from typing import Optional

import chromadb
from openai import OpenAI

from app.config import settings

logger = logging.getLogger(__name__)

# Initialize ChromaDB persistent client
chroma_client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIRECTORY)

# Initialize OpenAI client for embeddings
openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)

# Collection name prefix
COLLECTION_PREFIX = "video_"


def _get_collection_name(video_id: str) -> str:
    """Generate a collection name for a video."""
    # ChromaDB collection names must be 3-63 chars, alphanumeric + underscores/hyphens
    clean_id = video_id.replace("-", "_")
    return f"{COLLECTION_PREFIX}{clean_id}"


def get_embedding(text: str) -> list[float]:
    """Generate an embedding vector for a given text using OpenAI."""
    try:
        response = openai_client.embeddings.create(
            model=settings.OPENAI_EMBEDDING_MODEL,
            input=text,
        )
        return response.data[0].embedding
    except Exception as e:
        logger.error(f"Failed to generate embedding: {e}")
        raise


def get_embeddings_batch(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for a batch of texts."""
    try:
        response = openai_client.embeddings.create(
            model=settings.OPENAI_EMBEDDING_MODEL,
            input=texts,
        )
        return [item.embedding for item in response.data]
    except Exception as e:
        logger.error(f"Failed to generate batch embeddings: {e}")
        raise


def store_video_embeddings(video_id: str, chunks: list[dict]) -> None:
    """
    Store transcript chunk embeddings in ChromaDB.

    Args:
        video_id: UUID of the video
        chunks: List of dicts with keys: text, start_time, end_time, chunk_index
    """
    collection_name = _get_collection_name(video_id)

    # Get or create collection
    collection = chroma_client.get_or_create_collection(
        name=collection_name,
        metadata={"video_id": video_id},
    )

    # Prepare data
    texts = [chunk["text"] for chunk in chunks]
    ids = [f"{video_id}_chunk_{chunk['chunk_index']}" for chunk in chunks]
    metadatas = [
        {
            "video_id": video_id,
            "chunk_index": chunk["chunk_index"],
            "start_time": chunk.get("start_time", 0.0),
            "end_time": chunk.get("end_time", 0.0),
        }
        for chunk in chunks
    ]

    # Generate embeddings in batches
    batch_size = 100
    all_embeddings = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        embeddings = get_embeddings_batch(batch)
        all_embeddings.extend(embeddings)

    # Add to ChromaDB
    collection.add(
        ids=ids,
        embeddings=all_embeddings,
        documents=texts,
        metadatas=metadatas,
    )

    logger.info(f"Stored {len(chunks)} embeddings for video {video_id}")


def query_video_embeddings(
    video_id: str,
    query_text: str,
    n_results: int = 5,
) -> list[dict]:
    """
    Query ChromaDB for the most relevant transcript chunks.

    Args:
        video_id: UUID of the video
        query_text: User's question/query
        n_results: Number of results to return

    Returns:
        List of dicts with keys: text, start_time, end_time, distance
    """
    collection_name = _get_collection_name(video_id)

    try:
        collection = chroma_client.get_collection(name=collection_name)
    except Exception:
        logger.error(f"Collection not found for video {video_id}")
        return []

    # Generate query embedding
    query_embedding = get_embedding(query_text)

    # Query ChromaDB
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(n_results, collection.count()),
    )

    # Format results
    formatted_results = []
    if results and results["documents"] and results["documents"][0]:
        for i, doc in enumerate(results["documents"][0]):
            metadata = results["metadatas"][0][i] if results["metadatas"] else {}
            distance = results["distances"][0][i] if results["distances"] else 0.0
            formatted_results.append({
                "text": doc,
                "start_time": metadata.get("start_time", 0.0),
                "end_time": metadata.get("end_time", 0.0),
                "chunk_index": metadata.get("chunk_index", 0),
                "distance": distance,
            })

    return formatted_results


def delete_video_embeddings(video_id: str) -> None:
    """Delete all embeddings for a video from ChromaDB."""
    collection_name = _get_collection_name(video_id)
    try:
        chroma_client.delete_collection(name=collection_name)
        logger.info(f"Deleted embeddings collection for video {video_id}")
    except Exception as e:
        logger.warning(f"Failed to delete collection for video {video_id}: {e}")
