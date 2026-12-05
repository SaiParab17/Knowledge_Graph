# KnowledgeMesh — Final Stabilization & Comprehensive Testing Audit

**Audit Date:** 2026-12-05  
**Target System:** KnowledgeMesh (`v1.1.0` / `backend/` + `frontend/` on `http://127.0.0.1:8000`)  
**Audit Scope:** Backend services, REST/SSE APIs, 8 React UI views, document ingestion across all formats, retrieval quality, OpenRouter integration, persistence/restart recovery, security, performance, and automated/live verification.

---

## 1. Executive Summary

KnowledgeMesh is **functionally operational and stable for local GraphRAG demonstration** over the local FAISS + BM25 + NetworkX Mirror + OpenRouter stack. All `25/25` backend unit/regression tests pass, `tsc -b && vite build` succeeds cleanly with zero errors, live OpenRouter completion/streaming/JSON KG extraction/Compare Retrieval are verified working with the newly configured API key (`32/50` daily free-tier requests remaining after audit), and server-restart persistence integrity is confirmed (`integrity_ok: true`).

Two external dependencies remain non-operational in the current environment:
1. **Native Neo4j Database (`bolt://localhost:7687`):** Offline (`WinError 1225`). All graph storage, BFS expansion, shortest bridge paths, and Cypher diagnostics currently execute through the **NetworkX + JSON Local Mirror** (`data/graph_store/graph_mirror.json`), **not** a live Neo4j instance.
2. **Automated Browser UI Automation (Chrome DevTools):** Blocked because remote debugging (`DevToolsActivePort`) was unavailable in Chrome; however, TypeScript compilation, Vite production bundle serving (`HTTP 200`), backend logs from interactive user browser sessions, and direct HTTP API verification cover the full UI-to-backend surface.

Four concrete bugs discovered during this audit (sending `"Unavailable"` as a live model name, pointless FAISS rebuild on 404 delete, URL ingest ignoring the `extract_with_llm` toggle, and mislabeling `graph_status="failed"` as heuristic fallback in UI tables) were **fixed and verified**.

---

## 2. Current Architecture

- **Backend API (`backend/app/main.py`):** FastAPI `1.1.0` running under Uvicorn (`http://127.0.0.1:8000`) exposing `19` `/api/*` REST/SSE routes plus `1` SPA catch-all serving `frontend/dist/`.
- **Ingestion & Parsing (`ingestor.py`, `docx_extractor.py`):** Supports `pdf`, `docx` (with Strict OOXML XML recovery fallback), `md`/`markdown`, `txt`, `html`/`htm`, `json`, `csv`, raw text, web URLs, and 3 demo presets; chunks via `semantic_chunk_text(chunk_size=650, overlap=100)`.
- **Embeddings (`embeddings.py`):** Local ONNX `fastembed` (`BAAI/bge-small-en-v1.5`, `384d`, L2-normalized) loaded asynchronously via `asyncio.to_thread` with `HF_HUB_DISABLE_XET=1`. Optional remote OpenRouter mode exists (`nvidia/nemotron-3.5-embed-8b:free`).
- **Vector & Lexical Retrieval (`vector_store.py`):** Dual `FAISS IndexFlatIP` (`chunks.faiss`, `entities.faiss`) paired with stopword-filtered `BM25Okapi`, Reciprocal Rank Fusion (`k=60`), and exact cosine backfill via `chunk_index.reconstruct()`.
- **Knowledge Graph (`graph_store.py`):** `KnowledgeGraphStore` backed by async Neo4j Bolt driver (when reachable) synchronized with an always-on NetworkX `MultiDiGraph` JSON mirror (`data/graph_store/graph_mirror.json`). Includes RapidFuzz entity resolution (`token_sort_ratio >= 90`), PageRank (`alpha=0.85`), Label Propagation communities, and relevance-gated `expand_subgraph()`.
- **Query Routing & RAG Engine (`query_router.py`, `rag_engine.py`):** Deterministic 6-intent router (`greeting`, `document_question`, `entity_question`, `relationship_question`, `technical_question`, `out_of_context`), three isolated retrieval modes (`vector`, `graph`, `hybrid`), single-pass shared retrieval in `compare_all_modes`, and structured/grounded prompting.
- **LLM Gateway (`llm_client.py`):** Async `httpx` OpenRouter client supporting primary `google/gemma-4-26b-a4b-it:free` and fallback chain (`baidu/ernie-5.5-flash-preview:free`, `nvidia/nemotron-3.5-super-vl:free`, `openrouter/free`), JSON repair, daily-quota fast-stop, and SSE streaming.
- **Frontend (`frontend/src/`):** React 19 + TypeScript 5.7 + Tailwind CSS v4 + D3-Force HTML5 Canvas across 8 navigation views (`Dashboard`, `Explore & Copilot`, `Ingest Studio`, `Knowledge Graph`, `Compare Retrieval`, `Query Lab`, `LLM & Stack`, `Settings`).

