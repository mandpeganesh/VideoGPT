# VideoGPT - Interactive Video Analysis System

A full-stack application that enables users to load, query, and interact with video content using AI. Submit a YouTube or hosted MP4 video URL, and the system will extract the transcript and allow you to ask questions about the content using RAG (Retrieval-Augmented Generation).

The application includes a **production-grade single-page frontend** served directly from FastAPI at `/` — featuring a dark editorial aesthetic, full authentication flow, video library management, and an interactive chat interface for Q&A.

## Architecture

```
┌─────────┐     ┌──────────────┐     ┌──────────┐
│  Client  │────▶│  FastAPI App  │────▶│ PostgreSQL│
└─────────┘     └──────┬───────┘     └──────────┘
                       │
                       ├──────────▶ Background Worker
                       │            (Celery or Thread)
                       │               │
                       │               ├── YouTube Transcript API
                       │               ├── Whisper (OpenAI)
                       │               └── OpenAI Embeddings
                       │
                       ├──────────▶ ChromaDB (Vector Store)
                       │
                       ├──────────▶ OpenAI GPT (Q&A)
                       │
                       └──────────▶ Redis (Task Queue)
```

### How It Works

1. **Video Submission**: User submits a video URL via the API
2. **Background Processing** (Celery worker or background thread):
   - Extracts transcript (YouTube Transcript API for YouTube videos, OpenAI Whisper for MP4/others)
   - Chunks the transcript into segments (~500 tokens each with overlap)
   - Generates vector embeddings via OpenAI Embeddings API
   - Stores embeddings in ChromaDB for semantic search
3. **Q&A** (RAG Pattern):
   - User asks a question about the video
   - System finds the most relevant transcript chunks via semantic search
   - Sends relevant chunks + question to GPT for context-aware answer
   - Returns the answer with source timestamps

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend Framework | Python 3.11+ / FastAPI |
| Database | PostgreSQL 16 |
| Vector Store | ChromaDB (embedded) |
| Task Queue | Celery + Redis |
| LLM | OpenAI GPT-3.5-turbo / GPT-4 |
| Embeddings | OpenAI text-embedding-ada-002 |
| Transcription | youtube-transcript-api + OpenAI Whisper |
| Frontend | Single-page HTML/CSS/JS app (served from FastAPI) |
| Auth | JWT (python-jose + passlib/bcrypt) |
| ORM | SQLAlchemy 2.0 + Alembic |

## Prerequisites

- Python 3.11+
- Docker & Docker Compose (for PostgreSQL + Redis)
- OpenAI API Key
- FFmpeg (required for Whisper audio processing)

## Setup & Installation

### 1. Clone the repository

```bash
git clone https://github.com/your-username/VideoGPT.git
cd VideoGPT
```

### 2. Create virtual environment

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
# Edit .env and add your OpenAI API key and other settings
```

Key environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql://...` | PostgreSQL connection string |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection string |
| `OPENAI_API_KEY` | (required) | Your OpenAI API key |
| `OPENAI_MODEL` | `gpt-3.5-turbo` | GPT model for Q&A |
| `USE_CELERY` | `false` | Set to `true` to use Celery workers instead of background threads |
| `JWT_SECRET_KEY` | (change in prod) | Secret key for JWT token signing |

### 5. Start PostgreSQL & Redis

```bash
docker-compose up -d
```

### 6. Run database migrations

```bash
alembic upgrade head
```

### 7. Start the application

```bash
# Start the FastAPI server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

#### Option A: Thread-based processing (recommended for local/Windows development)

Set `USE_CELERY=false` in your `.env` file (this is the default). Video processing runs in background threads within the FastAPI process — no Celery worker needed.

#### Option B: Celery worker (production / Linux)

Set `USE_CELERY=true` in your `.env` file, then start a Celery worker in a separate terminal:

```bash
celery -A app.workers.celery_app worker --loglevel=info --pool=solo
```

> **Note**: Celery's default `prefork` pool does not work on Windows. Use `--pool=solo` on Windows or use Option A instead.

### 8. Access the application

- **Frontend UI**: Open http://localhost:8000/ for the interactive web interface
- **API Docs**: Open http://localhost:8000/docs for the Swagger UI

## API Documentation

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Register a new user |
| POST | `/api/v1/auth/login` | Login, returns JWT tokens |
| POST | `/api/v1/auth/refresh` | Refresh access token |
| GET | `/api/v1/auth/me` | Get current user profile |

### Videos

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/videos/` | Submit a video URL for processing |
| GET | `/api/v1/videos/` | List all your videos (paginated) |
| GET | `/api/v1/videos/{id}` | Get video details |
| GET | `/api/v1/videos/{id}/status` | Check processing status |
| DELETE | `/api/v1/videos/{id}` | Delete a video |

