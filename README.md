# Local-First SQLite AI Explorer

This Django application lets you upload SQLite databases, automatically index them, and ask natural-language questions powered by Gemini Flash. All data stays local: the service stores embeddings on disk and executes SQL within sandboxed SQLite connections.

## Prerequisites

- Python 3.11+
- Google Gemini API key (Flash 2.5)
- Windows PowerShell (commands below), though any shell works with minor tweaks.

## Setup

1. **Create & activate the virtualenv (if not already active):**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Environment variables:** The project uses `.env`. Ensure it contains:
   ```env
   GEMINI_API_KEY=your_key
   GEMINI_MODEL_NAME=models/gemini-2.5-flash
   EMBEDDING_MODEL_NAME=sentence-transformers/all-MiniLM-L6-v2
   ```

4. **Apply migrations:**
   ```powershell
   python localdbai\manage.py migrate
   ```

5. **Run the server:**
   ```powershell
   python localdbai\manage.py runserver
   ```

## Using the App

1. Navigate to `http://127.0.0.1:8000/`.
2. Drag-and-drop one or more `.db/.sqlite` files onto the upload area.
3. Once indexing completes, select a datastore and ask questions, for example:
   - "How many tables does this database have?"
   - "Show the first 5 rows from table orders."
   - "Transfer active users from DB A to DB B."
4. View the generated plan and results, including transfer summaries.

### API Endpoints

- `POST /api/datastores/upload/` — multipart upload (supports multiple files)
- `GET /api/datastores/` — list indexed databases and metadata
- `GET /api/datastores/<uuid:id>/` — retrieve datastore details
- `POST /api/datastores/<uuid:id>/query/` — run NL query
  ```json
  {
    "question": "Show first 5 rows from customers",
    "related_datastores": ["optional-other-datastore-id"]
  }
  ```

## Architecture

- `ingest/services/storage.py` — streamed file writes, checksum utilities
- `ingest/services/sqlite_inspector.py` — schema introspection and safe sampling
- `ingest/services/embedding_manager.py` — ChromaDB + SentenceTransformers integration
- `ingest/services/llm_client.py` — Gemini Flash plan generator
- `ingest/services/operations.py` — orchestration of indexing, embeddings, LLM plans, and sandboxed SQL execution
- `templates/ingest/index.html` — drag-and-drop UI with fetch-based updates

## Safety Notes

- Uploads are saved under `media/databases/`; embeddings live in `storage/chroma`.
- SQL execution is validated to block dangerous statements (`ATTACH`, `PRAGMA`, etc.).
- Cross-database transfers happen via Python-level row copying—no database attachments.
- Operation logs capture prompts, plans, and outcomes for traceability.

## Next Steps

- Add authentication/rate-limiting for multi-user setups.
- Schedule background tasks for heavy operations (Celery/Django Q).
- Expand tests around LLM planning and sandbox guardrails.
- Enhance frontend with data-table rendering and pagination.