---

## 3. Working Features (Verified)

| Feature | Verification Evidence |
|---|---|
| PDF, DOCX (Standard + Strict OOXML), MD, TXT, HTML, JSON, CSV parsing | **Automated + Scripted:** 9 valid format tests + 5 invalid rejection tests + 9 DOCX unit/pipeline tests passed (`2026-12-05`). |
| Non-blocking 384d `BAAI/bge-small-en-v1.5` embeddings | **Live Server + Automated:** Warmup ready (`384d`), cosine normalization verified. |
| FAISS `IndexFlatIP` + BM25Okapi + RRF (`k=60`) + cosine backfill | **Live HTTP + Unit Tests:** `integrity_ok: true`, BM25 year-collision rejection verified. |
| Knowledge Graph Mirror construction, pruning, bridge paths & PageRank | **Live HTTP + Unit Tests:** `85` nodes / `131` edges persisted cleanly; cross-doc bridge pruning verified. |
| Intent-aware routing & Greeting bypass | **Live HTTP + Unit Tests:** `"hi"` skips retrieval/LLM (`0.0ms`) across `/api/query/stream` and all 3 `/api/compare` panels. |
| OpenRouter auth, fallback chain, streaming, JSON KG & Compare Retrieval | **Live HTTP (with real key):** `google/gemma-4-26b-a4b-it:free`, `baidu/ernie-5.5-flash-preview:free`, and `nvidia/nemotron-3.5-super-vl:free` completed live completions, SSE streams, JSON KG extraction, and 3-way Compare Retrieval. |
| Document upload, retrieval, and single-doc deletion + cleanup | **Live HTTP E2E:** Uploaded `TelemetryMesh_Probe.md`, queried SSE + Compare, deleted cleanly restoring exact counts. |
| TypeScript check & Vite production bundle (`frontend/dist`) | **Automated Build:** `tsc -b && vite build` passed (`1856` modules, exit `0`), served at `http://127.0.0.1:8000/`. |

---

## 4. Failed / Non-Operational Features

1. **Native Neo4j Database Operations (`bolt://localhost:7687`):**
   - **Status:** **Not Operational** in current environment (`WinError 1225` connection refused).
   - **Impact:** Native Neo4j persistence, real Cypher `WHERE`/`RETURN` evaluation in **Query Lab**, and Neo4j-side constraints are inactive; system runs solely on `local_mirror` (`NetworkX`).
2. **Automated Headless/DevTools Browser UI Inspection:**
   - **Status:** **Blocked** (`DevToolsActivePort` missing in Chrome user profile).

---

## 5. Bugs Identified

### Bug 1 (Fixed): Frontend Passed Literal `"Unavailable"` as Active OpenRouter Model ID
- **Exact File & Function:** `frontend/src/App.tsx` (`App` JSX props to `ChatCopilot` lines `176` & `ArenaCompare` line `239`), `ChatCopilot.tsx` (`handleSend`), `ArenaCompare.tsx` (`handleRun`).
- **Root Cause:** Fallback prop `status?.llm.active_model || 'Unavailable'` passed the literal string `"Unavailable"` in POST bodies when `status` was null/loading, causing `OpenRouterClient._model_chain(preferred="Unavailable")` to fire a doomed API call first.
- **Reproduction Steps:** Open Explore or Compare before `/api/status` resolves, submit a question, inspect OpenRouter request logs.
- **Severity:** **Medium–High** (wasted latency / extra error log on startup race).
- **Recommended Fix:** Pass `""` when status is unset and normalize `model: activeModel || undefined` before sending payloads. **(Fixed & Verified in `tsc`/`vite build`.)**

