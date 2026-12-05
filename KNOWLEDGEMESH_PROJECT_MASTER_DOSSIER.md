# KnowledgeMesh — Complete Research & Technical Documentation Master Dossier

**Document Purpose:** Self-contained technical and academic knowledge base for preparing the IEEE Research Paper, VIT Major Project Report, Synopsis, SRS, SDD, Presentation Deck, Research Poster, and Viva Documentation.  
**Repository Inspected:** `KnowledgeMesh` (`backend/` + `frontend/` + root configuration, inspected on `2026-12-05`).  
**Branding Note:** `[VERIFIED]` Current UI and APIs brand the platform as **KnowledgeMesh (v1.1.0)** (`frontend/index.html`, `Sidebar.tsx`, `backend/app/main.py`). Several legacy configuration files retain the earlier internal identifier **NexusGraph** (`package.json` `"name": "nexusgraph-studio"`, `docker-compose.yml` container `nexusgraph-neo4j`, `start.ps1` startup banner, and `llm_client.py` `X-Title`). Both names refer to the exact same codebase.

---

## Epistemic Status & Evidence Legend

Every technical claim, metric, and architectural statement in this dossier follows strict verification tags:

| Tag | Meaning |
|---|---|
| **`[VERIFIED]`** | Directly confirmed by reading current source files (`backend/`, `frontend/`) or executing deterministic tests (`2026-12-05`). |
| **`[HISTORICAL]`** | Recorded in prior repository audit logs (`AUDIT_REPORT.md`) or pre-modification baselines (`2026-12-05` earlier in the project lifecycle). |
| **`[INFERRED]`** | Sound architectural reasoning derived from verified code behavior without dedicated isolation telemetry. |
| **`[PLANNED]`** | Intended/configured capability (e.g., Dockerized Neo4j 5.26, OpenRouter remote embeddings, future features) not currently active or not yet built. |
| **`[PENDING]`** | Implemented in code, but end-to-end live execution requires external service availability (OpenRouter daily free-tier reset/credits or live Neo4j instance). |
| **`[UNKNOWN]`** | Missing institutional/team metadata or unmeasured empirical benchmarks requiring user input or future experiments. |

---

## Table of Contents

