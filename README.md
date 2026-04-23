# User-Scoped RAG Demo

Standalone demo backend for a website chatbot with strict per-user retrieval boundaries.

## Stack

- FastAPI
- Qdrant
- SQLite
- OpenAI API

## What This Demo Proves

- User data is indexed with an explicit `user_id`
- Retrieval is always filtered by `user_id`
- Sessions are tied to a single user
- Chat answers are grounded in retrieved context and optional controlled tools

## Local Setup

1. Copy `.env.example` to `.env`
2. Add your `OPENAI_API_KEY`
3. Start Qdrant:

```bash
docker compose up -d
```

4. Create a virtual environment and install dependencies:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

5. Start the API:

```bash
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`.

## Main Endpoints

- `GET /api/health`
- `POST /api/seed-demo-data`
- `GET /api/users`
- `POST /api/ingest/text`
- `POST /api/chat`
- `GET /api/sessions/{session_id}?user_id=...`
- `GET /api/debug/search?user_id=...&query=...`

## Example Flow

Seed demo data:

```bash
curl -X POST http://localhost:8000/api/seed-demo-data
```

List demo users:

```bash
curl http://localhost:8000/api/users
```

Ingest custom text:

```bash
curl -X POST http://localhost:8000/api/ingest/text ^
  -H "Content-Type: application/json" ^
  -d "{\"user_id\":\"USER_ID\",\"title\":\"Custom Note\",\"content\":\"Alice wants analytics exports every Monday.\",\"source\":\"manual\"}"
```

Chat:

```bash
curl -X POST http://localhost:8000/api/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"user_id\":\"USER_ID\",\"message\":\"What do you know about my account priorities?\",\"debug\":true}"
```

## Design Notes

- Qdrant stores only chunk vectors and chunk payloads.
- SQLite stores users, documents, sessions, chat messages, and demo tool data.
- The vector store is wrapped in a single user-scoped gateway so the rest of the app does not perform raw unfiltered searches.
- Tooling is intentionally limited to:
  - `get_user_profile`
  - `get_recent_user_activity`

## Next Good Improvements

- add file upload parsing for PDF/Markdown
- add async background ingestion
- add better tool routing
- add reranking
- replace SQLite with PostgreSQL when integrating into the main app