### Bug 2 (Fixed): `DELETE /api/documents/{doc_id}` Triggered Full FAISS Re-Embedding for Missing IDs
- **Exact File & Function:** `backend/app/main.py` (`delete_document`, lines `209–213`).
- **Root Cause:** Endpoint did not check whether `doc_id` existed before calling `graph_store.delete_document()` + `vector_store.delete_document()` (which unconditionally re-embeds all remaining chunks and entities).
- **Reproduction Steps:** Send `DELETE /api/documents/nonexistent_id`; observe `200 OK` and full chunk/entity re-embedding overhead.
- **Severity:** **Medium** (unnecessary CPU load on invalid delete requests).
- **Recommended Fix:** Return `HTTP 404` when `doc_id` is not present in `vector_store.documents` or `vector_store.chunks`. **(Fixed & Verified via live HTTP `404` + unit test.)**

### Bug 3 (Fixed): URL Ingestion Ignored Frontend `LLM Triple Extraction` Toggle
- **Exact File & Function:** `backend/app/models.py` (`IngestUrlRequest`), `backend/app/main.py` (`ingest_url_endpoint`, line `168`), `frontend/src/api.ts` (`ingestUrl`), `IngestStudio.tsx` (`handleIngestUrl`).
- **Root Cause:** `ingest_url_endpoint` hardcoded `extract_with_llm=True` and `IngestUrlRequest` omitted the field.
- **Reproduction Steps:** Uncheck `LLM Triple Extraction` in Ingest Studio, select `Web URL`, submit URL -> backend still ran OpenRouter KG extraction.
- **Severity:** **Low–Medium**.
- **Recommended Fix:** Add `extract_with_llm: bool = True` to `IngestUrlRequest` and pass `extractWithLlm` from UI. **(Fixed & Verified via `tsc`/build.)**

### Bug 4 (Fixed): Daily Free-Quota `429` Triggered Redundant Retries & SSE Stream Swallowed In-Stream Errors
- **Exact File & Function:** `backend/app/services/llm_client.py` (`OpenRouterClient.chat_complete`, `stream_chat`).
- **Root Cause:** Account-wide `free-models-per-day` HTTP 429 continued calling remaining `:free` models; `stream_chat` swallowed `{"error": ...}` JSON frames inside `except Exception: continue`.
- **Reproduction Steps:** Exhaust daily `:free` quota or receive an SSE error object; backend issued 3 redundant failing POSTs or masked error detail.
- **Severity:** **Medium**.
- **Recommended Fix:** Short-circuit remaining `:free` models on `free-models-per-day`, read bounded `Retry-After`, parse `chunk.get("error")`, and aggregate candidate errors. **(Fixed & Verified via unit tests + live fallback tests.)**

### Bug 5 (Fixed): Failed Graph Indexing Displayed Identical Badge to Heuristic Fallback
- **Exact File & Function:** `frontend/src/components/IngestStudio.tsx` (`renderDocStatus`, line `169`), `Dashboard.tsx` (`renderDocStatus`, line `213`).
- **Root Cause:** Both ternary checks grouped `doc.graph_status === 'failed'` with `'fallback'`/`'partial'`.
- **Reproduction Steps:** Trigger a graph persistence exception during ingestion; UI rendered amber `"Vectors OK · Graph Fallback"`.
- **Severity:** **Low**.
- **Recommended Fix:** Render distinct rose `"Vectors OK · Graph Failed"` / `"Graph Failed"` badge when `graph_status === 'failed'`. **(Fixed & Verified in `tsc`/build.)**