1. [Project Identity, Problem Statement, Motivation & Objectives](#1-project-identity-problem-statement-motivation--objectives)
2. [Complete Technical Architecture & Pipelines](#2-complete-technical-architecture--pipelines)
3. [Detailed Explanation of Core Modules](#3-detailed-explanation-of-core-modules)
4. [Algorithms & Mathematical Foundations](#4-algorithms--mathematical-foundations)
5. [Technology Stack & Implementation Inventory](#5-technology-stack--implementation-inventory)
6. [Experimental Results, Verification & Corpus Evaluation](#6-experimental-results-verification--corpus-evaluation)
7. [Historical Verification Snapshot & Discrepancy Reconciliation](#7-historical-verification-snapshot--discrepancy-reconciliation)
8. [IEEE Research Paper Preparation Blueprint & Literature Survey](#8-ieee-research-paper-preparation-blueprint--literature-survey)
9. [VIT Major Project Report Documentation Guide](#9-vit-major-project-report-documentation-guide)
10. [Supporting Academic Deliverables Map](#10-supporting-academic-deliverables-map)
11. [Team, Guide & Institutional Information (Placeholders)](#11-team-guide--institutional-information-placeholders)
12. [Current Limitations & Future Scope](#12-current-limitations--future-scope)

---

## 1. Project Identity, Problem Statement, Motivation & Objectives

### 1.1 Identity
- **Project Name:** KnowledgeMesh `[VERIFIED]`
- **Category:** Knowledge Graph + Retrieval-Augmented Generation (GraphRAG) System `[VERIFIED]`
- **Primary Purpose:** Multi-format technical document ingestion, automated entity-relationship graph construction, intent-routed hybrid semantic-structural retrieval, visual graph exploration, and side-by-side pipeline evaluation `[VERIFIED]`.
- **Application Type:** Full-stack web platform combining a Python/FastAPI REST + SSE backend (`19` `/api/*` endpoints plus `1` SPA catch-all route) with a React 19 + TypeScript + D3-Force HTML5 Canvas frontend (`8` interactive workspace views) `[VERIFIED]`.

### 1.2 Problem Statement
Organizations and engineering teams maintain large heterogeneous document collections (IEEE papers, architecture prompts, PDFs, DOCX specifications, Markdown notes, HTML pages). Standard Large Language Model (LLM) assistants face two fundamental failure modes when answering queries over such corpora:
1. **Context fragmentation in Naive Vector RAG:** Splitting documents into fixed/paragraph chunks breaks cross-section and cross-document entity relationships. Vector similarity finds locally similar passages but misses multi-hop structural dependencies (e.g., how a specific analytics engine connects through intermediate modules to a backend API) `[VERIFIED via architectural comparison in rag_engine.py]`.
2. **Lack of prose detail and noise sensitivity in Pure Knowledge Graph QA:** Structured triples `(Subject)-[RELATION]->(Object)` capture explicit topology but lose verbatim technical specifications, equations, code snippets, and subtle prose context. Furthermore, naive multi-hop BFS traversal without relevance gating easily drifts across unrelated documents connected by generic entities `[VERIFIED via pre-fix baseline experiments]`.
3. **Wasteful uniform execution & uncalibrated retrieval:** Treating greetings, out-of-context queries, document-specific summaries, and multi-hop relationship queries identically triggers unnecessary embeddings, vector searches, graph traversals, and LLM calls, while unthresholded top-$K$ returns force the generator LLM to rationalize irrelevant context `[VERIFIED]`.

### 1.3 Motivation for Hybrid GraphRAG with Query Routing & Relevance Pruning
- **Why Dense + Sparse (BM25) + RRF:** Exact identifiers (`PSI`, `KS p-value`, `FastAPI`, `Subject Registration`) require lexical precision (BM25), while conceptual queries (`"Explain DataWatch architecture"`) benefit from 384-dimensional dense embeddings (`BAAI/bge-small-en-v1.5`). Reciprocal Rank Fusion (RRF, $k=60$) combines both without brittle cross-scale score normalization `[VERIFIED]`.
- **Why Combine Vector Search with Knowledge Graphs:** Hybrid retrieval simultaneously supplies grounded `[Chunk N]` prose passages and a pruned `1–3` hop entity-relationship subgraph + shortest bridge paths, enabling both evidence attribution and relational reasoning `[VERIFIED]`.
- **Why Intent Routing & Relevance Filtering:** Deterministic pre-retrieval intent classification short-circuits greetings (`0.0 ms` retrieval, zero LLM burn), applies document-title affinity filtering on document-scoped queries, reconstructs exact cosine similarity for BM25 hits to reject accidental keyword collisions, and prunes graph neighborhoods to relevant same-document or semantically anchored paths `[VERIFIED]`.

### 1.4 Objectives & Verifiable Code-Derived Contributions
**Core Objectives:**
1. Build a resilient multi-format document ingestion pipeline supporting PDF, DOCX (including Strict OOXML), Markdown, TXT, HTML, JSON, CSV, and web URLs `[VERIFIED]`.
2. Implement dual-tier indexing combining dense/sparse chunk search (`chunks.faiss` + `BM25Okapi`) with semantic entity linking (`entities.faiss`) and a Neo4j/NetworkX knowledge graph `[VERIFIED]`.
3. Design an intent-aware, relevance-filtered Hybrid GraphRAG engine with strict retrieval mode isolation (`vector`, `graph`, `hybrid`) `[VERIFIED]`.
4. Provide side-by-side empirical benchmarking (`Compare Retrieval`), interactive graph inspection (`Knowledge Graph Canvas`), and low-level diagnostics (`Query Lab`) `[VERIFIED]`.

**Strictly Verifiable Contributions (Derived Only From Implemented Code):**
- **Contribution 1 — Resilient DOCX/OOXML Recovery Parser (`docx_extractor.py`):** Automatic fallback from `python-docx` to namespace-agnostic XML traversal resolving `_rels/.rels`, `[Content_Types].xml`, nested tables, `w:sdt` content controls, headers, and footers when strict or non-standard OOXML relationship URIs fail standard parsing `[VERIFIED]`.
- **Contribution 2 — Dual-Store Hybrid Indexing with Exact Cosine Backfill (`vector_store.py`):** Parallel `IndexFlatIP` vector indexes for document chunks and canonical entities paired with stopword-filtered `BM25Okapi`, using `chunk_index.reconstruct()` to compute true cosine scores for BM25-only hits prior to relevance thresholding `[VERIFIED]`.
- **Contribution 3 — Deterministic Query Routing & Relevance-Pruned Subgraph Expansion (`query_router.py`, `rag_engine.py`, `graph_store.py`):** Pre-retrieval 6-class routing (`greeting`, `document_question`, `entity_question`, `relationship_question`, `technical_question`, `out_of_context`), doc-title affinity pruning, and multi-factor hop-by-hop graph neighbor filtering with document-coherent `2–4` node bridge path extraction `[VERIFIED]`.
- **Contribution 4 — Isolated 3-Pipeline Benchmarking Harness (`compare_all_modes` + `ArenaCompare.tsx`):** Single-pass shared query embedding and base search eliminating redundant vectorization while enforcing strict mode isolation, independent per-mode LLM `45s` timeouts, error containment, and stale-result prevention `[VERIFIED]`.
- **Contribution 5 — Resilient Dual-Backend Graph Persistence (`graph_store.py`):** Transparent fallback from async Neo4j Bolt to a local NetworkX `MultiDiGraph` + JSON mirror with RapidFuzz canonical entity deduplication, PageRank centrality, Label Propagation community detection, and one-click Neo4j sync `[VERIFIED]`.

*(Intended Users: academic researchers, software engineers, technical documentation analysts, and graduate/undergraduate engineering teams studying RAG vs GraphRAG architectures `[INFERRED]`.)*

---

## 2. Complete Technical Architecture & Pipelines

### 2.1 System Overview
KnowledgeMesh follows a layered client-server architecture:
1. **Presentation Layer (`frontend/src/`):** React 19 SPA compiled with Vite 6 (`dist/`), served either by FastAPI static mount at port `8000` or Vite dev server (`5173` proxying `/api` to `127.0.0.1:8000`) `[VERIFIED]`.
2. **API & Orchestration Layer (`backend/app/main.py`):** FastAPI `1.1.0` async application managing lifecycle (`connect_neo4j`, background `embedding_service.warmup`) and `19` `/api/*` REST/SSE routes plus SPA static fallback `[VERIFIED]`.
3. **Domain Service Layer (`backend/app/services/`):** Seven cohesive modules (`ingestor`, `docx_extractor`, `embeddings`, `vector_store`, `graph_store`, `query_router`, `rag_engine`, `llm_client`) `[VERIFIED]`.
4. **Persistence Layer (`data/` + optional Neo4j):** Local filesystem stores (`chunks.faiss`, `entities.faiss`, `metadata.json`, `graph_mirror.json`) plus optional Neo4j `5.26` container over Bolt (`7687`) `[VERIFIED]`.

### 2.2 Pipeline Diagrams (Verified Against Code)

#### Diagram 1: Overall System Architecture
```mermaid
flowchart TB
    User["User Browser (React 19 + TypeScript + D3-Force Canvas)"]
    Vite["Static Bundle (frontend/dist) or Vite Dev Proxy (:5173)"]
    API["FastAPI Backend (:8000) - backend/app/main.py"]

    subgraph Services["Backend Core Services"]
        Ingestor["Ingestor + DOCX OOXML Extractor"]
        Embed["EmbeddingService (FastEmbed BGE-small 384d)"]
        Router["QueryRouter (6-Intent Classifier + Stopwords)"]
        RAGEngine["RAG Engine (vector / graph / hybrid / compare)"]
        LLM["OpenRouterClient (Chat / Stream / JSON KG)"]
    end

    subgraph Storage["Persistence Layer"]
        FAISS["FAISS IndexFlatIP (chunks.faiss + entities.faiss)"]
        BM25["BM25Okapi + metadata.json"]
        Mirror["NetworkX MultiDiGraph Mirror (graph_mirror.json)"]
        Neo4j["Optional Neo4j 5.26 Bolt (:7687)"]
    end

    ExtLLM["OpenRouter Cloud API (/chat/completions, /embeddings, /key)"]

    User --> Vite --> API
    API --> Ingestor
    API --> RAGEngine
    API --> Embed
    Ingestor --> Embed
    Ingestor --> FAISS
    Ingestor --> BM25
    Ingestor --> LLM
    Ingestor --> Mirror
    RAGEngine --> Router
    RAGEngine --> Embed
    RAGEngine --> FAISS
    RAGEngine --> BM25
    RAGEngine --> Mirror
    RAGEngine --> LLM
    Mirror -. "When connected (currently offline)" .-> Neo4j
    LLM -->|"HTTPS REST / SSE"| ExtLLM
```

#### Diagram 2: Document Ingestion Pipeline
```mermaid
flowchart TD
    Input["Input: File Upload / Raw Text / URL / Demo Preset"]
    Parse["parse_uploaded_bytes() or fetch_url_text()"]
    Docx["DOCX? extract_docx_text(): python-docx + OOXML XML recovery"]
    Chunk["semantic_chunk_text(chunk_size=650, overlap=100)"]
    VecAdd["vector_store.add_chunks(): Embed 384d + FAISS IndexFlatIP + BM25 + save"]
    Branch{"KG Extraction Mode?"}
    Pre["Use precomputed_graph"]
    LLMKG["Batched OpenRouter JSON extraction (max 6 batches x ~4500 chars)"]
    Heur["Heuristic capitalized-phrase + CO_OCCURS_WITH"]
    Fallback["On LLM error: non-destructive fallback to heuristic"]
    GraphUp["graph_store.upsert_triples(): RapidFuzz >= 90 merge + JSON + Neo4j"]
    EntVec["vector_store.upsert_entities(): Embed entities -> entities.faiss"]
    Link["Substring entity-name linking -> update_document_entities()"]

    Input --> Parse
    Parse --> Docx
    Docx --> Chunk
    Parse --> Chunk
    Chunk --> VecAdd
    VecAdd --> Branch
    Branch -->|"Precomputed"| Pre
    Branch -->|"LLM Enabled"| LLMKG
    Branch -->|"Heuristic"| Heur
    LLMKG -->|"Error"| Fallback
    Pre --> GraphUp
    LLMKG --> GraphUp
    Fallback --> GraphUp
    Heur --> GraphUp
    GraphUp --> EntVec --> Link
```

#### Diagram 3: Knowledge Graph Construction & Synchronization Pipeline
```mermaid
flowchart LR
    Triples["Extracted Entities + Relations + doc_id"]
    Canon["Canonical Slug ID + RapidFuzz token_sort_ratio >= 90"]
    Merge["Upsert Node (aliases, doc_ids, longest description) & Multi-Edge (+0.5 weight)"]
    Mirror["Persist NetworkX MultiDiGraph -> data/graph_store/graph_mirror.json"]
    CheckNeo{"Neo4j Connected?"}
    CypherWrite["Async Bolt UNWIND MERGE (Entity) & MERGE (s)-[r]->(t)"]
    Offline["Record last_neo4j_error; continue via local_mirror"]
    Sync["POST /api/neo4j/sync -> push all local nodes & edges"]

    Triples --> Canon --> Merge --> Mirror --> CheckNeo
    CheckNeo -->|"Yes"| CypherWrite
    CheckNeo -->|"No"| Offline
    Sync -.-> CypherWrite
```

#### Diagram 4: Hybrid Retrieval & Relevance Pruning Pipeline
```mermaid
flowchart TD
    Q["User Query"]
    Route["classify_query() -> Intent + content_tokens"]
    Skip{"skip_retrieval? (greeting)"}
    Zero["Return direct reply (0 chunks, 0 nodes, 0.0ms)"]
    EmbedQ["embedding_service.embed_query() -> 384d BGE vector"]

    subgraph ParallelSearch["Concurrent Retrieval (asyncio.gather)"]
        HybridVec["search_chunks_hybrid(): FAISS Dense + Stopword BM25 + RRF (k=60) + reconstruct()"]
        EntVec["search_entities(): Top-K entity cosine scores in entities.faiss"]
    end

    FilterChunks["_filter_chunks(): dense >= 0.56 OR (bm25 >= 2.0 AND dense >= 0.48) + Doc affinity"]
    Seeds["_select_graph_seeds(): Lexical seeds + entity >= 0.64 (or >= 0.58 anchored) + strong hybrid chunk entities"]
    Expand["graph_store.expand_subgraph(): Relevance-gated 1..3 hop BFS + doc-coherent shortest bridge paths"]
    Ctx["Assembled Context: [Chunk 1..N] + Nodes + Edges + Bridge Paths"]

    Q --> Route --> Skip
    Skip -->|"Yes"| Zero
    Skip -->|"No"| EmbedQ --> ParallelSearch
    HybridVec --> FilterChunks
    EntVec --> Seeds
    FilterChunks --> Seeds
    FilterChunks --> Ctx
    Seeds --> Expand --> Ctx
```

#### Diagram 5: Query Answering & Grounded Synthesis Workflow
```mermaid
flowchart TD
    Ctx["Filtered Chunks + Pruned Subgraph + QueryRoute"]
    Prompt["_build_rag_prompt(): Mode Rules + Grounding + Missing-Evidence Rule"]
    CheckTech{"is_tech_stack_query?"}
    TechFmt["Enforce 6 tech categories (forbid font/aesthetic misclassification)"]
    StdFmt["Enforce Direct Answer / Explanation / Components / Dependencies / Sources"]
    CallLLM["OpenRouterClient (chat_complete or stream_chat)"]
    Chain["Model Chain: Gemma 4 26B A4B -> ERNIE 5.5 Flash -> Nemotron 3.5 Super VL -> openrouter/free"]
    Out["Grounded Markdown Answer + Inline [Chunk N] + Bold Entities + Telemetry"]

    Ctx --> Prompt --> CheckTech
    CheckTech -->|"Yes"| TechFmt --> CallLLM
    CheckTech -->|"No"| StdFmt --> CallLLM
    CallLLM --> Chain --> Out
```

#### Diagram 6: Frontend & Backend API Communication (`19` `/api/*` Endpoints)
```mermaid
flowchart LR
    UI["React 19 SPA (App.tsx + 8 Views)"]
    APIMod["Typed Client (frontend/src/api.ts)"]

    UI --> APIMod
    APIMod -->|"GET /api/health, /api/status, /api/documents, /api/graph, /api/graph/node/{id}, /api/demo/presets"| ReadEP["Workspace Read APIs"]
    APIMod -->|"POST /api/ingest/file, /text, /url, /api/demo/load/{id}; DELETE /api/documents/{id}; POST /api/reset"| IngestEP["Corpus Lifecycle APIs"]
    APIMod -->|"POST /api/query, /api/query/stream (SSE), /api/compare (90s AbortController)"| QueryEP["RAG & Benchmarking APIs"]
    APIMod -->|"POST /api/search/debug, /api/cypher, /api/neo4j/sync, /api/config"| LabEP["Diagnostics & Runtime Config APIs"]
```

#### Diagram 7: Deployment Architecture
```mermaid
flowchart TB
    subgraph Host["Single Local Host (Windows PowerShell - Verified Runtime)"]
        Uvicorn["Uvicorn ASGI (:8000) serving FastAPI + frontend/dist SPA"]
        LocalFS["Local Filesystem: data/vector_store/* + data/graph_store/graph_mirror.json"]
        ONNX["FastEmbed Local ONNX Runtime (BAAI/bge-small-en-v1.5 cache)"]
        Uvicorn --> LocalFS
        Uvicorn --> ONNX
    end

    subgraph OptionalDocker["Optional Docker Service (docker-compose.yml - Configured, Currently Stopped)"]
        NeoContainer["neo4j:5.26-community (:7474 HTTP, :7687 Bolt, APOC enabled)"]
    end

    subgraph External["External Cloud Service"]
        OpenRouter["OpenRouter API (openrouter.ai/api/v1)"]
    end

    Uvicorn -. "Bolt :7687 (currently refused)" .-> NeoContainer
    Uvicorn -->|"HTTPS (Bearer OPENROUTER_API_KEY)"| OpenRouter
```

#### Diagram 8: Sequence Diagram for Question Answering (`/api/query/stream` and `/api/compare`)
```mermaid
sequenceDiagram
    actor User
    participant FE as React UI (ChatCopilot / ArenaCompare)
    participant API as FastAPI (main.py)
    participant Router as query_router.py
    participant Engine as rag_engine.py
    participant Stores as VectorStore + GraphStore
    participant OR as OpenRouter API

    User->>FE: Submit question (mode, hops)
    alt Explore & Copilot (/api/query/stream)
        FE->>API: POST /api/query/stream
        API->>Router: classify_query(question)
        alt Greeting Intent
            Router-->>Engine: skip_retrieval = True
            Engine-->>FE: SSE step(routing) -> context(empty) -> token(direct_reply) -> done(0ms)
        else Technical / Document / Entity / Relationship / Out-of-Context
            API-->>FE: SSE step(embedding running)
            Engine->>Stores: embed_query() + gather(search_chunks_hybrid, search_entities)
            Engine->>Stores: filter_chunks() + expand_subgraph()
            Stores-->>Engine: filtered chunks + pruned subgraph
            API-->>FE: SSE step(retrieval done) + context(chunks, subgraph)
            Engine->>OR: POST /chat/completions (stream=True, fallback chain)
            loop Streaming Delta Tokens
                OR-->>Engine: SSE token chunks
                Engine-->>FE: SSE token / model events
            end
            Engine-->>FE: SSE done(model, llm_ms, retrieval_ms) or error
        end
    else Compare Retrieval (/api/compare, 90s client timeout)
        FE->>API: POST /api/compare
        API->>Engine: compare_all_modes()
        Engine->>Stores: Embed once + search chunks/entities once + build 3 isolated contexts
        par Vector Mode (45s cap)
            Engine->>OR: chat_complete(vector context)
        and Graph Mode (45s cap)
            Engine->>OR: chat_complete(graph context)
        and Hybrid Mode (45s cap)
            Engine->>OR: chat_complete(hybrid context)
        end
        Engine-->>API: Independent results {vector, graph, hybrid}
        API-->>FE: JSON CompareResponse
    end
```

---

## 3. Detailed Explanation of Core Modules

### A. Document Ingestion (`backend/app/services/ingestor.py`, `docx_extractor.py`)
- **Supported Input Types `[VERIFIED]`:** `pdf`, `docx`, `txt`, `md`, `markdown`, `html`, `htm`, `json`, `csv`, raw text (`POST /api/ingest/text`), web URLs (`POST /api/ingest/url` via `httpx` + BeautifulSoup), and 3 built-in demo presets (`demo_corpus.py`: `enterprise_microservices`, `graphrag_ai`, `security_compliance`).
- **Format-Specific Extraction `[VERIFIED]`:**
  - **PDF:** Uses PyMuPDF (`fitz.open(stream=raw, filetype="pdf")`) extracting text page-by-page joined by `"\n\n"`. *Limitation:* page numbers are discarded upon joining (`ChunkRecord` has no `page` field).
  - **DOCX & Strict OOXML Recovery (`docx_extractor.py`):** Validates non-empty archive, rejects OLE2 encrypted/legacy `.doc` magic headers (`d0cf11e0a1b11ae1`), checks ZIP structure, rejects misnamed `.xlsx`/`.pptx` archives. Attempts reading-order extraction via `python-docx` (`w:p`, `w:tbl`, `w:sdt`, non-linked section headers/footers). When `python-docx` fails (e.g., Strict OOXML relationship URI missing transitional `.../relationships/officeDocument`, as observed on `DATAWATCH(IEEE).docx`), `_extract_via_ooxml_xml()` parses `_rels/.rels` (suffix match `/officedocument`), `[Content_Types].xml` (`wordprocessingml.document.main`), or `word/document.xml` directly using namespace-agnostic local tag inspection (`ET.fromstring`).
  - **HTML / Plain Text:** Strips `<script>`, `<style>`, `<noscript>` tags (`BeautifulSoup`); decodes Markdown/TXT/JSON/CSV using `utf-8-sig` to strip BOMs.
- **Semantic Chunking `[VERIFIED]`:** `semantic_chunk_text(text, chunk_size=650, overlap=100)` splits on blank lines (`\n{2,}`) and falls back to sentence boundary regex `(?<=[.!?])\s+` for oversized paragraphs, prepending trailing `overlap` characters (`100` default) to preserve cross-chunk continuity.
- **Fault-Isolated Ordering `[VERIFIED]`:** `ingest_document()` persists chunks into `vector_store.add_chunks()` **before** LLM KG extraction so LLM failures never leave orphan chunkless metadata. LLM triple extraction batches chunks up to `4500` chars capped at **`batches[:6]`** (`~27,000` chars max per document) and falls back cleanly per failed batch to `_heuristic_fallback_triples()` (capitalized phrase frequency top-10 + sequential `CO_OCCURS_WITH` edges).
- **Entity-Chunk Linkage `[VERIFIED]`:** After graph upsert, each chunk is linked (`ChunkRecord.entity_ids`) by case-insensitive substring check of canonical entity names against chunk text.

### B. Embedding Generation (`backend/app/services/embeddings.py`)
- **Primary Model `[VERIFIED]`:** Local ONNX `fastembed.TextEmbedding` using `BAAI/bge-small-en-v1.5` (`384` dimensions), disabling HuggingFace Xet CAS (`HF_HUB_DISABLE_XET=1`) to avoid Windows/restricted-network hangs, caching models in `%TEMP%/fastembed_cache` (or `data/model_cache`).
- **Non-Blocking Concurrency `[VERIFIED]`:** Uses double-checked `asyncio.Lock` + `asyncio.to_thread()` for both startup background warmup and synchronous ONNX inference so FastAPI's event loop is never blocked.
- **Query Formatting & Normalization `[VERIFIED]`:** Query embedding prepends the asymmetric BGE retrieval instruction `"Represent this sentence for searching relevant passages: {query}"` when `provider == "local"`. All document, entity, and query vectors are explicitly L2-normalized (`float32`), turning FAISS inner product (`IndexFlatIP`) into exact cosine similarity.
- **Optional Provider `[PLANNED/CONFIGURED]`:** Supports switching at runtime to `openrouter` (`nvidia/nemotron-3.5-embed-8b:free`, configured in `.env.example`, requires live key and compatible dimension if rebuilding a fresh index).

### C. Vector & Lexical Retrieval (`backend/app/services/vector_store.py`)
- **Indexes Persisted to `data/vector_store/` `[VERIFIED]`:**
  1. `chunks.faiss`: FAISS `IndexFlatIP` (`384d`) over `"{doc_title}\n{chunk.text}"`.
  2. `entities.faiss`: FAISS `IndexFlatIP` (`384d`) over `"{name} ({type}): {description}"`.
  3. `metadata.json`: Stores `dim`, `chunks` (`ChunkRecord` list), `entity_ids`, `entity_texts`, and `documents` metadata dictionary.
  4. In-memory `BM25Okapi` rebuilt deterministically on startup (`_load()`), ingestion (`add_chunks()`), and deletion (`_rebuild_chunks_locked()`) using `_tokenize()` (lowercase `[a-z0-9_]+`, `len >= 2`, stripped of `QUERY_STOPWORDS`).
- **Hybrid Fusion & Exact Cosine Backfill `[VERIFIED]`:** `search_chunks_hybrid()` retrieves `max(top_k*2, 10)` dense candidates and `max(top_k*2, 10)` BM25 candidates, fuses them via RRF (`k=60`), and calls `self.chunk_index.reconstruct(pos)` for BM25-only hits missing from dense top-$2K$ so their exact cosine similarity is available for downstream thresholding.
- **Deletion & Consistency `[VERIFIED]`:** `delete_document()` removes chunks under `self._lock`, rebuilds FAISS chunk index + BM25, and rebuilds `entities.faiss` (`rebuild_entities`) from `graph_store.all_entities()`. `stats()` exposes `integrity_ok = (chunk_index.ntotal == len(chunks) and entity_index.ntotal == len(entity_ids))`.

### D. Knowledge Graph (`backend/app/services/graph_store.py`)
- **Dual Storage Engine `[VERIFIED]`:** Maintain an always-available local `nx.MultiDiGraph` persisted to `data/graph_store/graph_mirror.json`, paired with an async Neo4j Bolt driver (`neo4j.AsyncGraphDatabase`) when reachable.
- **Canonical Entity Resolution & Types `[VERIFIED]`:** `_resolve_entity_id()` generates lowercase underscore slugs (`_canonical_id`), checks exact name/alias matches, and merges variants matching `rapidfuzz.fuzz.token_sort_ratio >= 90` into one node with aliases and multi-doc provenance (`doc_ids`). LLM extraction targets 11 entity types (`Technology`, `Concept`, `Organization`, `Person`, `Model`, `Algorithm`, `System`, `Metric`, `Dataset`, `Location`, `Event`) and `UPPER_SNAKE_CASE` directional relations.
- **Analytics `[VERIFIED]`:** Computes NetworkX PageRank (`alpha=0.85`) and undirected Label Propagation communities on graph snapshots.
- **Controlled Multi-Hop Subgraph Expansion (`expand_subgraph`) `[VERIFIED]`:**
  - Caps traversal at `hops` (`1..3`, default `2`), `max_nodes=24`, and `max_edges=45`.
  - When Neo4j is disconnected (current local runtime), executes BFS over the undirected projection of `self.graph`.
  - **Relevance Pruning:** Ranks candidate neighbors via `_node_relevance()` combining semantic score (`4.0 * sem`), query-token overlap (`1.5 * lex_hits`), shared-document bonus (`0.5`), and capped degree bonus (`min(degree, 10) * 0.03`). Neighbor expansion rejects unrelated cross-document hubs unless sharing seed documents (hop 0 only), having entity semantic score $\ge 0.55$, or overlapping query content tokens.
  - **Bridge Paths:** Computes `nx.shortest_path` across top seed pairs (`len` in `2..4`), discarding any path passing through intermediate nodes whose `doc_ids` do not intersect `seed_doc_ids`.
- **Cypher Inspector Limitation `[VERIFIED]`:** When `neo4j_connected=False`, `run_cypher()` falls back to a simple keyword emulator matching `"match" + "-[" / "-->"`, `"count"`, or top-degree fallback (`LIMIT N`), rather than evaluating general `WHERE`/`RETURN` Cypher syntax.

### E. Query Processing & Intent Routing (`backend/app/services/query_router.py`)
- **Rule-Based 6-Class Classifier (`classify_query`) `[VERIFIED]`:**
  1. `greeting`: Exact greetings (`hi`, `hii`, `hello`, `hey`, `good morning/afternoon/evening`, `how are you`, `thanks`, `okay`) or regex greeting-only lines (`_GREETING_PREFIX_RE`, anchored with `$` so `"hello what is Drift Engine?"` proceeds normally). Sets `skip_retrieval=True` and returns deterministic `direct_reply` in `< 5 ms`.
  2. `out_of_context`: Non-technical everyday keywords (`recipe`, `banana`, `pizza`, `weather`, `cricket`, `fifa`, `world cup`, `movie`, `song`, `horoscope`, etc.). Keeps `skip_retrieval=False` so corpus is still checked under strict thresholds before stating unavailability.
  3. `relationship_question`: Keywords (`connect`, `relationship`, `depend`, `link`, `path`, `trace`, `impact`, `flow`, `between`, `compare`, `vs`, etc.).
  4. `document_question`: Keywords (`document`, `paper`, `pdf`, `docx`, `file`, `summarize`, `according to`, `cite`, etc.). Enables doc-title affinity matching (`_matched_doc_ids()`).
  5. `entity_question`: Regex prefix `^(what is|who is|define|describe)\b` (when not tech-stack).
  6. `technical_question`: Tech-stack hints or any remaining query with $\ge 1$ content token (`is_tech_stack_query` flagged separately for `"technologies"`, `"tech stack"`, `"frameworks"`, `"libraries"`, `"used in the frontend/backend"`).

### F. Hybrid Retrieval Modes (`backend/app/services/rag_engine.py`)
| Mode | Chunk Retrieval | Graph Expansion | Cross-Link Promotion | Primary Use |
|---|---|---|---|---|
| **`vector` (Pure RAG)** | Filtered FAISS + BM25 + RRF chunks (`_filter_chunks`) | None (`seed_ids=[]`, `nodes=[]`, `edges=[]`) | None | Semantic/lexical passage lookup |
| **`graph` (Pure KG)** | None (`chunks=[]`) | Lexical seeds + Entity FAISS seeds -> `expand_subgraph` | None | Structural/relational entity tracing |
| **`hybrid` (KnowledgeMesh)** | Filtered RRF chunks (in parallel with entity search) | Lexical + Entity FAISS + high-confidence chunk `entity_ids` (`dense>=0.62` or `bm25>=4.0`) -> `expand_subgraph` | Chunk entities promoted if lexically/semantically aligned or high chunk score (`dense>=0.64` or `bm25>=4.5`) | Unified multi-hop synthesis + `[Chunk N]` citations |

### G. LLM Integration (`backend/app/services/llm_client.py`)
- **Provider & Credentials `[VERIFIED]`:** OpenRouter REST API (`settings.openrouter_base_url`, default `https://openrouter.ai/api/v1`) via `httpx.AsyncClient`. Dynamically reloads `.env` via `mtime` check (`settings.reload_if_env_changed()`). Placeholder keys (`your_...`, `placeholder`, `changeme`) are explicitly rejected, and error sanitization redacts `openrouter_api_key`.
- **Model Chain `[VERIFIED]`:** Primary `google/gemma-4-26b-a4b-it:free` (262K ctx), Fallback #1 `baidu/ernie-5.5-flash-preview:free` (1M ctx), Fallback #2 `nvidia/nemotron-3.5-super-vl:free` (1M ctx), Fallback #3 `openrouter/free`; `google/gemma-4-31b-it:free` is listed in `MODEL_PROFILES` as an optional alternative.
- **Structured JSON Extraction & Repair `[VERIFIED]`:** Forces `response_format: {"type": "json_object"}` on compatible models and sets `reasoning: {"enabled": False}` / `{"effort": "low", "exclude": True}` to prevent reasoning preamble corruption. `_extract_json_block()` strips Markdown fences and repairs trailing commas.
- **Prompt Engineering (`_build_rag_prompt`) `[VERIFIED]`:** Instructs strict distinction among Document Evidence (`[Chunk N]`), Graph Topology (`**Entity**`), General Technical Knowledge (`"General technical note: ..."`), and Missing Evidence. Enforces structured headings (`Direct Answer`, `Explanation`, `Relevant Components`, `Relationships / Dependencies`, `Sources`), switches to 6 technology categories when `is_tech_stack_query=True` (explicitly banning classifying fonts/design aesthetics as programming technologies), and instructs immediate disclosure when retrieved context is empty.
- **Timeouts & Error Handling `[VERIFIED]`:** Non-streaming `25.0s` HTTP timeout (with `45.0s` outer `asyncio.wait_for` in `run_mode_once` / `compare_all_modes`); streaming `45.0s` HTTP timeout. Authentication errors (`401`/`402`/`403`) abort immediately; non-200 (`429`, `5xx`, empty content, timeouts) fall through the candidate chain.

### H. Compare Retrieval (`compare_all_modes` + `ArenaCompare.tsx`)
- **Optimization `[VERIFIED]`:** Embeds the query **once**, executes chunk hybrid search and entity search **once** concurrently (`asyncio.gather`), reuses the graph subgraph for `hybrid` when `hybrid_seeds == graph_seeds` and `hybrid_scores == graph_scores`, and runs the 3 LLM completions concurrently in separate 45-second guarded coroutines (`return` error per mode instead of failing all 3).
- **Frontend Safety (`ArenaCompare.tsx`, `api.ts`) `[VERIFIED]`:** Uses `AbortController` (`90000ms` timeout), translates browser network/abort exceptions cleanly, clears `data` on new runs (relegating prior results to an explicit opt-in `historicalData` toggle banner so failed runs never impersonate current answers), and renders a `Retrieval skipped` badge on greeting runs.

### I. Frontend Views (`frontend/src/components/`)
| View ID (`NavTab`) | Component | Purpose & Backend Endpoints |
|---|---|---|
| `dashboard` | `Dashboard.tsx` | Workspace KPIs (`Documents`, `Entities`, `Relationships`, `Indexed Chunks`), static SVG top-16 node preview, document status table, activity feed, quick actions. Consumes `/api/status`, `/api/graph`, `/api/documents`. |
| `explore` | `ChatCopilot.tsx` + `KnowledgeGraphCanvas.tsx` | Split layout: interactive D3-Force Canvas (7 cols) + streaming GraphRAG chat (5 cols) with mode (`hybrid`/`graph`/`vector`), depth (`1H..3H`), live pipeline step chips, `[Chunk N]` evidence cards, entity chips, bridge paths, and canvas subgraph highlighting. Consumes `/api/query/stream`, `/api/graph`, `/api/graph/node/{id}`. |
| `ingest` | `IngestStudio.tsx` | Drag-and-drop file upload (`PDF`, `DOCX`, `MD`, `TXT`, `HTML`, `JSON`, `CSV`), raw text paste, URL ingestion, 1-click demo presets, vector/graph integrity status column, individual delete, Clear Demo, and Reset All. Consumes `/api/ingest/*`, `/api/demo/*`, `DELETE /api/documents/{id}`, `/api/reset`. |
| `graph` | `KnowledgeGraphCanvas.tsx` | Full-canvas interactive HTML5 Canvas force simulation (`d3-force`), zoom/pan/drag, search filter, entity-type & relation-type pills, node inspector drawer with linked chunks and "Ask Copilot" pivot. Consumes `/api/graph`, `/api/graph/node/{id}`. |
| `compare` | `ArenaCompare.tsx` | 3-column comparison grid (`Pure RAG` vs `Pure Knowledge Graph` vs `KnowledgeMesh Hybrid`) showing `retrieval_ms`, `llm_ms`, chunk/node/edge badges, bridge paths, Markdown answers, source cards, and historical-result isolation on error. Consumes `POST /api/compare`. |
| `lab` | `CypherVectorLab.tsx` | Neo4j Cypher / local mirror query console, Sync Neo4j button, and side-by-side Hybrid RRF vs Dense vs BM25 vs Entity search debugger. Consumes `/api/cypher`, `/api/neo4j/sync`, `/api/search/debug`. |
| `architecture` | `ArchitectureLab.tsx` | Live service telemetry table (OpenRouter daily free quota, active LLM, embedding provider/dimension, FAISS counts, Neo4j state), 1-click embedding switcher, and model profile switcher table. Consumes `/api/status`, `/api/config`. |
| `settings` | `Settings.tsx` | Runtime forms for Neo4j URI/credentials test-and-connect, embedding provider, and default LLM selection. Consumes `/api/config`. *(Note: runtime changes via `/api/config` are in-memory only and reset on server restart `[VERIFIED]`.)* |

---

## 4. Algorithms & Mathematical Foundations

*(Only algorithms directly implemented in source code are formulated below `[VERIFIED]`.)*

### 4.1 Deterministic Content-Hash Document ID
Implemented in `ingestor.py`:
$$\text{doc\_id} = \text{SHA-1}\big(\text{title} \,\|\, \text{":"} \,\|\, |\text{text}| \,\|\, \text{":"} \,\|\, \text{text}[0:120]\big)_{0:12}$$

### 4.2 Dense Vector Similarity (`BAAI/bge-small-en-v1.5` + `FAISS IndexFlatIP`)
Given raw embedding $\mathbf{v} \in \mathbb{R}^{384}$ (`embeddings.py`), L2 normalization yields unit vector $\hat{\mathbf{v}} = \frac{\mathbf{v}}{\max(\|\mathbf{v}\|_2, 1)}$ (`np.where(norms == 0, 1.0, norms)`). For unit query vector $\hat{\mathbf{q}}$ and unit document/entity vector $\hat{\mathbf{d}}$, FAISS `IndexFlatIP` computes exact cosine similarity:
$$S_{\text{dense}}(q, d) = \langle \hat{\mathbf{q}}, \hat{\mathbf{d}} \rangle = \frac{\mathbf{q} \cdot \mathbf{d}}{\|\mathbf{q}\|_2 \|\mathbf{d}\|_2} \in [-1, 1]$$

### 4.3 Okapi BM25 Lexical Retrieval (`rank_bm25.BM25Okapi`)
After stopword and short-token removal (`_tokenize`: tokens matching `[a-z0-9_]+`, $|t| \ge 2$, $t \notin \text{QUERY\_STOPWORDS}$), `BM25Okapi` scores document $D$ against query $Q$ using standard library parameters ($k_1 = 1.5, b = 0.75$):
$$\text{BM25}(D, Q) = \sum_{t \in Q} \text{IDF}(t) \cdot \frac{f(t, D) \cdot (k_1 + 1)}{f(t, D) + k_1 \cdot \left(1 - b + b \cdot \frac{|D|}{\text{avgdl}}\right)}$$

### 4.4 Reciprocal Rank Fusion (RRF)
Implemented in `vector_store.py` (`rrf_k = 60`) over candidate lists $R = \{\text{Dense}, \text{BM25}\}$ (`top_k * 2` each, minimum `10`):
$$\text{RRF}(c) = \sum_{r \in R,\; c \in \text{top}(r)} \frac{1}{60 + \text{rank}_r(c)}$$
For any candidate $c$ appearing solely in $\text{BM25}$, true $S_{\text{dense}}(q, c)$ is backfilled in microseconds via `chunk_index.reconstruct(pos)`.

### 4.5 Two-Stage Chunk & Entity Relevance Gating
- **Chunk Gate (`rag_engine._filter_chunks`):** Chunk $c$ is retained iff:
  $$S_{\text{dense}}(q, c) \ge 0.56 \quad \lor \quad \big(\text{BM25}(c, q) \ge 2.0 \;\land\; S_{\text{dense}}(q, c) \ge 0.48\big)$$
  If $\text{intent}(q) = \text{document\_question}$ and title-matched documents $\mathcal{D}_q$ exist with at least one passing chunk, filler chunks outside $\mathcal{D}_q$ having $\text{BM25}(c, q) = 0$ are dropped.
- **Seed Selection Gate (`rag_engine._select_graph_seeds`):**
  - Lexical seeds score $10.0 + 0.05 \cdot \deg(v)$ (whole boundary-matched entity name), $9.0$ (alias match), or $2 \cdot |T_q \cap T_v| + \frac{|T_q \cap T_v|}{|T_v|}$ (content-token overlap), mapped to $[0.95 - 0.02r]$.
  - Entity vector hits $(e, s)$ from `entities.faiss` enter seeds iff $s \ge 0.64$, OR ($s \ge 0.58$ and $e$ overlaps query tokens or shares a document with lexical seeds), respecting $\mathcal{D}_q$ if `document_question`.
  - In `hybrid` mode, chunk-linked entities enter seeds if chunk strength satisfies $S_{\text{dense}} \ge 0.62 \lor \text{BM25} \ge 4.0$ (or seeds exist) AND entity satisfies $s \ge 0.50$, token overlap, or very strong chunk match ($S_{\text{dense}} \ge 0.64 \lor \text{BM25} \ge 4.5$).

### 4.6 Relevance-Guided Multi-Hop Subgraph Expansion & Bridge Paths (`graph_store.py`)
```text
Algorithm ExpandSubgraph(G, seed_ids, hops, query_tokens, entity_scores, max_nodes=24, max_edges=45):
  valid_seeds <- deduplicated nodes in seed_ids present in G
  seed_doc_ids <- union of doc_ids over valid_seeds
  visited <- set(valid_seeds); frontier <- set(valid_seeds); U <- Undirected(G)

  For hop_idx = 0 .. hops - 1:
    next_frontier <- empty set
    For nid in frontier:
      neighbors <- [nb in U.neighbors(nid) if nb not in visited]
      If query_tokens or seed_doc_ids non-empty:
        Keep nb iff (hop_idx == 0 and shares_doc(nb, seed_doc_ids))
                 or entity_scores[nb] >= 0.55
                 or (query_tokens intersect tokens(nb.name)) != empty
      Sort neighbors descending by NodeRelevance(nb):
        Rel(nb) = 4.0*sem(nb) + 1.5*|T_q intersect T_nb| + 0.5*I[same_doc] + 0.03*min(deg(nb), 10)
      Add top 6 neighbors to visited & next_frontier until |visited| == max_nodes
    frontier <- next_frontier

  bridge_paths <- []
  For pairs (s_i, s_j) among valid_seeds[0:3] x valid_seeds[i+1:4]:
    p <- shortest_path(U, s_i, s_j)
    If 2 <= len(p) <= 4 and all intermediate nodes in p share seed_doc_ids:
      Add p to bridge_paths and merge path nodes into visited (up to max_nodes)
  Compute PageRank(G, alpha=0.85) & LabelPropagation(U)
  Return deduplicated nodes, deduplicated edges (up to max_edges), bridge_paths
```

### 4.7 Fuzzy Entity Resolution (`_resolve_entity_id`)
Using `rapidfuzz.fuzz.token_sort_ratio`, a newly extracted entity name $x$ merges into an existing node $y$ if slug IDs match, exact lowercase/alias matches occur, or $\text{TokenSortRatio}(x, y) \ge 90$.

### 4.8 Why Vector Retrieval and Knowledge Graphs Complement Each Other `[VERIFIED]`
- **Vector + BM25** captures rich continuous semantics, exact symbols, and multi-sentence specifications inside unstructured prose chunks (`ChunkRecord`), directly enabling span-level `[Chunk N]` attribution, but lacks explicit multi-hop relational paths across documents.
- **Knowledge Graph Traversal** encodes normalized `(Entity)-[RELATION]->(Entity)` semantics and discovers intermediate multi-hop bridge paths (`2–4` nodes) that never co-occur inside a single `650`-character chunk, while pruning off-topic hub leakage via semantic/lexical node scoring.

---

## 5. Technology Stack & Implementation Inventory

Verified directly against `backend/requirements.txt`, `.venv` `pip list`, `frontend/package.json`, `docker-compose.yml`, and source imports on `2026-12-05`.

| Category | Technology | Declared / Installed Version | Purpose | Implementation Status |
|---|---|---|---|---|
| **Language (Backend)** | Python | `3.12.3` (runtime) | Async REST/SSE APIs, indexing, GraphRAG | **Implemented** |
| **Language (Frontend)** | TypeScript | `^5.7.2` (`package.json`) | Strictly typed SPA & API contracts | **Implemented** |
| **Backend Framework** | FastAPI | `>=0.115.0` / `0.115.12` | HTTP routing, Pydantic validation, lifespan | **Implemented** |
| **ASGI Server** | Uvicorn | `>=0.32.0` / `0.55.0` | Serves FastAPI + `frontend/dist` SPA (`:8000`) | **Implemented** |
| **SSE Streaming** | sse-starlette | `>=2.2.0` / `3.7.1` | Server-Sent Events in `/api/query/stream` | **Implemented** |
| **Validation & Config** | Pydantic / pydantic-settings | `2.14.4` / `2.16.4` | Schemas (`models.py`) + dynamic `.env` reload | **Implemented** |
| **Frontend Framework** | React + React DOM | `^19.0.0` | Component UI across 8 dashboard views | **Implemented** |
| **Build & Styling** | Vite + Tailwind CSS v4 | `^6.1.0` / `^4.0.0` | Production bundler (`vite.config.ts`, `index.css`) | **Implemented** |
| **Graph Visualization** | D3-Force (`d3-force`) + HTML5 Canvas | `^3.0.0` | Interactive force-directed node-link canvas | **Implemented** |
| **UI Rendering** | `lucide-react`, `react-markdown`, `remark-gfm` | `^0.475.0`, `^10.1.0`, `^4.0.1` | Icons + Markdown table/answer rendering | **Implemented** |
| **Embeddings (Local)** | FastEmbed (`BAAI/bge-small-en-v1.5`) + ONNX Runtime | `0.9.1` / `1.32.0` | 384-dim CPU ONNX text/query embeddings | **Implemented (Active)** |
| **Vector Index** | FAISS (`faiss-cpu`) | `>=1.9.0` / `1.16.0` | `IndexFlatIP` cosine search (`chunks.faiss`, `entities.faiss`) | **Implemented (Active)** |
| **Lexical Index** | `rank-bm25` (`BM25Okapi`) + `numpy` | `0.2.2` / `2.5.5` | Stopword-filtered keyword scoring | **Implemented (Active)** |
| **Graph Engine (Local)** | NetworkX (`MultiDiGraph`) + JSON | `>=3.2` / `3.7` | Persistent graph mirror, BFS, shortest paths, PageRank | **Implemented (Active)** |
| **Graph Engine (DB)** | Neo4j Python Driver (`neo4j`) + Docker `neo4j:5.26-community` | `6.4.1` (driver) / `5.26` (Compose) | Cypher `MERGE` persistence & 1–3 hop queries | **Configured / Not Operational Locally** (Bolt `:7687` offline) |
| **Entity Matching** | RapidFuzz | `>=3.9.0` / `3.14.7` | Fuzzy canonical entity deduplication (`>= 90`) | **Implemented** |
| **Document Parsing** | PyMuPDF (`fitz`), `python-docx`, `lxml`, `beautifulsoup4` | `2.2`, `1.2.0`, `6.2.1`, `4.15.0` | PDF, DOCX/OOXML recovery, HTML parsing | **Implemented** |
| **HTTP Client & LLM Gateway** | `httpx` -> OpenRouter API | `0.29.0` | Async REST/SSE chat & structured JSON KG | **Implemented (Live calls gated by external 429 daily limit)** |
| **Embeddings (Cloud)** | OpenRouter `nvidia/nemotron-3.5-embed-8b:free` | Configured in `.env.example` | Alternative remote embedding API | **Optional / Unverified Live** |
| **Unused Dependency** | `openai` SDK | `>=1.58.0` / `3.63.0` | Declared in `requirements.txt`; never imported (`httpx` used) | **Declared Only (Unused)** |
| **Orchestration Libraries** | LangChain / LangGraph | N/A | Mentioned conceptually in older docs; **NOT used in codebase** | **Not Implemented** |
| **Auth / RBAC / Multi-Tenancy** | N/A | N/A | User accounts, JWT, API keys | **Planned / Not Implemented** |

---

## 6. Experimental Results, Verification & Corpus Evaluation

### 6.1 Active Corpus Specification (`2026-12-05`, `[VERIFIED]` via `/api/status` & `/api/documents`)
| Metric | Verified Value |
|---|---|
| **Total Indexed Documents** | `4` (`DATAWATCH(IEEE).docx`, `DataWatch_Neo_Brutalist_Frontend_Prompt.md`, `DataWatch_Frontend_Building_Prompt.md`, `Subject Registration Final.pdf`) |
| **Total Chunks** | `229` (`87` DOCX + `45` MD + `95` MD + `2` PDF) |
| **FAISS Chunk Vectors (`chunks.faiss`)** | `229` (`384d`, `integrity_ok: true`) |
| **Extracted Graph Entities (`entities.faiss`)** | `183` (`183` vectors in FAISS, `384d`) |
| **Graph Relationships** | `293` directed multi-edges |
| **Embedding Model** | `BAAI/bge-small-en-v1.5` (Local ONNX FastEmbed, ready = `true`) |
| **KG Extractor Used on Corpus** | `baidu/ernie-5.5-flash-preview:free` (historical ingestion run; all 4 docs `vector_status="indexed"`, `graph_status="indexed"`) |

*(Note: Individual document records confirm `actual_chunk_count == chunk_count` and `vector_indexed == True` for all 4 documents `[VERIFIED]`.)*

### 6.2 Retrieval Comparison Across Modes (Controlled Post-Fix Audit Runs, `2026-12-05`)
The following measurements were captured sequentially in two clean, separate evaluation contexts — **never mixing timestamps or pre/post code versions**:

#### Experiment A: Read-Only Retrieval & Routing Audit (`audit_retrieval_and_routing.py`, 22 Queries, Direct Service Execution, `2026-12-05`)
| Query | Routed Intent | Pure RAG (`vector`) Chunks / ms | Pure KG (`graph`) Nodes (Edges) / ms | Hybrid (`hybrid`) Chunks + Nodes / ms | Grounding & Exclusion Verdict |
|---|---|---|---|---|---|
| `"hi"` / `"Hii how are you"` | `greeting` | `0` / `0.0ms` (skipped) | `0 (0)` / `0.0ms` (skipped) | `0 + 0` / `0.0ms` (skipped) | `[VERIFIED]` Instant short-circuit |
| `"hello what is Drift Engine?"` | `technical_question` | `6` / `13.0ms` | `24 (45)` / `63.9ms` | `6 + 24` / `54.7ms` | `[VERIFIED]` Greeting prefix did not suppress technical query |
| `"Summarize the Subject Registration document"` | `document_question` | `2` / `12.3ms` | `12 (16)` / `47.6ms` | `2 + 15` / `50.9ms` | `[VERIFIED]` 100% isolated to `Subject Registration Final.pdf`; zero DataWatch leakage |
| `"What does DATAWATCH(IEEE).docx say about feature drift?"` | `document_question` | `6` / `16.6ms` | `24 (45)` / `47.4ms` | `6 + 24` / `50.4ms` | `[VERIFIED]` Relevant IEEE + prompt passages & drift graph |
| `"What is KnowledgeMesh?"` | `entity_question` | `0` / *(empty)* | `0 (0)` / *(empty)* | `0 + 0` / *(empty)* | `[VERIFIED]` Eliminated pre-fix student registration noise (0 false hits) |
| `"What is Great Expectations?"` | `entity_question` | `6` | `8` | `6 + 24` | `[VERIFIED]` Exact entity link + Data Quality Page path |
| `"What metrics and visualizations are used in DataWatch?"` | `technical_question` | `6` / `16.3ms` | `20 (32)` / `59.5ms` | `6 + 22` / `63.6ms` | `[VERIFIED]` Combines IEEE metrics + UI visualization paths |
| `"Explain how DataWatch detects drift and which database or storage it uses"` | `technical_question` | `6` / `21.4ms` | `24 (45)` / `69.2ms` | `6 + 24` / `67.5ms` | `[VERIFIED]` Multi-part query stays scoped to `DATAWATCH(IEEE).docx` + drift graph |
| `"How does it work?"` | `technical_question` | `6` / `15.2ms` | `0 (0)` / `16.5ms` | `6 + 7` / `58.7ms` | `[VERIFIED]` Ambiguous prompt retains prose chunks, suppresses noisy graph-only guess |
| `"Python"` | `technical_question` | `6` / `11.4ms` | `0 (0)` / `13.9ms` | `6 + 10` / `67.4ms` | `[VERIFIED]` Keeps chunks mentioning Python; avoids unlinked graph hallucinations |
| `"FastAPI"` | `technical_question` | `6` / `14.9ms` | `6 (8)` / `56.4ms` | `6 + 16` / `52.9ms` | `[VERIFIED]` Exact lexical entity + chunk retrieval |
| `"What is the best recipe for banana bread?"` | `out_of_context` | `0` / `16.4ms` | `0 (0)` / `16.6ms` | `0 + 0` / `21.5ms` | `[VERIFIED]` Zero false positives |
| `"What is the weather in Tokyo tomorrow?"` | `out_of_context` | `0` / `13.2ms` | `0 (0)` / `15.3ms` | `0 + 0` / `14.1ms` | `[VERIFIED]` Zero false positives |
| `"Who won the 2022 FIFA World Cup?"` | `out_of_context` | `0` / `14.8ms` | `0 (0)` / `16.8ms` | `0 + 0` / `16.2ms` | `[VERIFIED]` Reconstructed cosine `0.383 < 0.48` rejected `2022` BM25 collision (`5.27`) |
| `"What is Kubernetes?"` | `entity_question` | `6` / `12.9ms` | `0 (0)` / `15.7ms` | `6 + 18` / `59.9ms` | `[VERIFIED]` Vector retrieves explicit `"DO NOT IMPLEMENT ... Kubernetes"` prompt chunk; Graph-Only avoids inventing non-existent entity |

#### Experiment B: Live FastAPI HTTP Endpoints (`http://127.0.0.1:8000` After Final Code Edits, `2026-12-05`)
| Endpoint & Input | Mode | Chunks | Nodes | Edges | Retrieval Latency | LLM Outcome & Status |
|---|---|---|---|---|---|---|
| `POST /api/compare` (`"  "`) | N/A | — | — | — | — | `HTTP 400 Bad Request` (`Question cannot be empty.`) `[VERIFIED]` |
| `POST /api/query` (`"  "`) | `hybrid` | — | — | — | — | `HTTP 400 Bad Request` `[VERIFIED]` |
| `POST /api/query/stream` (`"  "`) | `hybrid` | — | — | — | — | `HTTP 400 Bad Request` `[VERIFIED]` |
| `POST /api/compare` (`"hi"`) | All 3 | `0 / 0 / 0` | `0 / 0 / 0` | `0 / 0 / 0` | `0.0ms` | `retrieval_skipped=True`, direct greeting `[VERIFIED]` |
| `POST /api/compare` (`"Summarize the Subject Registration document"`) | `vector` | `2` | `0` | `0` | `36.5ms` | OpenRouter `HTTP 429` (`free-models-per-day`: `54/50` used) `[PENDING LLM]` |
| `POST /api/compare` (`"Summarize the Subject Registration document"`) | `graph` | `0` | `17` | `21` | `88.1ms` | OpenRouter `HTTP 429` (`free-models-per-day`: `54/50` used) `[PENDING LLM]` |
| `POST /api/compare` (`"Summarize the Subject Registration document"`) | `hybrid` | `2` | `20` | `26` | `64.3ms` | OpenRouter `HTTP 429` (`free-models-per-day`: `54/50` used) `[PENDING LLM]` |
| `POST /api/query/stream` (`"How is the Drift Engine connected to the backend?"`) | `hybrid` | `6` | `24` | *(context emitted)* | `57.2ms` | SSE `step` + `context` succeeded; SSE `error` emitted cleanly on `HTTP 429` `[PENDING LLM]` |

#### Comparative Summary Table: Pure RAG vs Pure KG vs Hybrid (Current Audit)
| Evaluation Parameter | Pure RAG (`vector`) | Pure KG (`graph`) | KnowledgeMesh Hybrid (`hybrid`) |
|---|---|---|---|
| **Retrieved Chunks** | `0–6` filtered RRF chunks `[VERIFIED]` | Strictly `0` (isolated) `[VERIFIED]` | `0–6` filtered RRF chunks `[VERIFIED]` |
| **Retrieved Nodes** | Strictly `0` (isolated) `[VERIFIED]` | `0–24` pruned nodes `[VERIFIED]` | `0–24` pruned nodes (+ strong chunk entities) `[VERIFIED]` |
| **Retrieved Edges** | Strictly `0` `[VERIFIED]` | `0–45` deduplicated edges `[VERIFIED]` | `0–45` deduplicated edges `[VERIFIED]` |
| **Observed Retrieval Latency** | `11.4–36.5ms` `[VERIFIED]` | `13.9–88.1ms` `[VERIFIED]` | `14.1–67.5ms` (`compare` shares embed/search; down from `142.3ms` pre-optimization baseline) `[VERIFIED]` |
| **Observed LLM Latency** | `[PENDING]` (`HTTP 429` daily limit; `~1s` fast-fail across chain) | `[PENDING]` | `[PENDING]` |
| **Answer Relevance & Grounding** | Strong on verbatim prose/specs; lacks multi-hop graph paths `[INFERRED]` | Strong on structural dependencies; lacks verbatim detail & cites no chunks `[VERIFIED in prompt design]` | Unified chunk citations + graph topology + bridge paths `[VERIFIED in prompt design; live generation PENDING]` |

### 6.3 Automated Test Suite Summary (`2026-12-05`)
- **`python -m unittest discover -s backend/tests -v`:** **19/19 tests PASSED** in `1.617s` (`OK`):
  - `test_docx_ingestion.py` (`9` tests): normal DOCX paragraphs, headings/tables reading order, Unicode/symbols, multi-section headers/footers, empty rejection, corrupted rejection, renamed non-DOCX (`.xlsx`/`.pptx`/text) rejection, Strict OOXML / missing `_rels/.rels` recovery (`DATAWATCH(IEEE).docx` failure signature), and full DOCX-to-FAISS-to-graph pipeline test `[VERIFIED]`.
  - `test_routing_and_relevance.py` (`10` tests): 6-category intent classification, BM25 stopword stripping, greeting zero-call short-circuit across `compare_all_modes` and `stream_graphrag_answer`, chunk threshold + BM25 collision filtering, document-scoped cross-doc filler exclusion, graph expansion pruning of cross-doc bridge paths, tech-stack & empty-evidence prompt formatting, HTTP 400 validation across `/api/compare` + `/api/query` + `/api/query/stream`, per-mode `compare_all_modes` failure isolation (mocked failure on `graph` leaves `vector`/`hybrid` succeeding), and temp-dir document deletion + disk reload integrity parity `[VERIFIED]`.
- **Frontend Verification (`frontend/`):** `npx tsc --noEmit` + `npm run build` exited **`0`** (`1856` modules transformed; generated `dist/index.html`, `dist/assets/index-4v0svzfu.css` `26.34 kB`, `dist/assets/index-D08cQM60.js` `519.66 kB`) `[VERIFIED]`.

### 6.4 Ablation Study Matrix (Observed vs Proposed)
| Ablation Variant | Code / Benchmark Evidence Status | Key Finding or Evaluation Role |
|---|---|---|
| 1. Dense-only vs BM25-only vs Dense+BM25 RRF | **Partially Supported / Proposed Full Eval** | `/api/search/debug` exposes `dense`, `bm25`, and `hybrid` side-by-side (`cypherVectorLab`), and Experiments A/B show BM25 catching exact keywords (`KS`, `PSI`, `Subject Registration`) while Dense catches conceptual matches (`architecture`), with RRF combining both. Quantitative Recall@K/MRR remains **Proposed**. |
| 2. Vector vs Graph vs Hybrid | **Verified at Retrieval Level** | Side-by-side retrieval cleanly shows `vector` retrieving prose chunks only, `graph` retrieving entities/bridge paths only (`0` chunks), and `hybrid` combining both (`compare_all_modes`). Full answer quality scoring remains **Pending LLM quota**. |
| 3. Without vs With Query Routing & Relevance Filtering | **Verified Pre/Post Retrieval Comparison** | Pre-filter baseline (`[HISTORICAL]` earlier on `2026-12-05`) returned `30` nodes + cross-doc student registration bridge paths on `"What is KnowledgeMesh?"` (`142.3ms` hybrid) and ran full RAG+LLM on greetings. Post-filter returns `0` nodes/chunks on `"What is KnowledgeMesh?"` and `0.0ms` / `0` LLM calls on greetings (`[VERIFIED]`). |

### 6.5 Evaluation Metrics Framework
- **Actually Measured in Current Verification:** Retrieval Latency (`retrieval_ms`), Returned Chunks/Nodes/Edges counts, Intent Routing Accuracy across 22 queries, Index Consistency (`integrity_ok`), DOCX Extraction pass/rejection rate (`9/9`), Frontend Build exit code (`0`) `[VERIFIED]`.
- **Recommended for IEEE Research Paper Experiments (Not Yet Executed):** Precision@K, Recall@K, MRR, NDCG@K (retrieval); RAGAS Context Precision, Context Recall, Faithfulness, and Answer Relevance (generation — `[PLANNED]` once human/golden QA annotations and unthrottled LLM quota are prepared).

---

## 7. Historical Verification Snapshot & Discrepancy Reconciliation

| Item | Earlier State (`AUDIT_REPORT.md` / Prior Snapshot) | Current Verified State (`2026-12-05`) |
|---|---|---|
| **Test Suite** | Zero tests in repository (`[HISTORICAL]`) | `19/19` unit/integration tests in `backend/tests/` (`[VERIFIED]`) |
| **Frontend Layout** | 5 dark-theme tabs (`[HISTORICAL]`) | 8 light enterprise SaaS views (`[VERIFIED]`) |
| **DOCX Ingestion** | Failed on Strict OOXML missing transitional `officeDocument` rel (`[HISTORICAL]`) | Fixed with OOXML XML recovery (`docx_extractor.py`), `DATAWATCH(IEEE).docx` (`87` chunks) indexed cleanly (`[VERIFIED]`) |
| **FastEmbed Startup** | Synchronous HuggingFace `hf-xet` CAS client stall blocking event loop (`[HISTORICAL]`) | `HF_HUB_DISABLE_XET=1` + async `asyncio.to_thread` background warmup (`[VERIFIED]`) |
| **Document Deletion** | Stale entity vectors remained in `entities.faiss` (`[HISTORICAL]`) | Fixed: `rebuild_entities()` rebuilds `entities.faiss`; verified by unit test (`[VERIFIED]`) |
| **Primary LLM Config** | `README.md` still states `baidu/ernie-5.5-flash-preview:free` primary + lists retired fallbacks (`nvidia/nemotron-3.5-lightning:free`, `recursive/flint-v1.0:free`) | Actual code (`config.py`, `llm_client.py`) uses `google/gemma-4-26b-a4b-it:free` primary (`ernie-5.5-flash-preview`, `nemotron-3.5-super-vl`, `openrouter/free` fallbacks) (`[VERIFIED]` — **doc drift detected!**) |
| **Batch Cap & `pypdf`** | Earlier audit reported `batches[:4]` and broken `pypdf` import | Actual `ingestor.py` uses `batches[:6]` and pure `fitz` (`pymupdf`) with no `pypdf` import (`[VERIFIED]`) |
| **Neo4j & OpenRouter Quota** | Neo4j offline (`WinError 1225`); OpenRouter key invalid `401` originally, then valid key hit `54/50` `:free` daily cap | Key is valid (`is_free_tier: true`, `limit_remaining: 2`), `:free` daily requests exhausted (`54/50`), Neo4j still offline on `local_mirror` (`[VERIFIED]`) |

---

## 8. IEEE Research Paper Preparation Blueprint & Literature Survey

### 8.1 Candidate Paper Titles
- **Proposed Title:** *"KnowledgeMesh: A Hybrid Retrieval Framework Integrating Vector Search and Knowledge Graphs for Context-Aware Question Answering"*
- **Technical-Contribution Alternative:** *"KnowledgeMesh: Intent-Routed Hybrid GraphRAG with Relevance-Pruned Multi-Hop Traversal and Dual Dense-Sparse Indexing"* (highlights the actual engineering differentiators verified in code).

### 8.2 Section-by-Section IEEE Paper Guide
| IEEE Section | Content to Cover | Project Evidence & Figures/Tables |
|---|---|---|
| **Abstract & Index Terms** | Problem (naive RAG fragmentation vs noisy KG traversal), proposed architecture (`BGE-small` + `FAISS` + `BM25` + `RRF` + relevance-pruned Graph + 6-intent router), test results (`19/19` tests, `11–68ms` retrieval on `229` chunks/`183` entities). Index Terms: *Retrieval-Augmented Generation, Knowledge Graph, Hybrid Search, Reciprocal Rank Fusion, GraphRAG, Multi-Hop Reasoning*. | Corpus specs (`6.1`), Architecture summary (`2.1`). |
| **I. Introduction** | Motivation for grounding technical LLM QA; failure modes of vector-only and graph-only QA; concise 4-bullet contribution summary grounded in Section 1.4. | Figure: High-level System Architecture (Diagram 1). |
| **II. Related Work** | Chronological synthesis of Sparse IR (BM25), Dense Retrieval (DPR, BGE, FAISS), RAG/Surveys, Multi-rank Fusion (RRF), and Graph-augmented LLM QA (QA-GNN, KAPING, Microsoft GraphRAG, HybridRAG). | Table: Literature Survey Comparison (Section 8.3). |
| **III. Problem Definition & Gap** | Formalize hybrid query-to-context problem over unstructured chunks $\mathcal{C}$ and entity graph $G=(V,E)$; expose gaps: cross-document bridge leakage, numeric BM25 collisions, unrouted greetings, and non-standard OOXML failure. | Pre/post routing & leakage evidence (`Section 6.2`). |
| **IV. Proposed Methodology** | Intent classification (`query_router`), dual-tier indexing + exact cosine backfill (`vector_store`), chunk & seed gating (`rag_engine`), relevance-scored BFS + doc-coherent bridge paths (`graph_store`), grounded prompting. | Equations (`Section 4`), Pseudocode (`4.6`), Diagrams 2 & 4. |
| **V. System Architecture** | End-to-end FastAPI + React/D3-Force architecture, local NetworkX/Neo4j parity, Strict OOXML recovery, OpenRouter fallback gateway. | Diagrams 1, 3, 5, 6, 7, 8. |
| **VI. Implementation Details** | Exact hyperparameters (`chunk_size=650`, `overlap=100`, `384d` `BGE-small-en-v1.5`, `k=60`, `alpha=0.85`, `token_sort_ratio>=90`, `dense>=0.56`, `bm25>=2.0 & dense>=0.48`, `entity>=0.64/0.58`), `Compare` shared-search optimization. | Technology Table (`Section 5`). |
| **VII. Experimental Setup** | 4-doc heterogeneous technical corpus (`DATAWATCH(IEEE).docx`, prompts, `Subject Registration Final.pdf`), Windows host environment, isolation protocol. | Corpus Table (`6.1`). |
| **VIII. Results & Discussion** | Present verified retrieval latency, chunk/node isolation across all 3 modes (`Pure RAG` vs `Pure KG` vs `Hybrid`), out-of-context & collision filtering, and pre/post bridge-path cleanup. *Before journal/conference submission, run end-to-end LLM Faithfulness/Relevance scoring once OpenRouter quota resets.* | Tables in `6.2`, `6.3`, `6.4`. |
| **IX. Limitations** | Local `local_mirror` vs live Neo4j, `batches[:6]` KG cap, PDF page omission, small 4-doc evaluation corpus, external 429 quota dependency. | `Section 12`. |
| **X. Conclusion & Future Work** | Summarize hybrid efficacy + roadmap (RAGAS benchmark suite, live Neo4j cluster, reranking, auth). | `Section 12.2`. |

### 8.3 Verified Peer-Reviewed Literature Survey (10 Papers)

| # | Authors & Year | Title | Venue | Verified DOI / URL | Main Methodology & Findings | Limitations Relevant to KnowledgeMesh |
|---|---|---|---|---|---|---|
| **[1]** | Robertson & Zaragoza (2009) | *The Probabilistic Relevance Framework: BM25 and Beyond* | *Foundations and Trends in Information Retrieval*, 3(4) | `10.1561/1500000019` | Derives Okapi BM25 term-saturation and document-length normalization from the Probabilistic Relevance Framework. | Purely lexical; misses synonyms/conceptual paraphrases and structural relations. |
| **[2]** | Cormack, Clarke & Büttcher (2009) | *Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods* | *ACM SIGIR 2009*, pp. 758–759 | `10.1145/1571941.1572114` | Combines heterogeneous rankers via rank-reciprocal score $1/(60+r)$, avoiding incompatible score scales. | Rank-only fusion ignores confidence drops (motivating KnowledgeMesh's cosine backfill + floor gate). |
| **[3]** | Johnson, Douze & Jégou (2019/2021) | *Billion-Scale Similarity Search with GPUs* | *IEEE Trans. on Big Data*, 7(3), pp. 535–547 | `10.1109/TBDATA.2019.2921572` | Introduces FAISS library architectures for exact and compressed approximate vector similarity search. | Pure vector similarity ignores lexical sparsity and multi-hop symbolic graph structure. |
| **[4]** | Karpukhin et al. (2020) | *Dense Passage Retrieval for Open-Domain Question Answering* | *EMNLP 2020*, pp. 6769–6781 | `10.18653/v1/2020.emnlp-main.550` | Dual-encoder dense retrieval with inner-product search outperforming BM25 on semantic QA benchmarks. | Struggles on exact rare identifiers/acronyms compared to sparse lexical matching. |
| **[5]** | Lewis et al. (2020) | *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks* | *NeurIPS 2020* (Vol. 33) | `10.48550/arXiv.2005.11401` | Couples parametric seq2seq generators with dense non-parametric retrieval to reduce hallucinations and update facts. | Naive flat chunk retrieval struggles on multi-hop relational reasoning across documents. |
| **[6]** | Yasunaga et al. (2021) | *QA-GNN: Reasoning with Language Models and Knowledge Graphs for Question Answering* | *NAACL-HLT 2021*, pp. 535–546 | `10.18653/v1/2021.naacl-main.45` | Relevance-scores KG subgraphs conditioned on QA context and jointly reasons via GNN + LM representations. | Requires structured QA graphs & trained GNN weights rather than zero-shot enterprise document ingestion. |
| **[7]** | Baek, Aji & Saffari (2023) | *Knowledge-Augmented Language Model Prompting for Zero-Shot Knowledge Graph Question Answering* (KAPING) | *NLRSE Workshop @ ACL 2023* | `10.18653/v1/2023.nlrse-1.7` | Projects question entities into KG triples and injects linearized triples into zero-shot LLM prompts. | Depends entirely on triple completeness; lacks unstructured prose chunk backing. |
| **[8]** | Gao et al. (2023/2024) | *Retrieval-Augmented Generation for Large Language Models: A Survey* | *arXiv:2312.10997* | `10.48550/arXiv.2312.10997` | Establishes Naive, Advanced, and Modular RAG taxonomy encompassing routing, hybrid search, and grounding. | Survey taxonomy only; underscores lack of lightweight unified implementations with observable ablations. |
| **[9]** | Pan et al. (2024) | *Unifying Large Language Models and Knowledge Graphs: A Roadmap* | *IEEE Trans. on Knowledge and Data Engineering (TKDE)*, 36(7), pp. 3580–3599 | `10.1109/TKDE.2024.3352100` | Formalizes bidirectional LLM+KG unification (KG-enhanced LLMs, LLM-augmented KGs, and synergized reasoning). | Identifies entity alignment, noise pruning during retrieval, and hallucination mitigation as open challenges. |
| **[10]** | Edge et al. (2024) | *From Local to Global: A Graph RAG Approach to Query-Focused Summarization* | *arXiv:2404.16130* (Microsoft Research) | `10.48550/arXiv.2404.16130` | Extracts entity graphs, applies hierarchical Leiden clustering, and runs map-reduce over community summaries for global QFS. | High indexing/query LLM token cost via community summarization; less suited to low-latency interactive local chunk QA. |
| **[11]** | Sarmah et al. (2024) | *HybridRAG: Integrating Knowledge Graphs and Vector Retrieval Augmented Generation for Efficient Information Extraction* | *ACM ICAIF 2024* | `10.1145/3677052.3698671` | Queries VectorRAG and GraphRAG together at context level on specialized unstructured documents, beating either alone. | Evaluated on financial transcripts without pre-retrieval intent routing, BM25 cosine-backfill gating, or interactive A/B ablation UI. |
| **[12]** | Xiao et al. (2024) | *C-Pack: Packed Resources For General Chinese Embeddings* (BGE Family) | *ACM SIGIR 2024* | `10.1145/3626772.3657878` | Introduces instruction-prefixed BGE embedding training recipes enabling compact high-accuracy bi-encoders (`bge-small`). | Bi-encoder cosine alone blurs generic domain terms around `0.45–0.62`, requiring calibrated filtering/BM25 hybrid fusion. |
| **[13]** | Es et al. (2024) | *RAGAS: Automated Evaluation of Retrieval Augmented Generation* | *EACL 2024 System Demonstrations* | `10.18653/v1/2024.eacl-demo.16` | Defines reference-free automated metrics for Faithfulness, Answer Relevance, and Context Precision. | Proposed for KnowledgeMesh's future end-to-end LLM evaluation phase once generation quota is available. |

### 8.4 Defensible Research Gap & Positioning
While **HybridRAG [11]** proves combining vector and graph context improves accuracy over single pipelines and **GraphRAG [10]** targets massive community-level map-reduce summarization, practical enterprise/academic deployments face three unaddressed engineering gaps:
1. **Unfiltered hybrid context inflation:** Simply concatenating vector chunks and `k`-hop neighborhoods introduces cross-document hub leakage and single-token BM25 false positives into the LLM context window.
2. **Lack of pre-retrieval query routing & structural vs prose isolation:** Fixed pipelines trigger full indexing traversal even on conversational greetings or document-scoped requests.
3. **Opaque benchmarking:** Users lack unified tools to inspect dense vs BM25 vs RRF vs graph topology side-by-side in one reproducible interface.

**KnowledgeMesh** directly addresses these gaps with rule-based 6-intent routing, FAISS cosine backfill + document-affinity gating, relevance-scored subgraph pruning, and isolated 3-way A/B comparison sharing a single embedding/retrieval pass. *(Do NOT claim SOTA accuracy superiority over GraphRAG/HybridRAG until RAGAS benchmark experiments run on unthrottled LLM access.)*

---

## 9. VIT Major Project Report Documentation Guide

Group members writing the **Vishwakarma Institute of Technology (VIT), Pune** Major Project Report can map every template section directly to this dossier:

### Preliminary Pages Checklist
- **Title Page, Certificate, Acknowledgements:** Use team/guide placeholders in Section 11 `[UNKNOWN — team must supply names, PRNs, guide name, signatures]`.
- **Abstract (150–250 words, 1 paragraph):** Synthesize Section 1.2 + 1.3 + verified metrics (`4` documents, `229` chunks, `183` entities, `293` relationships, `384d` BGE embeddings, `19/19` automated backend tests).
- **Keywords (4–6):** Knowledge Graph, Retrieval-Augmented Generation (RAG), Hybrid Search, Reciprocal Rank Fusion, FAISS, Semantic Chunking.
- **List of Figures / List of Tables / Abbreviations:** Use the 8 Mermaid diagrams (export as SVG/PNG) and Section 5/6/8 tables; include abbreviations (`RAG`, `KG`, `FAISS`, `BM25`, `RRF`, `BGE`, `LLM`, `SSE`, `ONNX`, `OOXML`, `API`, `UI`).

### Chapter-to-Dossier Content Mapping
| VIT Report Chapter | Required Subsections | Exact Source Material in This Dossier |
|---|---|---|
| **Chapter 1: Introduction** | 1.1 Background & Basics, 1.2 Motivation, 1.3 Literature Survey (Gap, Objectives, Problem Statement), 1.4 Organization | Sections `1.1–1.4`, `8.3` (13 verified papers), `8.4`. |
| **Chapter 2: Project Planning & Management** | 2.1 SRS (Hardware/Software Reqs — note Windows Python `3.12.3`, Node/Vite, optional Neo4j RAM `512m–1G` in `docker-compose.yml`), 2.2 Process Modeling (2.2.1 Algorithms, 2.2.2 Modules, 2.2.3 Ablation Study, 2.2.4 Benchmarking), 2.3 Project Scheduling (`[UNKNOWN — team must add Gantt/dates]`) | Sections `3`, `4`, `5`, `6.2`, `6.4`. |
| **Chapter 3: Analysis & Design** | 3.1 System Architecture, 3.2 Detailed Design (DFD Level 0/1/2 derived from Pipelines 1–4, Sequence Diagram 8, ER model of `ChunkRecord` + `EntityItem` + `RelationItem`), 3.3 Database & Interface Design (FAISS/JSON/Neo4j schemas + 8 UI screens) | Sections `2.2` (all 8 Mermaid diagrams), `3.I`, `3.C`, `3.D`. |
| **Chapter 4: Methodologies** | 4.1 Proposed Approach/Algorithm, 4.2 Tools, Technologies & Libraries, 4.3 Implementation Details | Sections `3`, `4`, `5`. |
| **Chapter 5: Testing** | 5.1 Unit Testing (`19` tests across DOCX & Routing/Relevance/Deletion), 5.2 Integration Testing (22-query retrieval audit, FastAPI HTTP checks, `tsc`/`vite` build) | Section `6.3`, `6.2`. |
| **Chapter 6: Results & Discussion** | 6.1 Experimental Setup & 6.1.1 Datasets (`4`-doc corpus), 6.2 Overall Performance Comparison (`Pure RAG` vs `Pure KG` vs `Hybrid`), 6.3 Ablation Study, 6.4 Robustness (Strict OOXML, greeting bypass, BM25 collision rejection, HTTP 429 isolation), 6.5 Interpretability (`[Chunk N]` + D3-Force Canvas + Bridge Paths) | Section `6.1`, `6.2`, `6.4`, `7`. |
| **Chapter 7: Conclusion & Future Scope** | 7.1 Conclusion, 7.2 Future Scope, 7.3 Evidence of Sustainable Development Goals (SDG 4: Quality Education / accessible technical research tools; SDG 9: Industry, Innovation & Infrastructure `[INFERRED]`) | Section `12`. |
| **Back Matter & Evidence** | References (IEEE format from `8.3`), Screenshots (`[UNKNOWN — team must capture live UI screenshots]`), Plagiarism Report (`[UNKNOWN]`), Examination Photographs (`[UNKNOWN]`) | Section `8.3` + team captures. |

---

## 10. Supporting Academic Deliverables Map

Group members uploading this file to separate ChatGPT sessions can prompt directly using the mapped sections below:

| Deliverable | Prompt Reference Sections in Master Dossier |
|---|---|
| **1. Project Synopsis** | Sections `1`, `2.1`, `3`, `5`, `11` |
| **2. IEEE Research Paper** | Sections `1`, `2.2`, `4`, `5`, `6`, `8`, `12` |
| **3. VIT Major Project Report** | Sections `1` through `12` (following Chapter map in Section `9`) |
| **4. Technical Documentation** | Sections `2`, `3`, `4`, `5`, `7` |
| **5. Software Requirements Specification (SRS)** | Sections `1.2–1.4`, `3` (functional reqs), `5` (sw stack), `12` (constraints/non-functional notes) |
| **6. System Design Document (SDD)** | Sections `2.2` (Diagrams `1–8`), `3.A–I`, `4` |
| **7. Project Presentation (PPT)** | Sections `1.2–1.4`, Diagrams `1, 4, 8`, Tables in `5, 6.1, 6.2`, `12` |
| **8. Research Poster** | Sections `1.2–1.4`, Diagrams `1, 4`, Section `6.2` tables, `8.3` top 5 citations, `11` |
| **9. Project Abstract** | Sections `1.1–1.4`, `6.1`, `6.3` |
| **10. Literature Survey** | Sections `8.3`, `8.4` |
| **11. Testing & Validation Report** | Sections `6.2`, `6.3`, `7` |
| **12. Viva Questions & Answers** | Sections `3`, `4` (why RRF `k=60`, why cosine backfill, why L2 normalization, why local mirror vs Neo4j), `6.2`, `12` |
| **13. Future Scope Report** | Section `12.2` |
| **14. Individual Module Documentation** | Dedicated subsections `3.A` through `3.I` |

---

## 11. Team, Guide & Institutional Information (Placeholders)

- **Project Title:** KnowledgeMesh — Knowledge Graph + RAG Technical Intelligence System *(Proposed Paper Title in Section 8.1)*
- **Department:** Information Technology
- **Institute:** Vishwakarma Institute of Technology, Pune
- **Degree:** B.Tech.
- **Academic Year / Semester:** 2026–27 / Semester I
- **Team Member 1 (Name & PRN):** `[PLACEHOLDER — Enter Member 1 Full Name & PRN]`
- **Team Member 2 (Name & PRN):** `[PLACEHOLDER — Enter Member 2 Full Name & PRN]`
- **Team Member 3 (Name & PRN):** `[PLACEHOLDER — Enter Member 3 Full Name & PRN]`
- **Project Guide Name & Designation:** `[PLACEHOLDER — Enter Guide Name & Designation]`

### Team Responsibility Matrix (To Be Filled by Team)
| Module / Task Area | Lead Member | Supporting Member | Verification Status |
|---|---|---|---|
| Ingestion, DOCX OOXML Recovery & Chunking | `[Member Placeholder]` | `[Member Placeholder]` | `[VERIFIED]` |
| Embeddings, FAISS & BM25/RRF Vector Store | `[Member Placeholder]` | `[Member Placeholder]` | `[VERIFIED]` |
| Knowledge Graph, Pruning & Neo4j/NetworkX Sync | `[Member Placeholder]` | `[Member Placeholder]` | `[VERIFIED]` |
| Intent Routing, Hybrid RAG Engine & OpenRouter LLM | `[Member Placeholder]` | `[Member Placeholder]` | `[VERIFIED]` (`[PENDING]` live 429 reset) |
| React 19 UI, D3-Force Canvas & Compare Arena | `[Member Placeholder]` | `[Member Placeholder]` | `[VERIFIED]` |
| Testing, Benchmarking, IEEE Paper & VIT Report | `[Member Placeholder]` | `[Member Placeholder]` | `[IN PROGRESS]` |

---

## 12. Current Limitations & Future Scope

### 12.1 Verified Current Limitations `[VERIFIED]`
1. **Neo4j Offline in Current Runtime:** `bolt://localhost:7687` is unreachable locally, so graph operations execute via the in-memory NetworkX JSON mirror and a keyword-based Cypher emulator (which does not parse general `WHERE`/`RETURN` clauses).
2. **External Free-Tier LLM Rate Limit:** OpenRouter free-tier models impose a `50/day` limit (`54/50` used during audit), causing upstream `HTTP 429` errors during live non-greeting synthesis until daily reset or credit/model change.
3. **KG Extraction Document Truncation (`batches[:6]`):** `ingest_document()` caps LLM entity/relation extraction at the first `6` batches (`~27,000` characters); later sections of longer documents default to vector-only coverage unless extended.
4. **Omitted PDF Page Provenance:** `parse_uploaded_bytes()` concatenates all PDF pages cleanly into one string without preserving per-chunk `page_number` metadata.
5. **No Cross-Encoder Reranking or Post-Generation Citation Checker:** Retrieval uses RRF + thresholds without a cross-encoder reranker, and citation correctness (`[Chunk N]`) is prompt-enforced rather than verified programmatically.
6. **In-Memory Runtime Config & Missing Security Hardening:** Settings updated via `POST /api/config` are lost on restart; CORS allows `"*"`, no authentication/RBAC exists, upload sizes are uncapped, and `/api/ingest/url` lacks SSRF URL allowlists.
7. **Small Evaluation Corpus (`4` docs):** Retrieval benchmarking has only been run over `4` workspace documents (`229` chunks); statistical significance over large public QA benchmarks (HotpotQA, MuSiQue, RAGAS) has not yet been measured.

### 12.2 Proposed Future Scope `[PLANNED]`
1. **Live Neo4j Cluster & Full Native Cypher Execution:** Deploy Docker/AuraDB Neo4j 5.26 and execute native multi-hop Cypher projections cleanly without local mirror discrepancies.
2. **Automated End-to-End RAGAS & Benchmark Evaluation:** Run controlled ablation experiments across Dense-only, BM25-only, RRF, Graph-only, and Hybrid GraphRAG measuring Precision@K, Recall@K, MRR, NDCG, Faithfulness, and Answer Relevance on standardized multi-hop datasets.
3. **Cross-Encoder Reranking & Hybrid Learning:** Integrate a cross-encoder (e.g., `BAAI/bge-reranker-base`) post-RRF and neural query intent routing.
4. **Full-Document KG Extraction & Page-Level Provenance:** Remove the 6-batch ceiling via async queue ingestion and attach `page_number` / section headings onto `ChunkRecord`.
5. **Enterprise Security & Multi-Provider Support:** Add JWT/RBAC authentication, workspace tenant isolation, SSRF/file-size guards, persisted config, and multi-provider adapters (Ollama local inference, Gemini API, vLLM).
6. **Multilingual & OCR Document Parsing:** Support multilingual embeddings and OCR/table structure extraction for scanned PDFs.
