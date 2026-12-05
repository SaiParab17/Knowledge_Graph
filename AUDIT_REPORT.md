# KnowledgeMesh – Complete Repository Analysis & Implementation Audit

---

## 1. Project Understanding

**KnowledgeMesh** (branded internally as *NexusGraph* in several older strings) is a full-stack **GraphRAG** (Knowledge Graph + Retrieval-Augmented Generation) technical intelligence system.

In simple terms, it ingests technical documents (PDF, DOCX, HTML, Markdown, TXT, JSON, CSV, or web URLs), splits them into overlapping text chunks, extracts technical entities and directional relationships into a Knowledge Graph, and indexes both the text chunks and entity descriptions into vector/keyword search indexes. Users can explore the interactive graph visually, ask multi-hop technical questions via a streaming AI copilot with inline chunk/entity evidence, debug retrieval scores, and compare **Pure RAG (vector + BM25)** vs. **Pure Knowledge Graph** vs. **Hybrid GraphRAG** side-by-side.

---

## 2. Repository Structure

All tracked project files (`git ls-files`) live under `backend/`, `frontend/`, and the repository root. **No test files exist anywhere in the repository.**

| Path | Responsibility |
|---|---|
| `backend/app/main.py` | FastAPI entry point, `lifespan` Neo4j connect/close, 16 REST/SSE API routes, and static SPA serving from `frontend/dist/` |
| `backend/app/config.py` | `pydantic-settings` configuration loader reading `.env` (OpenRouter, Neo4j, embeddings, `data_dir`) |
| `backend/app/models.py` | Pydantic data models & request validation schemas (`EntityItem`, `RelationItem`, `ChunkRecord`, `QueryRequest`, etc.) |
| `backend/app/services/ingestor.py` | File parsing (`parse_uploaded_bytes`), URL scraping (`fetch_url_text`), paragraph/sentence chunker (`semantic_chunk_text`), regex fallback, and `ingest_document` pipeline |
| `backend/app/services/graph_store.py` | `KnowledgeGraphStore` — Neo4j async Bolt driver + persistent NetworkX JSON mirror, RapidFuzz entity resolution, PageRank & label-propagation communities, 1–3 hop expansion, shortest bridge paths, and local Cypher emulator |
| `backend/app/services/vector_store.py` | `HybridVectorStore` — dual FAISS `IndexFlatIP` (`chunks.faiss`, `entities.faiss`), `BM25Okapi` index, Reciprocal Rank Fusion (RRF), and `metadata.json` persistence |
| `backend/app/services/embeddings.py` | `EmbeddingService` — local FastEmbed ONNX (`BAAI/bge-small-en-v1.5`, 384d) + optional OpenRouter embeddings with L2 normalization |
| `backend/app/services/llm_client.py` | `OpenRouterClient` — non-streaming & SSE streaming chat, structured JSON KG triple extraction, model profiles, and multi-model fallback chain |
| `backend/app/services/rag_engine.py` | Retrieval modes (`vector`, `graph`, `hybrid`), lexical+semantic seed discovery, prompt construction (`_build_rag_prompt`), `compare_all_modes`, and `stream_graphrag_answer` |
| `backend/app/services/demo_corpus.py` | Three built-in curated datasets (`enterprise_microservices`, `graphrag_ai`, `security_compliance`) |
| `frontend/src/App.tsx`, `api.ts`, `types.ts` | Main 5-tab React workspace, typed `fetch`/SSE client, and TypeScript interfaces |
| `frontend/src/components/KnowledgeGraphCanvas.tsx` | D3-Force HTML5 Canvas visualizer, search/type filter, zoom/pan/drag, pulsing subgraph highlights, and floating Node Inspector |
| `frontend/src/components/ChatCopilot.tsx` | Streaming GraphRAG chat UI, mode/hop selector, live pipeline steps, entity chips, and expandable chunk/path evidence |
| `frontend/src/components/ArenaCompare.tsx` | 3-column A/B benchmark (`Pure RAG` vs `Pure Knowledge Graph` vs `KnowledgeMesh Hybrid`) |
| `frontend/src/components/IngestStudio.tsx` | 1-click datasets, drag-and-drop file upload, pasted text, URL ingest, and indexed corpus management |
| `frontend/src/components/CypherVectorLab.tsx` | Cypher query console + Sync Neo4j + FAISS/BM25/RRF/Entity search score debugger |
| `frontend/src/components/ArchitectureLab.tsx` | OpenRouter key quota card, LLM switcher, embedding provider toggle, and runtime Neo4j connection tester |
| `docker-compose.yml`, `start.ps1`, `.env.example` | Local Neo4j 5.26 + APOC Docker service, Windows Uvicorn launcher, and environment template |