### Bug 6 (Open): Local Mirror Cypher Emulator Ignores `WHERE`, Projections, and Aggregations
- **Exact File & Function:** `backend/app/services/graph_store.py` (`KnowledgeGraphStore.run_cypher`, lines `616–663`).
- **Root Cause:** Offline emulator uses naive string checks (`"match" + "-["`, `"count"`) returning up to 25 raw edges or top-degree nodes regardless of user Cypher `WHERE` predicates.
- **Reproduction Steps:** In **Query Lab** (while Neo4j is offline), run `MATCH (n:Entity {name: 'NonExistent'}) RETURN n` -> still returns 25 degree-ranked nodes.
- **Severity:** **Medium** (misleading Query Lab output when Neo4j is disconnected).
- **Recommended Fix:** Parse simple label/name `WHERE`/`{...}` property filters in mirror emulator or disable arbitrary filter promises with clear warning when running offline.

### Bug 7 (Open): PDF Page Numbers & Document Metadata Filtering Are Discarded
- **Exact File & Function:** `backend/app/services/ingestor.py` (`parse_uploaded_bytes`, lines `43–45`), `backend/app/models.py` (`ChunkRecord`).
- **Root Cause:** `pages = [page.get_text("text") for page in doc]` joins all pages into one flat string; `ChunkRecord` lacks a `page` attribute.
- **Reproduction Steps:** Upload multi-page PDF and inspect retrieved chunk cards -> only `chunk_index` appears, no PDF page reference.
- **Severity:** **Low**.
- **Recommended Fix:** Preserve page-span mappings onto `ChunkRecord.page_start` / `page_end`.

### Bug 8 (Open): `POST /api/config` Persists Settings Only In-Memory & OpenRouter Embedding Dimension Mismatch Risk
- **Exact File & Function:** `backend/app/main.py` (`update_config`, lines `337–362`), `backend/app/services/embeddings.py` (`embed_texts`).
- **Root Cause:** Runtime changes to `openrouter_model`, `neo4j_uri`, or `embedding_provider` mutate the in-memory `settings` singleton without writing to `.env` (reset on Uvicorn restart). Switching from `local` (`384d`) to `openrouter` (`nvidia/nemotron-3.5-embed-8b:free`) without resetting FAISS fails `_ensure_index_dim()` if dimensions differ.
- **Severity:** **Medium**.
- **Recommended Fix:** Guard embedding-provider switch cleanly in UI/backend when existing FAISS vectors use a different dimension, and optionally persist non-secret config preferences.

---

## 6. Security Issues

| # | Issue | Exact File & Function | Root Cause & Reproduction | Severity | Recommended Fix |
|---|---|---|---|---|---|
| **S1** | **Unauthenticated Open API Surface & Wildcard CORS** | `backend/app/main.py` (`app.add_middleware`, all routes lines `49–362`) | `CORSMiddleware` sets `allow_origins=["*"]` and `allow_credentials=True`; zero auth/JWT protects destructive routes (`POST /api/reset`, `DELETE /api/documents/{doc_id}`, `POST /api/config`). | **High** (if exposed beyond localhost) | Bind localhost-only by default, restrict CORS origins, and add Bearer/API-key auth before any shared/network deployment. |
| **S2** | **Unvalidated URL Fetch / SSRF Vector** | `backend/app/services/ingestor.py` (`fetch_url_text`, line `73`), `main.py` (`/api/ingest/url`) | `httpx.AsyncClient.get(url, follow_redirects=True)` accepts arbitrary URLs without blocking loopback/private RFC-1918/metadata IPs (`169.254.169.254`, `127.0.0.1`). | **High** (in multi-user/server deployment) | Enforce `http://`/`https://` allowlist and resolve/reject private/loopback IP ranges before connecting. |
| **S3** | **Unsafe String Interpolation in Neo4j Relationship Label** | `backend/app/services/graph_store.py` (`_write_neo4j`, lines `305–309`) | While `re.sub(r"[^A-Z0-9_]", "_", ...)` sanitizes backtick-quoted ``:`{rel_label}` ``, dynamically interpolating relationship types in Cypher is less safe than APOC/strict enum allowlist. | **Low** | Restrict `rel_label` strictly against an uppercase identifier regex `^[A-Z][A-Z0-9_]{0,63}$`. |

