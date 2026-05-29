# Social Media RAG Chatbot

A full-stack application that allows users to paste YouTube and Instagram Reel URLs, ingests transcripts and metadata, stores embeddings in a vector database, and provides a streaming RAG chat interface with memory and citations.

## Architecture Decisions

### Why BGE-M3 over OpenAI embeddings?
- **Cost**: $0 vs ~$0.13/1M tokens
- **Quality**: Near-parity on retrieval benchmarks (MTEB leaderboard)
- **Privacy**: Local execution keeps data on-premise
- **Latency**: No network calls for embedding generation

### Why Qdrant over Pinecone?
- **No vector count cap**: Unlimited vectors in self-hosted mode
- **No cold starts**: Always ready, no warm-up delays
- **Docker for dev**: Easy local development setup
- **Managed cloud option**: Qdrant Cloud available for production

### Why GPT-4o-mini over GPT-4o?
- **25x cheaper**: $0.15 vs $3.50 per 1M input tokens
- **RAG context does heavy lifting**: Retrieval provides most relevant information
- **Sufficient for Q&A**: GPT-4o-mini performs well on reasoning tasks with good context

### Why LangGraph over plain LangChain?
- **Stateful graph**: Explicit state management across nodes
- **Multi-node memory**: Cleaner memory handling in conversational flows
- **Streaming support**: Built-in streaming capabilities
- **Visual debugging**: Graph visualization for complex workflows

### Why yt-dlp + Whisper over youtube-transcript-api?
- **Works for Instagram too**: Single solution for multiple platforms
- **Timestamps**: Whisper provides word-level timestamps
- **Reliability**: yt-dlp handles various video formats and regions
- **Audio processing**: Can extract and process audio for better transcription

## Setup Instructions

### 1. Start Qdrant Vector Database
```bash
docker-compose up -d
```

### 2. Set up Backend
```bash
cd backend
python -m venv venv
venv\Scripts\activate  # On Windows
pip install -r requirements.txt
```

Create `.env` file from `.env.example`:
```bash
copy .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

### 3. Set up Frontend
```bash
cd frontend
npm install
```

### 4. Run the Application
```bash
# Terminal 1: Backend
cd backend
uvicorn main:app --reload --port 8000

# Terminal 2: Frontend
cd frontend
npm run dev
```

### 5. Access the Application
- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API Documentation: http://localhost:8000/docs

## Cost Analysis at Scale

### Per Creator Analysis:
- **Whisper transcription**: ~$0.003 (3 min audio at $0.006/min)
- **Embeddings**: $0 (local BGE-M3)
- **GPT-4o-mini**: ~$0.008 (5 turns avg, 500 tokens each)
- **Total per creator**: ~$0.011

### Scale Projections:
- **100 creators/day**: ~$1.10/day
- **1000 creators/day**: ~$11/day
- **10,000 creators/day**: ~$110/day

### Bottleneck at Scale:
- **Whisper CPU time**: Transcription is CPU-intensive
- **Solution**: Swap to AssemblyAI async API ($0.37/hr audio) or batch processing

## What Breaks at 10k Users and How to Fix It

### 1. Ingest Processing Bottleneck
- **Problem**: Synchronous ingest blocks API
- **Fix**: Add Celery + Redis for async job queue

### 2. Vector Database Performance
- **Problem**: Local Qdrant can't handle high QPS
- **Fix**: Switch to Qdrant Cloud (managed) with auto-scaling

### 3. Session Memory Management
- **Problem**: In-process dict doesn't scale across workers
- **Fix**: Use Redis for distributed session storage

### 4. API Rate Limiting
- **Problem**: No protection against abuse
- **Fix**: Implement rate limiting with FastAPI-Limiter

### 5. Database Connections
- **Problem**: Qdrant connection pool exhaustion
- **Fix**: Implement connection pooling and health checks

## Trade-offs Made

### 1. instaloader Limitations
- **Trade-off**: May require login for private accounts
- **Mitigation**: Fallback to mock metadata with clear labeling

### 2. Whisper Model Size
- **Trade-off**: "base" model trades speed for accuracy
- **Mitigation**: Can swap to "small" or "medium" for better quality

### 3. No Authentication
- **Trade-off**: Endpoints are open for development
- **Mitigation**: Add JWT authentication for production

### 4. Local Embeddings
- **Trade-off**: Slower initial model load vs API calls
- **Mitigation**: Model is loaded once and cached in memory

### 5. Memory Storage
- **Trade-off**: In-memory session storage doesn't persist
- **Mitigation**: Session cleared on server restart, suitable for MVP

## API Endpoints

### POST /ingest
- **Description**: Ingest YouTube and Instagram videos
- **Request Body**: `{ "youtube_url": "...", "instagram_url": "..." }`
- **Response**: Video metadata and ingestion status

### GET /chat/stream
- **Description**: Stream chat responses with SSE
- **Query Params**: `session_id`, `question`, `video_meta_a`, `video_meta_b`
- **Response**: Server-Sent Events stream

### DELETE /session/{session_id}
- **Description**: Clear conversation memory for session

### GET /health
- **Description**: Health check endpoint

## Development

### Running Tests
```bash
cd backend
pytest
```

### Code Formatting
```bash
black .
isort .
```

### Linting
```bash
flake8
mypy .
```

## Deployment

### Docker Deployment
```bash
docker build -t rag-chatbot .
docker run -p 8000:8000 rag-chatbot
```

### Kubernetes (Production)
```yaml
# See kubernetes/ directory for manifests
```

## License
MIT