### Chat / Q&A

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/chat/{video_id}/query` | Ask a question about a video |
| GET | `/api/v1/chat/{video_id}/history` | Get chat history |
| DELETE | `/api/v1/chat/{video_id}/history` | Clear chat history |

### Example Usage

#### Register & Login
```bash
# Register
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "securepass123", "full_name": "John Doe"}'

# Login
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "securepass123"}'
# Response: {"access_token": "eyJ...", "refresh_token": "eyJ...", "token_type": "bearer"}
```

#### Submit a Video
```bash
curl -X POST http://localhost:8000/api/v1/videos/ \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.youtube.com/watch?v=VIDEO_ID"}'
```

#### Ask a Question
```bash
curl -X POST http://localhost:8000/api/v1/chat/<video_id>/query \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the main topic discussed in this video?"}'
```

## Design Decisions

### 1. RAG (Retrieval-Augmented Generation) over Full-Context
Rather than sending the entire transcript to GPT (which would hit token limits for long videos), we use RAG:
- Chunk the transcript into ~500 token segments with overlap
- Generate embeddings for each chunk
- At query time, retrieve only the most relevant chunks via semantic search
- Send those chunks as context to GPT

This is both **scalable** (handles videos of any length) and **cost-effective** (fewer tokens per query).

### 2. Celery for Background Processing (with Thread Fallback)
Video transcription can take several minutes. Using Celery with Redis as the message broker ensures:
- The API remains responsive (returns immediately with status "pending")
- Failed tasks can be retried automatically (up to 3 retries)
- Multiple videos can be processed concurrently by multiple workers

For local development (especially on Windows where Celery has compatibility issues), a thread-based fallback processes videos in background threads within the FastAPI process. Controlled via the `USE_CELERY` environment variable.

### 3. YouTube Transcript API + Whisper Fallback
- For YouTube videos with existing subtitles, we use `youtube-transcript-api` (fast, no cost)
- For videos without subtitles or hosted MP4s, we fall back to OpenAI Whisper API
- This dual approach balances speed and coverage

### 4. ChromaDB as Embedded Vector Store
- Runs in-process, no additional infrastructure needed
- Persists to disk for durability
- Good performance for the expected scale of this project
- Easy to migrate to a managed solution (Pinecone, Weaviate) if needed

### 5. JWT Authentication
- Stateless authentication suitable for API-first design
- Access tokens (30min) + refresh tokens (7 days) for security and UX balance
- Protected routes via FastAPI dependency injection

## Running Tests

```bash
pytest tests/ -v
```

## Project Structure

```
VideoGPT/
├── app/
│   ├── main.py              # FastAPI app entry point
│   ├── config.py            # Environment configuration
│   ├── database.py          # PostgreSQL connection
│   ├── models/              # SQLAlchemy ORM models
│   ├── schemas/             # Pydantic request/response schemas
│   ├── routers/             # API route handlers
│   ├── services/            # Business logic
│   │   ├── auth_service.py  # JWT & password management
│   │   ├── transcript.py    # Transcript extraction
│   │   ├── vector_store.py  # ChromaDB operations
│   │   └── llm_service.py   # OpenAI GPT Q&A
│   ├── workers/             # Celery background tasks
│   └── utils/               # Dependencies & helpers
├── static/
│   └── index.html           # Single-page frontend application
├── alembic/                 # Database migrations
├── tests/                   # Test suite
├── docker-compose.yml       # PostgreSQL + Redis
├── requirements.txt         # Python dependencies
└── .env.example             # Environment template
```

## License

This project is developed as a capstone project for the AirTribe Backend Engineering Launchpad.