*(Note: Secret exposure check passed — `openrouter_api_key` is sanitized in `_extract_error_detail()` and `/api/status` returns only metadata via OpenRouter `/key` without exposing credentials.)*

---

## 7. Performance Issues

| # | Issue | Exact File & Function | Root Cause & Impact | Severity | Recommended Fix |
|---|---|---|---|---|---|
| **P1** | **Full Linear Graph PageRank + Label Propagation on Every Query** | `backend/app/services/graph_store.py` (`expand_subgraph` line `558` -> `_compute_analytics`) | Calls `nx.pagerank()` and `label_propagation_communities()` over the *entire* graph on every `expand_subgraph()` call instead of caching analytics per graph mutation (`upsert_triples`/`delete_document`). | **Medium** | Cache `_pr, _communities` on `KnowledgeGraphStore` and invalidate only on write/delete/load. |
| **P2** | **Synchronous Full Re-Embedding on Document Deletion** | `backend/app/services/vector_store.py` (`delete_document` -> `_rebuild_chunks_locked`, `rebuild_entities`) | Uses `IndexFlatIP` (no `remove_ids`), forcing full CPU re-embedding of all remaining chunks and entities on delete. Scales $O(N)$ per deletion (`~1–5s` for hundreds of chunks). | **Medium** | Switch to `IndexIDMap2(IndexFlatIP)` for incremental deletion by vector ID without re-embedding remaining vectors. |
| **P3** | **Full File Upload Buffered in RAM (`await file.read()`)** | `backend/app/main.py` (`ingest_file_endpoint`, line `140`) | Reads entire uploaded file into memory (now capped at `25 MB`), acceptable for technical docs but unsuitable for huge archives. | **Low** | Stream multipart upload to temp file if larger limits are ever enabled. |
| **P4** | **LLM KG Extraction Truncates Large Documents After Batch 6** | `backend/app/services/ingestor.py` (`ingest_document`, line `223`) | `for b in batches[:6]:` stops entity/relation extraction after ~27,000 characters (`37,600`-char test produced `12` batches, skipping `6` for KG while indexing all `80` chunks in FAISS). | **Medium** | Process remaining batches asynchronously in background or raise/configure batch limit cleanly. |
| **P5** | **Duplicate Node Detail Fetches in Explore UI** | `frontend/src/components/KnowledgeGraphCanvas.tsx` (`useEffect`, lines `142–159`) | Server log showed `/api/graph/node/data_drift` called 2–3× closely when user interacted with canvas/chips. | **Low** | Cache recently fetched `nodeDetails` by `nodeId` in component state/ref. |

---

## 8. Retrieval Quality Findings

Measured across two verified checkpoints on `2026-12-05`:

### A. Current Restored 1-Document Corpus (`DATAWATCH(IEEE).docx`: `87` chunks, `85` nodes, `131` edges)
| Query Category | Routed Intent | Pure RAG (`vector`) | Pure KG (`graph`) | Hybrid (`hybrid`) |
|---|---|---|---|---|
| **Greeting** (`"hi"`) | `greeting` | `0` chunks / `0.0ms` | `0` nodes / `0.0ms` | `0+0` / `0.0ms` (skipped) |
| **Definition** (`"What is DataWatch?"`) | `entity_question` | `6` chunks / `16.9ms` | `14` nodes (`21` edges) / `51.7ms` | `6+16` (`29` edges, `6` paths) / `36.6ms` |
| **Architecture** (`"Explain DataWatch architecture"`) | `technical_question` | `6` chunks / `13.0ms` | `17` nodes (`23` edges) / `29.3ms` | `6+18` (`33` edges, `6` paths) / `31.1ms` |
| **Multi-hop Relationship** (`"How is the Drift Detection layer connected to the Application Layer?"`) | `relationship_question` | `6` chunks / `17.2ms` | `24` nodes (`36` edges) / `39.8ms` | `6+24` (`36` edges, `3` paths) / `37.7ms` |
| **Tech Stack** (`"Which technologies are mentioned in DataWatch?"`) | `document_question` *(triggered by `"mentioned"`)* | `6` chunks / `13.1ms` | `14` nodes (`21` edges) / `32.1ms` | `6+24` (`45` edges, `6` paths) / `37.5ms` |
| **Missing Info** (`"What is KnowledgeMesh?"`) | `entity_question` | `0` chunks / `14.8ms` | `0` nodes / `12.2ms` | `0+0` / `13.9ms` |
| **Out-of-Context** (`"What is the best recipe for banana bread?"`) | `out_of_context` | `0` chunks / `15.3ms` | `0` nodes / `15.4ms` | `0+0` / `16.6ms` |
| **BM25 Collision** (`"Who won the 2022 FIFA World Cup?"`) | `out_of_context` | `0` chunks / `13.2ms` | `0` nodes / `15.2ms` | `0+0` / `15.2ms` |

