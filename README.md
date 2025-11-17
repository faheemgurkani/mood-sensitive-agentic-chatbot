# Mood-Sensitive Chatbot

An emotion-aware AI chatbot that adapts its responses based on detected user emotions. Built with FastAPI, Next.js, Groq LLM, and (off the shelf) HuggingFace transformers.

## Features

- **Real-time emotion detection** using DistilBERT (GoEmotions dataset)
- **Adaptive responses** that adjust tone based on detected emotions
- **WebSocket streaming** for real-time chat responses
- **Session management** with 3-chat limit per user (right now, the system has been tested with only one user, but the logic to scale minimalistically is there)
- **RAG-enhanced context** using Pinecone vector store
- **SNP cognitive reasoning layer** (6D affective embedding for conflict, morality, and safety alignment)
- **Safety moderation** with OpenAI moderation API + SNP post-response safety gate
- **Dark-themed UI** with pitch-black and white design

## Prerequisites

- Python 3.11+
- Node.js 18+
- PostgreSQL 14+ (or Supabase)
- API Keys:
  - Groq API key ([Get free key](https://console.groq.com/keys))
  - OpenAI API key ([Get key](https://platform.openai.com/api-keys))
  - Pinecone API key ([Get key](https://www.pinecone.io/))

## Quick Start

### 1. Clone and Setup

```bash
# Make start script executable
chmod +x start.py

# Run setup and start
python3 start.py
```

### 2. Configure Environment

Edit `.env` in the project root:

```env
# Required API Keys
GROQ_API_KEY=gsk_your_groq_key_here
OPENAI_API_KEY=sk_your_openai_key_here
PINECONE_API_KEY=your_pinecone_key_here
PINECONE_INDEX_NAME=agentic-chatbot-knowledge
HF_API_KEY=hf_your_huggingface_key   # Used if you flip SNP API mode

# Database (PostgreSQL or Supabase)
DATABASE_URL=postgresql://user:password@localhost:5432/chatbot_db
# Or for Supabase:
# DATABASE_URL=postgresql://postgres:password@db.xxxxx.supabase.co:5432/postgres

# Optional: Supabase (if using Supabase client library)
SUPABASE_URL=https://xxxxx.supabase.co
SUPABASE_KEY=your_supabase_key

# LLM Configuration
LLM_MODEL=llama-3.1-8b-instant
LLM_TEMPERATURE_DEFAULT=0.7
LLM_MAX_TOKENS=512

# Frontend URLs
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_WS_URL=ws://localhost:8000

# SNP Universal Embedding (defaults shown)
ENABLE_SNP_ANALYSIS=true
SNP_USE_LOCAL=true
SNP_MODEL_DIR=backend/snp-universal-embedding
SNP_MODEL_ID=366dEgrees/SNP-Universal-Embedding
SNP_API_URL=https://router.huggingface.co/hf-inference/models/366dEgrees/SNP-Universal-Embedding
```

### 3. Create Pinecone Index

1. Go to [Pinecone Console](https://app.pinecone.io/)
2. Create an index named `agentic-chatbot-knowledge`
3. Use `1536` dimensions (for `text-embedding-3-small`)
4. Use `cosine` similarity metric

### 4. Download the SNP Universal Embedding (local mode)

The project keeps the SNP model outside of git history, so clone it locally:

```bash
cd backend
git lfs install
git clone https://huggingface.co/366dEgrees/SNP-Universal-Embedding snp-universal-embedding
```

> 📦 The repo is ~1 GB when weights are pulled. The `.gitignore` excludes this directory so it never hits the remote origin.

### 5. Verify the SNP setup

Run the provided smoke test before starting servers:

```bash
cd backend
python scripts/test_snp_api.py --mode local
```

You should see actual 6D cognitive values (not fallbacks) and `✓ All tests passed!`.

### 6. Start Application

```bash
python3 start.py
```

Access at: **http://localhost:3000**

## Project Structure

```
agentic-chatbot/
├── .env                    # Environment variables
├── start.py                # Startup script (runs backend + frontend)
│
├── backend/                # FastAPI backend
│   ├── main.py            # FastAPI app + WebSocket endpoints
│   ├── config/
│   │   ├── settings.py    # Configuration from .env
│   │   └── prompts.py     # Prompt templates
│   ├── models/
│   │   ├── database.py    # SQLAlchemy models
│   │   └── schemas.py     # Pydantic schemas
│   ├── services/
│   │   ├── emotion_service.py      # Emotion detection (DistilBERT)
│   │   ├── emotion_client.py       # Emotion classification client
│   │   ├── llm_service.py           # Groq LLM integration
│   │   ├── moderation_service.py    # OpenAI moderation
│   │   ├── rag_service.py           # RAG retrieval
│   │   ├── vectorstore_service.py   # Pinecone integration
│   │   ├── session_service.py       # Session management (3-chat limit)
│   │   ├── policy_guard.py         # PII detection & filtering
│   │   ├── memory_service.py       # LangGraph memory management
│   │   ├── logging_service.py      # Audit logging
│   │   └── db_connection.py        # Database connection utilities
│   ├── workflows/
│   │   └── langgraph_workflow.py    # 8-step processing pipeline + SNP checks
│   └── snp-universal-embedding/     # Local clone of SNP model (ignored in git)
│
└── frontend/               # Next.js frontend
    └── src/
        ├── app/
        │   └── page.tsx            # Main page with session management
        ├── components/
        │   ├── ChatWindow.tsx      # Main chat interface
        │   ├── SessionManager.tsx  # Chat history sidebar
        │   ├── Message.tsx         # Message display
        │   ├── MessageInput.tsx    # Text input
        │   ├── StatusBox.tsx       # Connection status
        │   ├── ContextUsageIndicator.tsx  # Token usage circle
        │   ├── ContextUsageBox.tsx  # Token usage details popover
        │   ├── ModelSelector.tsx   # Groq model selector dropdown
        │   └── ToneIndicator.tsx   # Emotion display badge
        └── hooks/
            └── useChatSocket.ts    # WebSocket hook
```

## Architecture

### Processing Pipeline

1. **Preprocess** - Clean and normalize user input
2. **Emotion Classification** - Detect emotion using DistilBERT (28 labels)
3. **SNP Cognitive Space Analysis** - Convert user text into a 6D reasoning vector (Mirror → Prism → Projection)
4. **Moderation** - Safety checks (rule-based + OpenAI moderation API)
5. **RAG Retrieval** - Search Pinecone for relevant context
6. **Tone Mapping** - Map emotion to response tone
7. **LLM Generation** - Stream response from Groq
8. **SNP Response Safety Check** - Compare assistant reply vs. user intent for dissonance
9. **Postprocess & Persist** - Apply safety filters and store state in PostgreSQL

### Tech Stack

**Backend:**

- FastAPI (async web framework)
- Groq (LLM - llama-3.1-8b-instant)
- HuggingFace Transformers (emotion detection)
- SNP Universal Embedding (SentenceTransformer + custom `CustomSNPModel`)
- OpenAI (embeddings + moderation)
- SQLAlchemy + PostgreSQL (data storage)
- Pinecone (vector store)

### SNP Universal Embedding

The `snp_service.py` and `snp_client.py` modules provide two capabilities:

- **Input understanding (Step 2.5):** Maps user text into six interpretable cognitive dimensions:
  - Affective Polarity, Cognitive Dissonance, Moral Alignment, Temporal Reflection, Causal Intention, Self-Projection
- **Response safety checks (Step 7.5):** Re-run SNP on the generated reply to detect emotional mismatch or potential harm before streaming the final answer.

Implementation details:

- Local mode loads `backend/snp-universal-embedding` using the custom `CustomSNPModel` class, tokenizer, and configuration shipped with the repo.
- The loader verifies Git LFS pointers and surfaces actionable warnings if weights are missing (`git lfs pull`).
- Results are persisted on each conversation row (`snp_reasoning_score`, `snp_cognitive_vector`, and named columns per dimension) and streamed to the frontend metadata dropdown.
- Setting `SNP_USE_LOCAL=false` automatically swaps to the hosted Hugging Face Inference route via the same client wrapper.

Front-end integration:

- `MessageMetadata` shows reasoning score, each dimension, and the post-response safety verdict inside an expandable dropdown.
- The dropdown defaults to expanded for visibility, ensuring users see the interpretability metadata on every message.

**Frontend:**

- Next.js 14 (App Router)
- TypeScript
- TailwindCSS
- WebSocket (real-time streaming)

## Key Components

### Backend Services

**Emotion Service** (`emotion_service.py`)

- Uses `joeddav/distilbert-base-uncased-go-emotions-student`
- Returns top emotion + confidence score
- Preloaded at startup for fast inference

**Session Service** (`session_service.py`)

- Enforces 3 active chats per user limit
- Manages session lifecycle (create, update, delete)
- Hard deletes sessions and all associated data
- Isolates chat contexts per session

**RAG Service** (`rag_service.py`)

- Generates embeddings using OpenAI
- Searches Pinecone with session filtering
- Returns top-K relevant context

**LLM Service** (`llm_service.py`)

- Streams responses from Groq
- Adjusts temperature based on emotion
- Includes RAG context in prompts

**Memory Service** (`memory_service.py`)

- Manages LangGraph conversation memory
- Stores session state in `.state/memory/`
- Clears memory on session deletion

**Logging Service** (`logging_service.py`)

- Audit logging for all conversations
- Tracks moderation flags and redactions
- Provides query interface for logs

**Policy Guard** (`policy_guard.py`)

- Detects and redacts PII (emails, phone numbers, etc.)
- Applies content filtering rules
- Logs redaction events

### Frontend Components

**ChatWindow** - Main chat interface with:

- WebSocket connection management
- Real-time message streaming
- Token usage tracking (input, output, reasoning)
- Session limit notifications
- Model selection dropdown
- Context usage indicator (circular progress)
- Hamburger menu for chat history

**SessionManager** - Sidebar for:

- Viewing all active chats (max 3)
- Creating new chats
- Deleting old chats
- Switching between chats
- Live timestamp updates ("Just now", "5m ago", etc.)
- Active session indicator
- Message count per session

**StatusBox** - Displays:

- WebSocket connection status (green/red WiFi icon)
- Pinecone connection status
- Supabase/PostgreSQL status
- Auto-refreshes every 10 seconds

**ContextUsageIndicator** - Circular progress badge showing:

- Token usage percentage
- Click to open detailed popover

**ContextUsageBox** - Detailed token usage popover:

- Input tokens
- Output tokens
- Reasoning tokens
- Total tokens
- Usage percentage

**ModelSelector** - Dropdown for:

- Selecting Groq models
- Current model: Llama 3.1 8B Instant
- Option: Llama 3.3 70B Versatile

**ToneIndicator** - Emotion display badge:

- Shows detected emotion with icon
- Confidence score
- Color-coded by emotion type

## API Endpoints

### WebSocket

**`WS /v1/chat/ws?session_id={id}&user_id={id}`**

Real-time bidirectional communication for chat streaming.

**Client sends:**

```json
{
  "type": "message",
  "text": "Hello, how are you?",
  "session_id": "session-uuid",
  "user_id": "user-uuid"
}
```

**Server streams:**

```json
{"type": "system", "data": {"message": "Connected successfully"}}
{"type": "token", "data": {"token": "I"}}
{"type": "token", "data": {"token": " 'm"}}
{"type": "metadata", "data": {"emotion": "joy", "confidence": 0.85}}
{"type": "token_usage", "data": {"input": 50, "output": 25, "reasoning": 10}}
{"type": "complete", "data": {"message_id": "uuid", "full_text": "I'm doing well, thank you!"}}
```

**Message types:**

- `system` - System messages (connection confirmations)
- `token` - Streaming token chunks
- `metadata` - Emotion detection results
- `token_usage` - Token consumption updates
- `complete` - Final message with full text
- `error` - Error messages
- `session_limit` - Session limit reached

### REST Endpoints

**`GET /`**

Root endpoint - basic service info.

**Response:**

```json
{
  "service": "Mood-Sensitive Chatbot",
  "status": "running",
  "version": "1.0.0"
}
```

---

**`GET /health`**

Detailed health check with service status.

**Response:**

```json
{
  "status": "healthy",
  "timestamp": "2025-11-14T10:00:00.000000",
  "startup_cleanup_complete": true,
  "services": {
    "database": "connected",
    "emotion_model": "loaded",
    "vectorstore": "ready",
    "groq_llm": "ready",
    "openai_api": "ready"
  },
  "active_websockets": 2
}
```

---

**`POST /v1/chat/send`**

Send a chat message (acknowledgment endpoint - actual streaming via WebSocket).

**Request:**

```json
{
  "session_id": "session-uuid",
  "user_id": "user-uuid",
  "text": "Hello",
  "memory_mode": "buffer"
}
```

**Response:**

```json
{
  "message_id": "uuid",
  "session_id": "session-uuid",
  "status": "processing"
}
```

---

**`GET /v1/sessions/list?user_id={id}`**

List all active sessions for a user.

**Response:**

```json
{
  "sessions": [
    {
      "session_id": "session-uuid",
      "created_at": "2025-11-14T10:00:00.000000",
      "last_activity": "2025-11-14T10:05:00.000000",
      "message_count": 5,
      "preview": "Hello, how are you?"
    }
  ],
  "count": 1,
  "max_allowed": 3
}
```

---

**`GET /v1/sessions/check-limit?user_id={id}`**

Check if user can create a new session.

**Response:**

```json
{
  "can_create": true,
  "error_message": null,
  "current_count": 2,
  "max_allowed": 3
}
```

---

**`GET /v1/sessions/{session_id}/history?limit={limit}`**

Get conversation history for a session.

**Query Parameters:**

- `limit` (optional): Number of messages to return (default: 50)

**Response:**

```json
{
  "session_id": "session-uuid",
  "messages": [
    {
      "id": "msg-uuid",
      "session_id": "session-uuid",
      "sender": "user",
      "text": "Hello",
      "timestamp": "2025-11-14T10:00:00.000000",
      "metadata": {
        "emotion": {
          "top": "joy",
          "confidence": 0.85,
          "probs": { "joy": 0.85, "neutral": 0.1 }
        }
      }
    }
  ],
  "emotion_summary": {
    "joy": 3,
    "neutral": 2
  }
}
```

---

**`GET /v1/sessions/{session_id}/emotions`**

Get emotion history for a session.

**Response:**

```json
{
  "session_id": "session-uuid",
  "emotions": [
    {
      "emotion": "joy",
      "confidence": 0.85,
      "timestamp": "2025-11-14T10:00:00.000000"
    }
  ]
}
```

---

**`DELETE /v1/sessions/{session_id}?user_id={id}`**

Delete a session and all associated data (hard delete).

**Response:**

```json
{
  "success": true,
  "message": "Session deleted successfully"
}
```

**Note:** This performs a hard delete, removing:

- Session metadata
- All conversations
- Emotion history
- Audit logs
- Redaction logs
- Pinecone vectors
- Memory files

## Configuration

### Environment Variables

| Variable                   | Description                            | Default                                     |
| -------------------------- | -------------------------------------- | ------------------------------------------- |
| `GROQ_API_KEY`             | Groq API key (required)                | -                                           |
| `OPENAI_API_KEY`           | OpenAI API key (required)              | -                                           |
| `PINECONE_API_KEY`         | Pinecone API key (required)            | -                                           |
| `PINECONE_INDEX_NAME`      | Pinecone index name                    | `agentic-chatbot-knowledge`                 |
| `DATABASE_URL`             | PostgreSQL connection string           | -                                           |
| `LLM_MODEL`                | Groq model name                        | `llama-3.1-8b-instant`                      |
| `LLM_MAX_TOKENS`           | Max tokens per response                | `512`                                       |
| `RAG_TOP_K`                | Number of context chunks               | `4`                                         |
| `MAX_CONVERSATION_HISTORY` | Messages in context                    | `10`                                        |
| `ENABLE_SNP_ANALYSIS`      | Toggle SNP reasoning layer             | `true`                                      |
| `SNP_USE_LOCAL`            | Use local model vs. Hugging Face API   | `true`                                      |
| `SNP_MODEL_DIR`            | Path to local SNP repo                 | `backend/snp-universal-embedding`           |
| `SNP_MODEL_ID`             | Hugging Face repo slug                 | `366dEgrees/SNP-Universal-Embedding`        |
| `SNP_API_URL`              | HF inference router endpoint           | `https://router.huggingface.co/.../SNP-...` |
| `HF_API_KEY`               | Hugging Face token (API mode fallback) | -                                           |

## Database Schema

### `conversations`

Stores all chat messages with metadata:

- `id`, `session_id`, `sender`, `text`, `timestamp`
- `emotion_top`, `emotion_confidence`, `emotion_probs`
- `moderation_flagged`, `moderation_sensitive`
- `tone_used`, `retrieved_context`, `processing_time_ms`

### `session_metadata`

Tracks active sessions:

- `session_id`, `user_identifier`
- `created_at`, `last_activity`, `message_count`
- `is_active`

### `emotion_history`

Emotion timeline per session:

- `session_id`, `message_id`, `emotion`, `confidence`, `timestamp`

## Troubleshooting

### Backend won't start

- Check `.env` file exists and has all required keys
- Verify PostgreSQL/Supabase connection string is correct
- Check logs in terminal output (or `backend.log` if redirected)
- Ensure Python 3.11+ is installed: `python3 --version`
- Verify virtual environment is activated: `source backend/venv/bin/activate`

### WebSocket connection fails

- Ensure backend is running on port 8000
- Check `NEXT_PUBLIC_WS_URL` in frontend `.env.local`
- Verify CORS settings in `backend/main.py`

### Emotion model fails to load

- First run downloads model (~500MB) - wait for completion
- Check internet connection
- Model is cached in `~/.cache/huggingface/`

### Pinecone errors

- Verify index exists in Pinecone console
- Check `PINECONE_API_KEY` and `PINECONE_INDEX_NAME`
- Ensure index has 1536 dimensions

### SNP model fails to load

- Ensure the repo exists at `backend/snp-universal-embedding`
- Run `git lfs pull` inside that directory so `pytorch_model.bin` is the full checkpoint, not a pointer
- Re-run `python backend/scripts/test_snp_api.py --mode local` to confirm embeddings produce real values (reasoning score > 0)

### Session limit reached

- Maximum 3 active chats per user
- Delete old chats via SessionManager sidebar
- Or use API: `DELETE /v1/sessions/{id}?user_id={id}`

## Development

### Run Backend Only

```bash
cd backend
source venv/bin/activate
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Run Frontend Only

```bash
cd frontend
npm run dev
```

### Access Points

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

## License

MIT License