---

## 3. Actual Technology Stack

| Layer | Technologies Actually Used in Code | Notes / Discrepancies |
|---|---|---|
| **Frontend** | React 19, TypeScript 5.7, Vite 6, Tailwind CSS v4, `d3-force`, HTML5 Canvas, `lucide-react`, `react-markdown`, `remark-gfm` | Verified in `frontend/package.json` and `frontend/src/` |
| **Backend** | Python (tested on 3.12.3), FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`, `sse-starlette`, `httpx`, `python-multipart` | `openai` is in `backend/requirements.txt` **but never imported**; `httpx` is used directly |
| **Document Parsing** | `pymupdf` (`fitz`), `python-docx`, `beautifulsoup4`, `httpx` | Fallback imports `pypdf` in `ingestor.py`, which is **missing from `requirements.txt`** |
| **Vector & Lexical Search** | `faiss-cpu` (`IndexFlatIP`), `rank-bm25` (`BM25Okapi`), `numpy` | Custom Reciprocal Rank Fusion (`rrf_k=60`) in `vector_store.py` |
| **Knowledge Graph** | `neo4j` (`AsyncGraphDatabase`) + `networkx` (`MultiDiGraph` persisted as JSON) + `rapidfuzz` | Neo4j is optional; NetworkX mirror always persists locally |
| **Embeddings** | `fastembed` (`BAAI/bge-small-en-v1.5`, 384d ONNX) + optional OpenRouter `nvidia/nemotron-3.5-embed-8b:free` | First local run requires downloading `Qdrant/bge-small-en-v1.5-onnx-Q` from HuggingFace |
| **LLM Gateway** | OpenRouter `/chat/completions` (`baidu/ernie-5.5-flash-preview:free` + 5-model fallback chain) | Requires valid `OPENROUTER_API_KEY` in `.env` |
| **LangChain / LangGraph** | **NOT USED** | Zero occurrences of `langchain` or `langgraph` in `requirements.txt` or any source file; all pipelines are custom Python/FastAPI |
| **Deployment** | Local Windows script (`start.ps1`) + Neo4j `docker-compose.yml` | No backend Dockerfile, reverse proxy, auth, or cloud IaC |

### LangChain & LangGraph Audit
- **LangChain:** **NOT IMPLEMENTED.** Not listed in `backend/requirements.txt` and not imported anywhere. Document loading, chunking (`semantic_chunk_text`), embeddings (`EmbeddingService`), retrieval (`HybridVectorStore` + `KnowledgeGraphStore`), prompts (`_build_rag_prompt`), and LLM calls (`OpenRouterClient`) are all written directly in native Python.
- **LangGraph:** **NOT IMPLEMENTED.** There are no graph state machines, workflow nodes/edges, conditional routing graphs, or answer-validation loops. Query orchestration is handled procedurally by `retrieve_context`, `compare_all_modes`, and `stream_graphrag_answer` in `backend/app/services/rag_engine.py`.

---

## 4. Implemented Features (Feature Audit Table)

| Feature | Implementation Status | Evidence (File/Function) | Verification |
|---|---|---|---|
| Document Upload | **FULLY IMPLEMENTED** | `backend/app/main.py` (`ingest_file_endpoint`), `frontend/src/components/IngestStudio.tsx` (`handleFiles`) | Endpoint route, multipart FormData handling, and `parse_uploaded_bytes` verified |
| PDF Extraction | **FULLY IMPLEMENTED** | `backend/app/services/ingestor.py` (`parse_uploaded_bytes` via `fitz`) | Verified with in-memory PDF (`ext='pdf'`, 67 chars extracted); DOCX & HTML also verified |
| Text Chunking | **FULLY IMPLEMENTED** | `backend/app/services/ingestor.py` (`semantic_chunk_text`) | Verified paragraph/sentence splitting with overlap (`count=3`, sizes `[247, 228, 224]`) |
| Embedding Generation | **PARTIALLY IMPLEMENTED** | `backend/app/services/embeddings.py` (`EmbeddingService`) | Code exists and uses FastEmbed/OpenRouter, but local model failed to download via HuggingFace `hf-xet` (`CAS Client Error` / network blocked in sandbox) and blocks the async event loop synchronously |
| Vector Storage | **FULLY IMPLEMENTED** | `backend/app/services/vector_store.py` (`HybridVectorStore`) | Verified FAISS `IndexFlatIP` add, save to `.faiss`/`metadata.json`, and reload (`ntotal=2` chunks, `4` entities) using deterministic 384d test vectors |
| Semantic Search | **FULLY IMPLEMENTED** | `backend/app/services/vector_store.py` (`search_chunks_dense`, `search_entities`) | Verified cosine similarity search against `chunks.faiss` and `entities.faiss` (with synthetic 384d vectors) |
| Entity Extraction | **PARTIALLY IMPLEMENTED** | `backend/app/services/llm_client.py` (`extract_knowledge_graph`), `ingestor.py` (`_heuristic_fallback_triples`) | Heuristic fallback verified; LLM extraction capped at `batches[:4]` (~18k chars) and requires live OpenRouter API key (unverified live due to 401 key) |
| Relationship Extraction | **PARTIALLY IMPLEMENTED** | `backend/app/services/llm_client.py` (`extract_knowledge_graph`), `ingestor.py` (`_heuristic_fallback_triples`) | Same as Entity Extraction; heuristic only creates sequential `CO_OCCURS_WITH` edges |
| Knowledge Graph Construction | **FULLY IMPLEMENTED** | `backend/app/services/graph_store.py` (`upsert_triples`, `_resolve_entity_id`) | Verified node/edge merge, RapidFuzz/slug deduplication, JSON mirror save, and PageRank analytics (`snap_pr_sum=1.0`) |
| Graph Querying | **PARTIALLY IMPLEMENTED** | `backend/app/services/graph_store.py` (`run_cypher`, `expand_subgraph`) | Local mirror `run_cypher` verified (`200 OK` + unit test `cypher_rows=2`), but mirror Cypher is only keyword regex (ignores `WHERE`/`RETURN`), and live Neo4j Bolt was unreachable (`WinError 1225`) |
| Graph Retrieval | **FULLY IMPLEMENTED** | `backend/app/services/rag_engine.py` (`_find_lexical_graph_seeds`), `graph_store.py` (`expand_subgraph`) | Verified in `mode="graph"`: 0 chunks, 3 nodes, 2-hop expansion + shortest bridge paths |
| Vector Retrieval | **FULLY IMPLEMENTED** | `backend/app/services/vector_store.py` (`search_chunks_hybrid`), `rag_engine.py` | Verified in `mode="vector"`: FAISS + BM25 + RRF returned 2 chunks, 0 graph nodes |
| Hybrid Retrieval | **FULLY IMPLEMENTED** | `backend/app/services/rag_engine.py` (`retrieve_context`, `_build_rag_prompt`) | Actual Hybrid RAG verified: combines RRF chunks, lexical + FAISS entity seeds, chunk-linked `entity_ids`, 2-hop subgraph, and bridge paths into one unified LLM prompt (`PROMPT_SECTIONS_OK=True`) |
| LLM Integration | **IMPLEMENTED BUT UNVERIFIED** | `backend/app/services/llm_client.py` (`OpenRouterClient`) | Full fallback chain, streaming, and JSON repair implemented, but `.env` has placeholder key (`HTTP 401` observed in server log) |
| Answer Generation | **IMPLEMENTED BUT UNVERIFIED** | `backend/app/services/rag_engine.py` (`stream_graphrag_answer`, `run_mode_once`) | Streaming SSE + prompt pipeline implemented, blocked from live verification without valid `OPENROUTER_API_KEY` |
| Citation Generation | **PARTIALLY IMPLEMENTED** | `backend/app/services/rag_engine.py` (`_build_rag_prompt`, `retrieve_context`) | Prompt instructs LLM to cite `[Chunk 1]` and bold entities; structured `chunks` + `subgraph` metadata are returned via SSE `context` event, but **no page numbers** are stored or cited |
| Source Attribution | **PARTIALLY IMPLEMENTED** | `backend/app/models.py` (`ChunkRecord`), `frontend/src/components/ChatCopilot.tsx` | Chunk-level `doc_title`, `doc_id`, `chunk_index`, and scores (`RRF`, `Vec`, `BM25`) are shown; PDF page numbers are discarded during `parse_uploaded_bytes` and graph nodes only keep `doc_ids` (edges keep `doc_id` of first creator) |
| Graph Visualization | **FULLY IMPLEMENTED** | `frontend/src/components/KnowledgeGraphCanvas.tsx` | Verified TypeScript compilation (`tsc --noEmit`) and production bundle build (`npm run build`); Canvas D3-force, filters, node drawer, and highlight props implemented |
| LangChain Integration | **NOT IMPLEMENTED** | — | Zero references in codebase or `requirements.txt` |
| LangGraph Workflow | **NOT IMPLEMENTED** | — | Zero references in codebase or `requirements.txt` |
| Authentication | **NOT IMPLEMENTED** | `backend/app/main.py` | Zero auth, RBAC, or user sessions; CORS allows `allow_origins=["*"]` |
| Backend APIs | **FULLY IMPLEMENTED** | `backend/app/main.py` | 16 endpoints defined; `GET /api/health`, `/api/status`, `/api/graph`, `/api/documents`, `/api/demo/presets`, `POST /api/cypher` verified `200 OK` |
| Frontend Integration | **FULLY IMPLEMENTED** | `frontend/src/api.ts`, `frontend/src/App.tsx` | All 5 tabs wired to backend endpoints; `GET /` and static assets verified `200 OK` |
| Deployment Configuration | **PARTIALLY IMPLEMENTED** | `docker-compose.yml`, `start.ps1` | Only Neo4j Docker service and local Windows PowerShell startup exist; no app Dockerfile or production deployment setup |
| 3-Way A/B Compare Arena | **IMPLEMENTED BUT UNVERIFIED** | `frontend/src/components/ArenaCompare.tsx`, `compare_all_modes` | Runs `vector`, `graph`, `hybrid` concurrently via `asyncio.gather`; retrieval verified in isolation, LLM part blocked by API key + FastEmbed |
| URL Web Scraping Ingest | **IMPLEMENTED BUT UNVERIFIED** | `backend/app/services/ingestor.py` (`fetch_url_text`), `/api/ingest/url` | Scrapes HTML text via `httpx` + `BeautifulSoup`; not executed live |
| Single-Doc Deletion | **PARTIALLY IMPLEMENTED** | `vector_store.delete_document`, `graph_store.delete_document` | Verified bug: removes chunks & graph nodes/edges, **does not remove deleted entities from `entities.faiss`** (`AFTER_DELETE chunks=1 entities=4`) |

---

## 5. Partially Implemented Features

1. **Embedding Generation & Local Model Loading:** Supports `fastembed` (`BAAI/bge-small-en-v1.5`) and OpenRouter, but `TextEmbedding(...)` downloads from HuggingFace via `hf-xet` synchronously inside `async def embed_texts`, causing multi-minute server freezes and `CAS Client Error` failures in the observed server log.
2. **LLM Entity & Relationship Extraction:** Capped at `batches[:4]` (~18,000 characters) in `ingestor.py`, silently truncating graph extraction on larger documents. Also, `/api/ingest/url` hardcodes `extract_with_llm=True` instead of honoring user preference.
3. **Cypher Querying & Graph Backend Parity:** When Neo4j is offline, `run_cypher()` in `graph_store.py` is only a naive keyword check (`"match"`, `"-["`, `"count"`) that ignores filters and projections. Even when Neo4j *is* connected, `expand_subgraph()` builds `bridge_paths`, `nodes`, and `edges` from the local NetworkX mirror (`if nid in self.graph`), so Neo4j-only nodes not in the mirror would be skipped.
4. **Source Attribution & Citations:** Preserves document title, chunk index, and entity IDs, **but discards PDF page numbers** (`"\n\n".join(pages)` in `ingestor.py`) and stores no `page` field on `ChunkRecord`. Citation verification relies on the LLM faithfully writing `[Chunk N]` as prompted rather than programmatic post-verification.
5. **Document Deletion & Persistence Cleanup:** `vector_store.delete_document()` rebuilds `chunk_index` and BM25, leaving stale vectors in `entities.faiss` (`entity_index`).
6. **Deployment & Runtime Configuration:** Only local `start.ps1` + Neo4j `docker-compose.yml` exist; `POST /api/config` updates `settings` in memory only (lost on restart).

---

## 6. Missing Features

1. **Authentication, Authorization & Multi-Tenancy:** No login, JWT/OAuth, API key protection, or role-based access control (RBAC) exists anywhere.
2. **Automated Test Suite:** No unit tests, integration tests, or frontend tests (`pytest`, `vitest`, etc.) exist in the repository.
3. **LangChain & LangGraph Orchestration:** Not present in code or dependencies.
4. **Query Classification / Adaptive Routing:** No classifier routes queries automatically between vector, graph, or hybrid—mode selection (`hybrid`, `graph`, `vector`) is purely a manual UI toggle.
5. **Duplicate Document Detection:** `doc_id` is deterministic (`sha1(title:len:text[:120])`), **but** `vector_store.add_chunks()` unconditionally appends chunks to `self.chunks` and `self.chunk_index` even if the same `doc_id` is ingested twice.
6. **Upload Security Controls:** No file size limits, MIME/magic-byte verification, or SSRF protection on `/api/ingest/url` (which fetches arbitrary URLs including internal IPs).
7. **Page-Level Provenance & Metadata Filtering:** No `page_number` tracking, and no pre/post metadata filtering (e.g., filter retrieval by specific `doc_id`, `source_type`, or date) during FAISS/BM25 search.
8. **Production App Containerization:** No backend/frontend `Dockerfile`, production WSGI/ASGI process manager config, or TLS/reverse proxy setup.

---

## 7. Company Objective Fulfillment

| Company Objective | Features Implemented | Missing Features | Fulfillment Status |
|---|---|---|---|
| **1. Technical Knowledge Organization** | Typed entities (`EntityItem`), directional `UPPER_SNAKE_CASE` edges (`RelationItem`), RapidFuzz entity deduplication, Neo4j `MERGE` + NetworkX mirror, PageRank & communities | Full-document extraction beyond 4 batches; duplicate-doc rejection; clean entity vector pruning on delete; guaranteed Neo4j sync on startup | **PARTIALLY FULFILLED** |
| **2. Semantic Information Retrieval** | `BAAI/bge-small-en-v1.5` 384d embeddings, FAISS `IndexFlatIP` cosine search, BM25Okapi lexical search, RRF fusion (`1/(60+rank)`) | Metadata filtering (by document/type/date); non-blocking embedding initialization; verified live HuggingFace model fetch on clean hosts | **PARTIALLY FULFILLED** |
| **3. Hybrid Knowledge Retrieval** | True hybrid retrieval (`retrieve_context` in `rag_engine.py`): fuses RRF chunks + lexical/FAISS entity seeds + chunk-linked entities + 1–3 hop subgraph + shortest bridge paths in one LLM prompt | Automatic query classification/routing; verification with live LLM synthesis | **PARTIALLY FULFILLED** |
| **4. Reliable Question Answering** | Prompt grounding rules, multi-model OpenRouter fallback chain, JSON repair, streaming SSE tokens, chunk-level evidence cards | Valid API key out of the box, automated hallucination/citation verification, page-level provenance, automated tests | **PARTIALLY FULFILLED** |
| **5. Efficient Knowledge Discovery** | Interactive D3-Force Canvas, search & entity-type filters, pulsing seed/subgraph highlights, Node Inspector with linked chunks, 3-Way A/B Arena, Cypher & RRF Lab | Real local Cypher `WHERE`/filter support when Neo4j is off; pagination/clustering for very large graphs (`limit=250` hard cap) | **PARTIALLY FULFILLED** |
| **6. Scalable and Secure System** | Async FastAPI endpoints, FAISS `IndexFlatIP` + persistent files, `.env` secrets loading | Authentication/RBAC, upload size & SSRF guards, strict CORS, non-blocking CPU embedding (`asyncio.to_thread`), scalable vector DB / Neo4j-only query path (current NetworkX mirror loads entire graph in RAM and `IndexFlatIP` is single-node brute-force) | **NOT FULFILLED / MINIMALLY ADDRESSED** |

---

## 8. Actual System Architecture

### Pipeline Explanations (From Code)
1. **Frontend Architecture:** Single-page React 19 app (`App.tsx`) with 5 tabs (`Explore & Copilot`, `A/B Compare Arena`, `Ingest Studio`, `Cypher & Vector Lab`, `LLM & Stack`) communicating via `api.ts` over REST JSON and `POST` SSE (`ReadableStream`).
2. **Backend Architecture:** FastAPI (`main.py`) with two module-level singletons (`graph_store` and `vector_store`) loaded into memory at startup, plus stateless `embedding_service` and `llm_client`.
3. **Document Ingestion Pipeline:** `parse_uploaded_bytes` / `fetch_url_text` → `semantic_chunk_text` → batched `llm_client.extract_knowledge_graph` (first 4 batches) or `_heuristic_fallback_triples` or `precomputed_graph` → `graph_store.upsert_triples` (saves JSON mirror + Neo4j `MERGE`) → `ChunkRecord` creation linked via substring entity-name matching → `vector_store.add_chunks` + `upsert_entities`.
4. **Vector & Hybrid Retrieval Pipeline:** `embed_query` → `search_chunks_hybrid` (FAISS `IndexFlatIP` + `BM25Okapi` → RRF) → seed entity discovery (lexical + `entities.faiss` `score > 0.25` + chunk `entity_ids`) → `graph_store.expand_subgraph` (1–3 hops + `nx.shortest_path` bridge paths) → `_build_rag_prompt` → `llm_client.stream_chat` / `chat_complete`.
5. **Citation Pipeline:** `retrieve_context` numbers fused chunks as `Chunk 1..N` and emits them in the SSE `context` event before LLM tokens stream; `_build_rag_prompt` instructs the LLM to cite `[Chunk N]` inline; `ChatCopilot.tsx` renders interactive entity chips, bridge paths, and chunk cards.

### Architecture Diagram

```mermaid
flowchart TD
    User["User Browser (React 19 + D3-Force Canvas)"] -->|"REST + SSE (/api/*)"| API["FastAPI Backend (main.py)"]

    subgraph Frontend["Implemented Frontend"]
        User
        Tabs["5 Tabs: Explore, Arena, Ingest, Lab, Stack"]
    end

    subgraph AuthMissing["Missing / Not Implemented"]
        Auth["Auth / RBAC / Rate Limits (NOT IMPLEMENTED)"]:::missing
        LangChain["LangChain / LangGraph (NOT IMPLEMENTED)"]:::missing
    end

    API --> Ingest["Ingestor (ingestor.py): PDF/DOCX/HTML/URL + Semantic Chunker"]
    API --> RAG["RAG Engine (rag_engine.py): Hybrid / Vector / Graph + A/B Compare"]

    Ingest -->|"Batches 1..4"| LLM["OpenRouter Client (llm_client.py): ERNIE 5.5 + Fallback"]:::unverified
    Ingest -->|"Fallback"| Heur["Regex Heuristic Triples"]
    Ingest --> Graph["KnowledgeGraphStore (graph_store.py): NetworkX Mirror + RapidFuzz"]
    Ingest --> Vec["HybridVectorStore (vector_store.py): Dual FAISS + BM25 + RRF"]

    Embed["EmbeddingService (embeddings.py): FastEmbed BGE-small (blocks loop on load)"]:::partial
    Ingest --> Embed
    RAG --> Embed

    RAG --> Vec
    RAG --> Graph
    RAG --> LLM

    Graph -.->|"Optional Bolt (Currently Offline)"| Neo4j["Neo4j 5.26 + APOC (docker-compose.yml)"]:::partial
    Graph --> JsonMirror[("data/graph_store/graph_mirror.json")]
    Vec --> FaissDisk[("data/vector_store/*.faiss + metadata.json")]

    classDef partial fill:#451a03,stroke:#f59e0b,color:#fef3c7;
    classDef missing fill:#450a0a,stroke:#ef4444,stroke-dasharray: 5 5,color:#fecaca;
    classDef unverified fill:#1e1b4b,stroke:#818cf8,color:#e0e7ff;