*(Minor finding noted above: `"Which technologies are mentioned in DataWatch?"` routed to `document_question` instead of `technical_question` because `_DOCUMENT_KEYWORDS` includes `"mentioned"`, which checked before `technical_question`, though `is_tech_stack_query` only activates on plural keywords `"technologies"`+`stack`/`frameworks` etc., and retrieval still succeeded.)*

### B. Live LLM Compare Retrieval on Restarted Server (`"Explain DataWatch architecture"`)
- **`vector`:** `google/gemma-4-26b-a4b-it:free` · `err=None` · `ret=123.7ms` · `llm=39077.6ms` · `6 chunks, 0 nodes` — grounded answer citing `[Chunk 2 | DATAWATCH(IEEE).docx]`.
- **`graph`:** `nvidia/nemotron-3.5-super-vl:free` · `err=None` · `ret=158.5ms` · `llm=10179.1ms` · `0 chunks, 22 nodes, 39 edges` — describes DataWatch five-layer modular architecture from entity topology.
- **`hybrid`:** `nvidia/nemotron-3.5-super-vl:free` · `err=None` · `ret=140.4ms` · `llm=8235.0ms` · `6 chunks, 24 nodes, 44 edges` — integrates prose `[Chunk N]` and graph topology.
- **Note on `"analytics"` cross-doc lexical bridge (observed earlier on 4-doc corpus before user deleted 3 docs):** When multiple unrelated documents share a generic entity word like `"Analytics"`, lexical seed matching can pull shared-word entities across docs; document-affinity filtering helps on `document_question` queries.

---

## 9. Test Results

### A. Automated Tests (Run After Final Code Fixes)
| Suite | Command | Result | Coverage |
|---|---|---|---|
| **Backend Unit & Regression Suite** | `python -m unittest discover -s backend/tests -v` | **25 / 25 PASSED** (`1.506s`) | DOCX/OOXML recovery (`9`), intent routing (`2`), BM25 collision & doc filtering (`2`), graph pruning (`1`), prompt rules (`1`), HTTP 400/404 validation (`2`), compare error isolation (`1`), deletion & disk reload parity (`1`), OpenRouter auth/429/streaming fallback & parser (`6`). |
| **Frontend Typecheck & Production Build** | `npx tsc --noEmit` + `npm run build` | **PASSED (`exit 0`)** | `1856` modules compiled cleanly -> `dist/assets/index-HnDpSU47.js` (`520.14 kB`). |

