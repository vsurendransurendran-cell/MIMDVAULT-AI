# MINDVAULT AI — 12-phase implementation map

| Phase | Scope | Included in this source tree |
|---|---|---|
| 1. Foundation & Setup | React, FastAPI, PostgreSQL, configuration | Yes |
| 2. Authentication & Security | Registration, login, JWT, Argon2, membership checks | Core included; production hardening remains |
| 3. Memory Management | CRUD, tags, workspace filtering | Yes |
| 4. Document Intelligence | PDF, DOCX, TXT, MD, CSV extraction | Yes |
| 5. AI Embedding Engine | Chunking and Sentence Transformers embeddings | Yes |
| 6. Semantic Search | pgvector cosine similarity with keyword fallback | Yes |
| 7. AI Recall Engine | Ollama Qwen2.5 with retrieved context and source excerpts | Yes |
| 8. Knowledge Graph | Shared-tag connections | Basic version included |
| 9. Universal Workspace | Personal/team workspaces, roles, invite endpoint | Core included; no email delivery |
| 10. Advanced Intelligence | Activity timeline, exports, source-aware retrieval | Core utilities included; advanced entity extraction not included |
| 11. UI/UX & QA | Responsive dashboard and main workflows | UI included; manual QA required |
| 12. Deployment & Release | Docker database/backend and deployment guidance | Configuration included; hosting/release not done |

This table describes source implementation scope, not a claim that all features have passed runtime testing.