```

---

## 9. Testing Results

**Existing Automated Tests:** None found in the repository (`0` test files in `git ls-files`).

### Executed Safe Verification Checks

| # | Test Name | Status | Result & Evidence | Relevant File / Endpoint |
|---|---|---|---|---|
| 1 | Frontend TypeScript Check | **PASSED** | `npx tsc --noEmit` exited with code `0` (0 errors) | `frontend/src/*` |
| 2 | Frontend Production Build | **PASSED** | `npm run build` (`tsc -b && vite build`) built 1852 modules into `frontend/dist/` in 11.88s | `frontend/package.json` |
| 3 | Backend Startup & Health | **PASSED** | `uvicorn app.main:app` started cleanly on Python 3.12.3 + `fastapi==0.115.12`; `GET /api/health` (`200 OK`) & `GET /` (`200 OK`) verified at startup. *(Note: failed on Python 3.14 due to `networkx` dataclass error and on `fastapi==0.165.1` due to `opentelemetry` `get_logger` `TypeError`.)* | `backend/app/main.py` |
| 4 | Live Server Endpoints (Observed Server Log) | **MIXED** | Server log confirmed `200 OK` for `GET /`, `/assets/*`, `/api/graph?limit=250`, `/api/documents`, `/api/demo/presets`, `/api/status`, `POST /api/cypher`, `POST /api/compare`; **HOWEVER**, `POST /api/demo/load/enterprise_microservices?use_llm=false` returned **`500 Internal Server Error`** (`hf-xet` `CAS Client Error` downloading BGE model) and `openrouter.ai/api/v1/key` returned **`401 Unauthorized`** (placeholder key). Later `Invoke-RestMethod` probes timed out while the server event loop was blocked inside FastEmbed download. | `backend/app/main.py`, `backend/app/services/embeddings.py` |
| 5 | PDF, DOCX, HTML Parsing | **PASSED** | Isolated Python test on in-memory bytes: `pdf=(pdf,67)`, `docx=(docx,40)`, `html=(html,'Neo4j Graph')` | `backend/app/services/ingestor.py` (`parse_uploaded_bytes`) |
| 6 | Semantic Text Chunking | **PASSED** | `semantic_chunk_text` split multi-paragraph text into 3 overlapping chunks `[247, 228, 224]` | `backend/app/services/ingestor.py` (`semantic_chunk_text`) |
| 7 | Graph Store, Fuzzy Resolution, Subgraph & Cypher Mirror | **PASSED** | Isolated `KnowledgeGraphStore` test in temp dir: deduplicated `Envoy API Gateway` / `Envoy-API-Gateway` (`nodes=3, edges=2`), 2-hop expansion + bridge path `['Envoy API Gateway', 'Auth Service', 'Redis Cluster']`, mirror Cypher (`rows=2`), PageRank sum `1.0` | `backend/app/services/graph_store.py` |
| 8 | Real FastEmbed Embedding Generation | **FAILED / BLOCKED** | Sandbox blocked HuggingFace (`403 Forbidden` by policy); live non-sandboxed server log failed with `hf-xet` `CAS Client Error` downloading `Qdrant/bge-small-en-v1.5-onnx-Q` | `backend/app/services/embeddings.py` |
| 9 | FAISS + BM25 + RRF + Persistence + Hybrid Retrieval Isolation | **PASSED (Mocked Embeddings)** | With deterministic 384d test vectors in temp dir: verified `chunks.faiss` (`2`), `entities.faiss` (`4`), disk reload, `mode="vector"` (`2` chunks, `0` nodes), `mode="graph"` (`0` chunks, `3` nodes, bridge paths), `mode="hybrid"` (`2` chunks, `4` nodes, `2` edges), and prompt assembly (`PROMPT_SECTIONS_OK=True`). Confirmed `delete_document` bug (`AFTER_DELETE chunks=1 entities=4`). | `backend/app/services/vector_store.py`, `backend/app/services/rag_engine.py` |
| 10 | Live Neo4j Bolt & OpenRouter LLM Answer Generation | **BLOCKED** | Neo4j not running (`docker` not installed, `WinError 1225` on `7687`); OpenRouter key in `.env` is placeholder (`HTTP 401`) | `backend/app/services/graph_store.py`, `backend/app/services/llm_client.py` |

---

## 10. Major Technical Issues

1. **Blocking Synchronous Model Load/Embed Inside `async def` (Critical Hang):** In `embeddings.py` (`embed_texts`), `TextEmbedding(...)` and `list(model.embed(texts))` run synchronously on the FastAPI asyncio event loop. When `fastembed` downloads `Qdrant/bge-small-en-v1.5-onnx-Q` via `hf-xet` (which stalled/errored in the server log), the **entire backend stops responding to all HTTP requests**, even `/api/health`.
2. **Non-Atomic Ingestion Leaves Corrupted/Partial State:** In `ingestor.py`, `graph_store.upsert_triples()` writes to the graph mirror *before* `vector_store.add_chunks()` runs. When `add_chunks()` crashed with `500` during FastEmbed download, `data/graph_store/graph_mirror.json` was left populated while `vector_store` remained empty.
3. **Stale Entity Vectors & Duplicate Document Appends:** `vector_store.delete_document()` never prunes `entities.faiss`, and `add_chunks()` does not deduplicate if the same document (`doc_id`) is uploaded twice.
4. **Dependency Version Fragilities:** `backend/requirements.txt` uses unpinned `>=` ranges (`fastapi>=0.115.0` installs `0.165.1`, which crashes every HTTP request with `opentelemetry` `get_logger()` `TypeError`), `networkx` crashes on Python 3.14, `pypdf` fallback is missing from `requirements.txt`, and `openai` is listed as an unused dependency.
5. **Security & Production Risks:**
   - Zero authentication/authorization; `allow_origins=["*"]` with `allow_credentials=True` in `main.py`.
   - SSRF risk in `/api/ingest/url` (`fetch_url_text` fetches any user-supplied URL without scheme/IP allowlisting).
   - Arbitrary Cypher execution (`POST /api/cypher`) when Neo4j is connected, with no read-only enforcement.
   - No file upload size cap (`await file.read()` loads the entire upload into RAM).
6. **Silent Truncation & Hardcoded Flags:** `ingestor.py` drops LLM triple extraction after 4 batches (`~18,000` chars) without warning the user; `/api/ingest/url` ignores `extract_with_llm=False`; `parse_uploaded_bytes` discards PDF page numbers.

---

## 11. Recommended Next Steps

### P0 – Critical (Required for core functionality)
1. Offload `EmbeddingService._get_local_model()` and `model.embed()` to `asyncio.to_thread(...)`, pre-warm or cache the BGE ONNX model cleanly (or disable `hf-xet` if unstable on the target network), and configure a valid `OPENROUTER_API_KEY` in `.env`.
2. Pin tested versions in `backend/requirements.txt` (e.g., `fastapi==0.115.12`) and document Python 3.12 compatibility.
3. Fix ingestion atomicity in `ingest_document()`: compute chunks and embeddings *before* committing to `graph_store` and `vector_store` (or roll back on failure).

### P1 – High (Required for reliable end-to-end operation)
1. Add an automated `pytest` suite covering parsing, chunking, graph mirror, FAISS/BM25/RRF, and mocked LLM/SSE endpoints.
2. Fix `vector_store.delete_document()` to rebuild `entity_index` from remaining graph entities, and reject/replace duplicate `doc_id`s in `add_chunks()`.
3. Preserve PDF page numbers in `ChunkRecord` (`page_start`/`page_end`) and display them in citations.
4. Remove `batches[:4]` silent truncation (or expose batch count/status in `doc_meta`).

### P2 – Medium (Important improvements)
1. Add basic security hardening: authentication/API key middleware, strict CORS origins, upload size limits, and SSRF IP blocking on `/api/ingest/url`.
2. Align `expand_subgraph()` so live Neo4j mode builds subgraph nodes/edges/paths directly from Neo4j rather than filtering by `self.graph`.
3. Persist runtime `/api/config` updates or clearly mark them session-only, and unify `KnowledgeMesh` vs `NexusGraph` naming.

### P3 – Low (Optional enhancements)
1. Add metadata filtering (by document, source type, or entity type) to FAISS/BM25 retrieval.
2. Add a backend+frontend `Dockerfile` alongside Neo4j in `docker-compose.yml`.
3. Remove unused `openai` from `requirements.txt` and add `pypdf` if keeping the PDF fallback.

---

## 12. Presentation-Ready Summary

1. **What has been developed:**
   KnowledgeMesh is a working local prototype of a hybrid **Knowledge Graph + RAG** technical intelligence studio built with **FastAPI** and **React 19**. It ingests technical documents into dual **FAISS** + **BM25** search indexes and a **Neo4j / NetworkX** Knowledge Graph, then streams citation-backed answers while highlighting the active reasoning subgraph on an interactive **D3-Force Canvas**.

2. **Successfully implemented features:**
   - Multi-format document parsing (PDF via PyMuPDF, DOCX, HTML, Markdown/TXT, URL scraping) and boundary-aware semantic chunking.
   - Dual FAISS `IndexFlatIP` indexing (for both chunks and entity descriptions) combined with `BM25Okapi` via Reciprocal Rank Fusion.
   - Knowledge Graph store with RapidFuzz entity deduplication, PageRank/community analytics, and resilient NetworkX JSON mirror fallback.
   - True Hybrid GraphRAG retrieval combining RRF chunks, lexical+semantic entity seeds, 1–3 hop graph expansion, and shortest bridge paths.
   - Interactive HTML5 Canvas D3-Force graph visualizer with node inspector, search, type filters, and live subgraph highlighting.
   - 5-tab React Studio including Streaming Copilot, 3-Way A/B Compare Arena, Ingest Studio, Cypher & Vector Lab, and LLM/Stack Config.

3. **Incomplete or missing features:**
   - **Zero authentication, RBAC, upload limits, or SSRF protection** (not production-safe).
   - **No automated test suite** and **no LangChain/LangGraph integration** (all orchestration is custom Python).
   - **Blocking local FastEmbed model download** freezes the FastAPI event loop on first run, and **live LLM generation is unverified** without a valid OpenRouter API key.
   - **PDF page numbers are not preserved**, and single-document deletion does not prune `entities.faiss`.

4. **Technologies actually used:**
   - **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4, `d3-force`, HTML5 Canvas.
   - **Backend:** Python 3.12, FastAPI, Uvicorn, `sse-starlette`, `httpx`, PyMuPDF, `python-docx`, BeautifulSoup4.
   - **Search & Graph:** FAISS (`faiss-cpu`), `rank-bm25`, NetworkX, `neo4j` async driver, `rapidfuzz`.
   - **AI/ML:** FastEmbed (`BAAI/bge-small-en-v1.5` ONNX) + OpenRouter API (`baidu/ernie-5.5-flash-preview:free` + fallbacks).

5. **Overall project completion assessment:**
   **~70–75% complete as an R&D / Demo Prototype; ~35–40% production-ready.** The core GraphRAG retrieval logic, dual indexing, graph analytics, and interactive UI are genuinely implemented and modular, while production essentials (auth, non-blocking model loading, atomic ingestion, tests, and live external service verification) remain incomplete.

6. **How it works from input to output:**
   When you upload a document, the backend splits it into overlapping chunks, extracts entities and relationships into a Knowledge Graph (merging duplicate names), and stores vector embeddings for both the chunks and entities in FAISS alongside a BM25 keyword index. When you ask a question, the system converts your question into a vector, finds the best-matching chunks (FAISS + BM25 via RRF) and seed graph nodes, expands 1–3 hops across graph relationships to find connecting bridge paths, highlights that subgraph on the UI canvas, and sends both the text chunks and graph paths to OpenRouter to stream a grounded answer with evidence cards.