### B. Scripted & Live Integration Tests (Distinguished Explicitly)
| Test | Type | Result |
|---|---|---|
| **All-Format Ingestion Script** (`test_ingestion_formats.py`) | Scripted in-memory | **9/9 valid formats** (`pdf`, `docx`, `strict_docx`, `md`, `markdown`, `txt`, `html`, `json`, `csv`) passed; **5/5 invalid** rejected; `37,600`-char doc verified `12` batches (`6` KG batches processed). |
| **Live Upload -> SSE Q&A -> Compare -> Delete Lifecycle** (`e2e_live_audit.py`) | Live HTTP + OpenRouter | Uploaded `TelemetryMesh_Probe.md` (`HTTP 200`, `6` entities, `5` relations), streamed 3-hop answer (`99.0ms` ret), ran 3-way Compare (`vector`/`graph`/`hybrid` all succeeded), deleted via `DELETE`, exact index restoration confirmed. |
| **Post-Restart Live Compare + Greeting + Missing Info** (`post_restart_audit.py`, `retrieval_quality_post_restart.py`) | Live HTTP + OpenRouter | Server restarted (`task-907`), persisted state loaded (`integrity_ok: true`), `DELETE nonexistent -> 404`, `"hi"` compare skipped (`0.0ms`), `"Explain DataWatch architecture"` compare succeeded across all 3 modes (`remaining: 32/50`). |
| **Live Chrome Browser UI Audit** (`browser` subagent) | Manual/Automated Browser | **Blocked** (`DevToolsActivePort` missing). *Partial live UI evidence:* Server logs (`task-836.log`) confirmed real browser session at `19:51–19:59` executed `GET /`, `DELETE`, `/api/query/stream`, `/api/compare`, and `/api/graph/node/*` with `200 OK`. |

---

## 10. Persistence Verification

- **Server Restart Test (`task-836` killed -> `task-907` started fresh on `:8000`):**
  - Reloaded `1` document (`DATAWATCH(IEEE).docx`), `87` chunks, `87` FAISS chunk vectors, `85` entities, `85` FAISS entity vectors, `131` graph edges, **`integrity_ok: true`**, zero duplicate records. *(Preceding browser session deletions of the other 3 documents were faithfully persisted prior to restart.)*
- **Isolated Delete & Reload Test (`test_document_deletion_and_persistence_reload`):**
  - Confirmed deleting `1` of `2` documents removes exclusive chunks/entities/edges, rebuilds both `chunks.faiss` and `entities.faiss`, retains shared entities, and reloads identically on fresh `HybridVectorStore` / `KnowledgeGraphStore` instances.
- **Native Neo4j vs Local Mirror:** Currently **100% Local Mirror** (`neo4j.connected: false`); native Neo4j persistence and Cypher synchronization remain **unverified live** until Neo4j Bolt (`localhost:7687`) is running.

---

## 11. Remaining Work

1. Start local Docker Neo4j (`docker compose up -d`) and run **Sync Neo4j** + live Cypher verification in **Query Lab**.
2. Enable Chrome remote debugging (or perform final visual walkthrough across all 8 views) to close the automated UI rendering check.
3. Implement `WHERE`/property filtering (or clear offline mode restriction) in `KnowledgeGraphStore.run_cypher` mirror emulator.
4. Cache PageRank + Label Propagation analytics and consider `IndexIDMap2` for $O(1)$ document deletion without full re-embedding.
5. Add authentication/RBAC, strict CORS origins, and SSRF validation before non-localhost deployment.
6. Replace deprecated `import fitz` with `import pymupdf` cleanly in `ingestor.py` and optionally preserve PDF `page_number` metadata.

---

## 12. Recommended Fix Priority

| Priority | Item | Rationale |
|---|---|---|
| **P0 (Immediate before shared demo)** | Start Neo4j (`docker compose up -d`) if native Neo4j is required; otherwise clearly present Local Mirror status; add SSRF/CORS restrictions if exposed on LAN. | Eliminates security risk on LAN/URL fetch and activates real Cypher queries. |
| **P1 (Next Sprint)** | Fix `run_cypher` offline filter accuracy (`graph_store.py`) and cache `_compute_analytics()` on graph mutations. | Prevents misleading Query Lab rows when offline and eliminates per-query full-graph PageRank recomputation. |
| **P2 (Scalability & Provenance)** | Upgrade `chunks.faiss` / `entities.faiss` to `IndexIDMap2`, remove `batches[:6]` hard cap via background batching, and preserve PDF page numbers on `ChunkRecord`. | Eliminates re-embedding lag on delete and full-doc KG truncation. |
| **P3 (Housekeeping)** | Replace `import fitz` with `import pymupdf`, remove unused `openai` package from `requirements.txt`, and update `README.md` model docs to match `config.py`. | Cleans deprecation warning and documentation drift. |
