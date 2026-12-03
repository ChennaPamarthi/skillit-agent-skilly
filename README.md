# Skillit Intelligent RAG Chatbot (ordered LLM fallback)

This local Django app calls configured chat models in priority order, starting with Groq. A document retriever is not another LLM. Public chat searches all ready, admin-managed brochures and answers from the retrieved source excerpts; when the brochures do not support an answer, it says it could not find the information.

## How the pieces connect

1. `manage.py` runs Django; `config/settings.py` configures SQLite, uploads, the LLM provider endpoints/timeouts, and local vector storage.
2. The public page (`/`) contains chat only. Staff manage source brochures and run evaluations through the protected admin portal (`/admin/documents/` and `/admin/evaluation/`).
3. `services/document_indexer.py` connects extraction → cleaning → chunking → embeddings → ChromaDB.
4. `services/retriever.py` embeds the question, finds similar chunks, and converts cosine distance to a similarity score (`1 - distance`).
5. `services/query_router.py` decides whether the result should use document context, go directly to an LLM, report missing document information, or ask for clarification.
6. `services/prompt_builder.py` assembles safe, clear prompts. It labels document excerpts as untrusted text and provides filename/page citations.
7. `services/rag_pipeline.py` connects routing, prompts, bounded chat history, LLM calls, and message storage.
8. `services/llm_manager.py` calls the ordered providers from `.env`, applies per-provider cooldowns, and retries the priority provider on later requests after its cooldown. API keys stay server-side.
9. `templates/chatbot/` and `static/` make the responsive chat and staff admin interfaces with Bootstrap and vanilla JavaScript.

When a visitor opens the chat, they first enter their first name, email, and phone number. The details are saved with the conversation and sent server-side to the configured Zapier Catch Hook (`ZAPIER_LEAD_WEBHOOK_URL`). Set this variable in the deployment environment; do not put the hook URL in browser code. The webhook receives `first_name`, `email`, `phone`, `source`, and a stable `lead_id` (the conversation UUID). Configure the Zap to use `lead_id` to avoid duplicate CRM records if a delivery needs to be retried.

For Vercel, set `ZAPIER_LEAD_WEBHOOK_URL` and a persistent PostgreSQL `DATABASE_URL` in the project environment, then apply Django migrations against that database. The app uses local SQLite when `DATABASE_URL` is empty, which is suitable for local development but not persistent Vercel storage. The document index currently uses local Chroma files, so Vercel deployment of the full RAG app also needs persistent or external vector storage.

## What chunk overlap means

With the default chunk size of 500 and overlap of 100, each text chunk holds about 500 whitespace-separated words, and the next chunk repeats up to about 100 words from the previous one. The repeated words help preserve context when a sentence falls on a chunk boundary. This is a readable word-count approximation; a model tokenizer may count tokens differently.

## Setup and run (Windows CMD)

```bat
cd /d C:\Users\Lenovo\OneDrive\Desktop\skillit\chatbot
py -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env copy .env.example .env
python manage.py migrate
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. Stop with `Ctrl+C`; exit the environment with `deactivate`. Open this project in VS Code by running `code .` from the project folder.

## First use

1. Create an administrator with `python manage.py createsuperuser`.
2. Sign in at `/admin/`, then open **Chatbot → Conversations** to review visitor contact details and read-only chat transcripts. The public chat has no transcript history or document upload controls.
3. Open `/admin/documents/` to add files or sync a publicly shared Google Drive folder.
4. Choose **Process / index** for each added brochure. The first index run downloads Sentence Transformers `all-MiniLM-L6-v2` and may take a few minutes on CPU.
5. Public chat automatically searches all indexed, ready brochures and answers from the retrieved source excerpts. If the brochures do not contain an answer, it says it could not find the information.
6. Run an evaluation from `/admin/evaluation/`; the admin action starts MLflow automatically if it is not already running. For command-line evaluations, start MLflow manually with `mlflow_eval\\start_mlflow.bat` first.

PDF pages are numbered from the PDF. TXT page numbers use form-feed boundaries. `python-docx` cannot recover Word's rendered page layout, so DOCX citations use page 1.

## Ordered LLM providers

The `.env` file uses numbered triples: `LLM_PROVIDER_n`, `LLM_MODEL_n`, and `LLM_API_KEY_n`. The app tries complete slots from 1 through 6, skipping blank or placeholder entries. The current project order is Groq, Google Gemini, OpenRouter, Z.ai, Cohere, then NVIDIA. Use `LLM_BASE_URL_n` only when your provider account requires a non-default endpoint.

When a provider returns a rate limit, the app reads common reset headers and otherwise waits 60 seconds before trying that provider again. Temporary network/server errors get a shorter cooldown. Other provider errors are skipped temporarily so another configured model can answer. New requests always check the list from the top, so Groq regains priority after its cooldown. If every provider is cooling down, the chatbot returns a brief retry message instead of waiting inside the web request.

For latency, provider SDK automatic retries are disabled, each attempt times out after 10 seconds by default, and a single user request spends at most 35 seconds trying the chain. These values can be changed with `LLM_REQUEST_TIMEOUT_SECONDS`, `LLM_TOTAL_TIMEOUT_SECONDS`, `LLM_RATE_LIMIT_COOLDOWN_SECONDS`, `LLM_TRANSIENT_COOLDOWN_SECONDS`, and `LLM_CONFIG_COOLDOWN_SECONDS`. Cooldown state is held in the running Django process; restarting it clears that temporary state.

Keep `.env` private; `.gitignore` excludes it. Do not paste key values into chat, source code, logs, or Git. `GROQ_MODEL` and `GROQ_API_KEY` remain supported only for older single-Groq `.env` configurations where no ordered slots are configured.

## Checks

```bat
python manage.py check
python manage.py test chatbot
```

## Local-use scope

The app is for local single-user development and has no login or per-user document isolation. Avoid exposing it publicly as-is. Uploaded files and SQLite data live in this project; persistent vector data is stored in `vector_db/`.



