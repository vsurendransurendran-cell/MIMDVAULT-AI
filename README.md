# MINDVAULT AI — Universal AI Memory Platform

**Your Knowledge. One Intelligent Brain.** Capture it. Connect it. Recall it.

MINDVAULT AI is a personal and collaborative knowledge workspace. It combines notes, document ingestion, workspace-scoped retrieval, AI question answering with source references, and tag-based knowledge connections.

> Project status: this repository contains an integrated implementation of the core product flows. It has not been run end-to-end in the target user's Windows environment, security-audited, load-tested, or deployed. Treat it as a development build until the checks in this README are completed.

## Technology stack

- Frontend: React 18 + Vite + Lucide icons
- API: Python 3.11 + FastAPI
- Database: PostgreSQL 16 + pgvector
- LLM: Qwen2.5 7B Instruct served locally by Ollama (`qwen2.5:7b`)
- Embeddings: Sentence Transformers `all-MiniLM-L6-v2` (384 dimensions)
- Document extraction: PyMuPDF (PDF), python-docx (DOCX), native text decoding (TXT/MD/CSV)
- Authentication: JWT sessions + Argon2 password hashing

The LLM and embedding model are open-weight/open-source software and can run locally. Local execution has no per-request AI API charge, but requires suitable RAM/CPU/GPU and disk space. Hardware requirements vary; 7B models are not suitable for every laptop. The first embedding-model run downloads model weights from Hugging Face.

## Implemented application areas

1. Foundation: React/Vite app, FastAPI API, PostgreSQL/pgvector Docker service and environment configuration.
2. Authentication: registration, login, Argon2 password hashing and signed JWTs.
3. Memory management: create, read, update, delete, tags, search and workspace ownership.
4. Document intelligence: PDF, DOCX, TXT, MD and CSV text extraction, size limit and ingestion as memories.
5. Embedding engine: chunking and 384-dimensional Sentence Transformers embeddings.
6. Semantic retrieval: pgvector cosine-distance retrieval; keyword fallback when embeddings are unavailable.
7. AI Recall: context-grounded Ollama generation with source titles and excerpts; model is instructed to disclose missing context.
8. Knowledge graph: tag-overlap connections between memories, shown in a browsable node list.
9. Universal workspace: personal workspace created at registration, team workspaces, membership roles and invite-by-email API. Invitees must already have accounts.
10. Intelligence utilities: source-aware recall, workspace activity history, tag connections and exports.
11. UI/QA: responsive dashboard, memory library, import, recall, graph, activity, JSON/CSV export. Automated browser QA is not included; run the checks below.
12. Release readiness: Docker configuration and deployment notes. No hosting or production release has been performed.

## Requirements

- Windows 10/11 (PowerShell), macOS or Linux
- Python 3.11
- Node.js 20 or later (LTS recommended)
- Docker Desktop with Docker Compose
- Ollama installed locally
- Enough memory and disk space for the selected local LLM and embedding model

## Windows setup (PowerShell)

### 1. Start PostgreSQL with pgvector

From the project root:

```powershell
docker compose up -d db
docker compose ps
```

The development database is exposed on `localhost:5432`. Its credentials are development-only and must be changed before any public deployment.

### 2. Start Ollama and download the model

Install Ollama from https://ollama.com/ and open it. In a PowerShell terminal:

```powershell
ollama pull qwen2.5:7b
ollama run qwen2.5:7b
```

After confirming that Ollama responds, exit the interactive prompt. Keep the Ollama service running while using AI Recall. The API expects Ollama at `http://localhost:11434` by default.

If your computer cannot run the 7B model comfortably, choose a smaller Qwen2.5 variant and update `OLLAMA_MODEL` in `backend/.env` to the exact tag you pulled. Model quality and hardware needs vary.

### 3. Start the backend

Open a new PowerShell terminal:

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

If PowerShell blocks virtual-environment activation, run this only in that terminal session and activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

The first use of the embedding feature downloads `all-MiniLM-L6-v2`. This can take time and requires internet access once. The API creates its tables and enables pgvector at startup.

### 4. Start the frontend

Open another PowerShell terminal from the project root:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open http://127.0.0.1:5173. API documentation is at http://127.0.0.1:8000/docs and the health check is http://127.0.0.1:8000/health.

## First-use checklist

1. Register a user account.
2. Confirm that the Personal workspace appears.
3. Create a memory with a few tags.
4. Import a text-based PDF, DOCX, TXT, Markdown or CSV file.
5. Open AI Recall and ask a question that is answered by the saved material.
6. Check that source titles and excerpts are returned.
7. Create a team workspace. Register a second test account, then invite that account using `POST /api/workspaces/invite` in `/docs` with the workspace ID and registered email.
8. Sign in as the invited account and confirm only the shared workspace appears in that account's workspace list.
9. Review the tag-based knowledge graph and activity timeline.
10. Export the workspace as JSON and CSV.

## API overview

- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/me`
- `GET /api/workspaces`, `POST /api/workspaces`, `POST /api/workspaces/invite`, `GET /api/workspaces/{id}/members`
- `GET/POST /api/memories`, `PUT/DELETE /api/memories/{id}`
- `POST /api/documents/upload?workspace_id={id}`
- `POST /api/recall`
- `GET /api/graph?workspace_id={id}`
- `GET /api/activity?workspace_id={id}`
- `GET /api/export/{workspace_id}?format=json|csv`

Use the Swagger UI at `/docs` to call protected endpoints after obtaining a bearer token from login/register.

## Workspace privacy model

Every workspace-scoped read/write route checks membership before returning or changing workspace data. Recall filters chunks by the selected workspace before retrieval. A user's personal workspace is not implicitly included in team workspace retrieval. Team invites are currently created by an owner/admin for an email address that has already registered. There is no email delivery service in this build.

Before public deployment, add rate limiting, email verification and password reset, refresh/revocation strategy, CSRF strategy if using cookies, audit/security review, database backups, monitoring, file malware scanning, and stricter upload/content limits. Use HTTPS and strong secrets. Do not expose development database credentials.

## Deployment notes

This project is configured for local-first development. The backend can be containerized with `backend/Dockerfile`; the frontend is a static Vite build (`npm run build`, output in `frontend/dist`). For public hosting, provision a managed PostgreSQL database with pgvector, set all environment variables in the hosting provider, set `CORS_ORIGINS` to the exact frontend origin, and provide a reachable Ollama inference host. A local Ollama URL on your laptop is not reachable by a public server. Public AI inference may require a separately hosted machine/service and may incur hosting costs even though the model itself is free.

Required backend environment variables are documented in `backend/.env.example`. Never commit `.env` files or production secrets. Change `SECRET_KEY`, database credentials, CORS origins and model endpoint before deployment.

## Known limitations / honest scope

- Knowledge graph currently connects memories that share tags; it is not an LLM-extracted entity graph.
- The UI displays graph nodes and link counts, not an interactive force-directed graph canvas.
- Recall uses vector similarity where embeddings are available and keyword fallback otherwise. It is not guaranteed to be factually correct; inspect the cited source excerpts.
- Ollama errors are surfaced as an unavailable-model message; the app does not silently switch to a paid API.
- Team invitation is API-driven and requires the invitee to have registered; no email invitation is sent.
- No external OAuth, password reset, email verification, billing, multi-region storage, or production observability is included.
- The code has not been tested end-to-end on the user's machine. Installation, model downloads, migrations, browser behavior and hosting still need user-side verification.

## License

Project source is provided for the hackathon build. Review the licenses of all third-party packages and model weights before redistribution or commercial use.
