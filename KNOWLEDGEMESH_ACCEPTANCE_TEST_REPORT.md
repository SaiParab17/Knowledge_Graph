# KnowledgeMesh — Final Application Acceptance Test Report

**Report Date:** 2026-12-05  
**Environment Audited:** `http://127.0.0.1:8000` (FastAPI `1.1.0` + Uvicorn `0.55.0` serving `frontend/dist/` on Windows, Python `3.12.3`)  
**Active Persisted Corpus During Acceptance:** `1` document (`DATAWATCH(IEEE).docx`), `87` chunks (`87` FAISS `IndexFlatIP` `384d` vectors), `85` entities (`85` FAISS vectors), `131` edges, `integrity_ok: true` *(unchanged and verified intact at end of acceptance testing)*.

---

## 1. Overall Application Status

**Conditional Acceptance — READY FOR LOCAL DEMONSTRATION (`PASS WITH EXTERNAL SERVICE CAVEATS`).**

- **Core Application Stack:** All local RAG, Hybrid GraphRAG, ingestion, persistence, Compare Retrieval, SSE streaming, citation attribution, and OpenRouter LLM fallback pipelines passed automated, scripted, and live HTTP acceptance checks with zero database/index corruption.
- **External / Environment Caveats:**
  1. **Neo4j Bolt (`bolt://localhost:7687`) is offline** (`WinError 1225`); graph persistence and traversal run via the **NetworkX + JSON Local Mirror** (`local_mirror`), **not** a live Neo4j instance.
  2. **Automated Browser UI Clicking (`Chrome DevTools`) was blocked** (`DevToolsActivePort` missing); UI verification rests on TypeScript compilation (`tsc -b`), Vite production bundle build, source inspection of all 8 components, live HTTP API testing, and observed interactive server logs (`task-836.log`).

---

## 2. Feature-Wise Testing Results

| Feature / Page | Inspection & Test Method | Outcome | Observed Notes |
|---|---|---|---|
| **Dashboard (`Dashboard.tsx`)** | Code audit + API contract check (`/api/status`, `/api/graph`, `/api/documents`) | **PASS** | Renders `Documents`, `Entities`, `Relationships`, `Indexed Chunks`, recent documents table with accurate `Indexed` / `Vectors OK` / `Graph Failed` status badges, SVG top-16 node preview, and service cards. |
| **Explore & Copilot (`ChatCopilot.tsx`)** | Live SSE `/api/query/stream` (`Q01`, `Q04`, `AcceptanceProbe.md`, greeting) | **PASS** | Streams `step` -> `context` -> `model` -> `token` -> `done` cleanly; renders entity chips, expandable `[Chunk N]` cards, RRF/Dense/BM25 scores, and bridge paths; greeting `"hi"` skips retrieval/LLM (`0.0ms`). |
| **Ingest Studio (`IngestStudio.tsx`)** | Live HTTP upload/delete (`AcceptanceProbe.md`) + 9-format parser script | **PASS** | Validated `PDF`, `DOCX`, Strict OOXML `DOCX`, `MD`/`markdown`, `TXT`, `HTML`, `JSON`, `CSV`; rejects empty/corrupt/unsupported files; preserves user corpus cleanly on single-doc delete. *(`url` ingest toggle fixed cleanly.)* |
| **Knowledge Graph (`KnowledgeGraphCanvas.tsx`)** | Code inspection + live `/api/graph` & `/api/graph/node/{id}` | **PARTIALLY VERIFIED** *(UI bugs found)* | Canvas force simulation, search, entity/relation filters, and Node Inspector endpoints work; however, `containerRef` targets outer card height including toolbar (minor aspect distortion) and dense edge labels can overlap at zoom `k > 0.88` (see Section 4). |
| **Compare Retrieval (`ArenaCompare.tsx`)** | Live `POST /api/compare` (`Q13` Multi-Hop, `Q16` Comparison, greeting `"hi"`, error test) | **PASS** *(minor UI gap noted)* | All 3 panels (`Pure RAG`, `Pure KG`, `Hybrid`) run in strict isolation (`vector` 0 nodes; `graph` 0 chunks; `hybrid` both), display accurate `retrieval_ms`/`llm_ms`, isolate per-mode errors, and guard stale `historicalData` behind an explicit toggle. *Minor UI observation: Pure KG panel shows node/edge count badges + answer/paths, without listing node names when `paths` is empty.* |
| **Query Lab (`CypherVectorLab.tsx`)** | Live `/api/cypher` & `/api/search/debug` checks + code inspection | **PARTIALLY VERIFIED** *(Local Mirror limitation)* | `FAISS + BM25 + RRF + Entity` score debugger returns exact scores. `run_cypher` on **Local Mirror** is a keyword emulator ignoring `WHERE` filters (real Cypher requires live Neo4j). |
| **LLM & Stack (`ArchitectureLab.tsx`)** | Code audit + live `/api/status` OpenRouter quota telemetry | **PASS** | Displays real OpenRouter daily free quota (`used`/`limit`/`remaining`), active LLM, embedding dimension (`384d`), FAISS counts, and Neo4j/Mirror state. |
| **Settings (`Settings.tsx`)** | Code audit + `/api/config` contract verification | **PARTIALLY VERIFIED** | Tests Neo4j connections & switches runtime model/embeddings; **settings reset on server restart** (stored in memory only, not persisted to `.env`). |
| **OpenRouter Integration (`llm_client.py`)** | Live completions, streaming, JSON KG extraction + 6 mocked error tests | **PASS** | Primary `google/gemma-4-26b-a4b-it:free`, Fallback #1 `baidu/ernie-5.5-flash-preview:free`, and Fallback #2 `nvidia/nemotron-3.5-super-vl:free` all generated real live responses; `401` aborts immediately; daily `429` short-circuits `:free` retries. |

---

## 3. Retrieval Evaluation Results (22-Question Benchmark Dataset)

All `22` questions (`3` Direct Factual, `3` Technical, `3` Entity, `3` Relationship, `3` Multi-Hop, `3` Comparison, `2` Out-of-Context, `2` Unanswerable) were executed across all `3` retrieval modes (`66` retrieval evaluations) on the active `DATAWATCH(IEEE).docx` corpus (`87` chunks, `85` nodes, `131` edges). **Live OpenRouter LLM synthesis** was additionally executed end-to-end on `8` representative questions covering all 8 categories (`19/50` free daily requests remaining immediately after the live suite; `14/50` remaining at final `/api/status` check).

### 3.1 Retrieval Matrix (`retrieve_context()` Across All 22 Questions)

| ID | Category | Routed Intent | Pure RAG (`vector`) | Pure KG (`graph`) | Hybrid (`hybrid`) | Grounding / Relevance Assessment |
|---|---|---|---|---|---|---|
| **Q01** | Direct Factual | `document_question` | `6` ch / `21.3ms` | `17` n, `24` e, `6` p / `45.9ms` | `6` ch + `24` n (`42` e) / `38.9ms` | **Relevant** (evaluated live via SSE: exact 5 test datasets + `[Chunk 4]` citation) |
| **Q02** | Direct Factual | `technical_question` | `6` ch / `15.3ms` | `20` n, `31` e, `6` p / `31.8ms` | `6` ch + `22` n (`34` e) / `38.9ms` | **Relevant** (`Drift Detection`, `Statistical Drift Detection Layer`, `Drift Finding`) |
| **Q03** | Direct Factual | `document_question` | `6` ch / `16.9ms` | `14` n, `22` e, `6` p / `36.7ms` | `6` ch + `15` n (`24` e) / `40.0ms` | **Relevant** (`Data Pipeline Monitoring`, `End-to-End System Workflow`) |
| **Q04** | Technical | `technical_question` | `6` ch / `17.5ms` | `16` n, `22` e, `6` p / `33.3ms` | `6` ch + `17` n (`30` e) / `37.1ms` | **Relevant** (evaluated live via SSE: exact 5 logical layers + `[Chunk 1]`) |
| **Q05** | Technical | `technical_question` | `6` ch / `16.3ms` | `23` n, `39` e, `6` p / `39.4ms` | `6` ch + `24` n (`41` e) / `41.1ms` | **Relevant** (`Quality Violation`, `Schema Difference`, `Data Quality Rules`) |
| **Q06** | Technical | `technical_question` | `6` ch / `16.3ms` | `19` n, `28` e, `6` p / `40.8ms` | `6` ch + `23` n (`38` e) / `41.1ms` | **Relevant** (`Statistical Drift Detection Layer`, `Drift Finding`) |
| **Q07** | Entity | `entity_question` | `6` ch / `14.2ms` | `14` n, `21` e, `6` p / `36.8ms` | `6` ch + `16` n (`29` e) / `44.5ms` | **Relevant** (`Data Pipeline Monitoring`, `Data Quality`, `Monitoring History`) |
| **Q08** | Entity | `entity_question` | `6` ch / `16.0ms` | `15` n, `22` e, `5` p / `34.7ms` | `6` ch + `15` n (`25` e) / `38.5ms` | **Relevant** (evaluated live via `/api/query`: grounded `[Chunk 1]`) |
| **Q09** | Entity *(PSI)* | `entity_question` | `0` ch / `16.0ms` | `0` n, `0` e / `14.9ms` | `0` ch + `0` n / `15.5ms` | **Accurate Rejection** (PSI is absent from `DATAWATCH(IEEE).docx`; 0 false matches) |
| **Q10** | Relationship | `relationship_question` | `6` ch / `15.3ms` | `24` n, `34` e, `6` p / `36.5ms` | `6` ch + `24` n (`34` e) / `40.6ms` | **Relevant** (evaluated live via `/api/query` Gemma 4: traces indirect connection cleanly) |
| **Q11** | Relationship | `relationship_question` | `6` ch / `19.5ms` | `24` n, `44` e, `6` p / `41.1ms` | `6` ch + `24` n (`45` e) / `42.6ms` | **Relevant** (`Data Profiling`, `Data Quality Rules`, `Data Validation`) |
| **Q12** | Relationship | `relationship_question` | `6` ch / `15.1ms` | `24` n, `42` e, `6` p / `32.7ms` | `6` ch + `24` n (`44` e) / `33.4ms` | **Relevant** (`Monitoring and Storage Layer` + connected quality/profiling nodes) |
| **Q13** | Multi-Hop | `relationship_question` | `6` ch / `18.7ms` | `24` n, `34` e, `6` p / `38.4ms` | `6` ch + `24` n (`34` e) / `41.8ms` | **Relevant** (evaluated live via `/api/compare`: all 3 modes succeeded & traced layer flow) |
| **Q14** | Multi-Hop | `technical_question` | `6` ch / `18.0ms` | `21` n, `32` e, `6` p / `34.3ms` | `6` ch + `22` n (`35` e) / `44.4ms` | **Relevant** (`Drift Detection`, `Statistical Drift Detection Layer`, `Gama et al.`) |
| **Q15** | Multi-Hop | `technical_question` | `6` ch / `19.5ms` | `14` n, `18` e, `4` p / `42.3ms` | `6` ch + `17` n (`28` e) / `38.9ms` | **Relevant** (`Sculley et al.`, `Concept Drift`, `Machine Learning`, `Data Pipeline`) |
| **Q16** | Comparison | `relationship_question` | `6` ch / `17.6ms` | `14` n, `21` e, `6` p / `37.0ms` | `6` ch + `16` n (`24` e) / `37.2ms` | **Grounded Honesty** (evaluated live via `/api/compare`: all 3 modes confirmed KS supported & explicitly stated PSI is missing from corpus) |
| **Q17** | Comparison | `relationship_question` | `6` ch / `17.0ms` | `24` n, `40` e, `6` p / `40.1ms` | `6` ch + `24` n (`40` e) / `37.7ms` | **Relevant** (`Current Dataset`, `Data Quality Rules`, `Drift Detection`) |
| **Q18** | Comparison | `relationship_question` | `6` ch / `16.0ms` | `19` n, `37` e, `6` p / `82.2ms` | `6` ch + `21` n (`41` e) / `40.8ms` | **Relevant** (`Data Validation`, `Statistical Drift Detection Layer`) |
| **Q19** | Out-of-Context | `out_of_context` | `0` ch / `15.4ms` | `0` n, `0` e / `16.1ms` | `0` ch + `0` n / `17.2ms` | **Accurate Exclusion** (evaluated live via `/api/query`: zero chunks, polite out-of-scope notice) |
| **Q20** | Out-of-Context | `out_of_context` | `0` ch / `15.5ms` | `0` n, `0` e / `15.8ms` | `0` ch + `0` n / `16.8ms` | **Accurate Exclusion** (`2022` BM25 collision blocked by `reconstruct()` cosine gate) |
| **Q21** | Unanswerable | `entity_question` | `0` ch / `12.6ms` | `0` n, `0` e / `13.4ms` | `0` ch + `0` n / `14.4ms` | **Accurate Exclusion** (KnowledgeMesh absent from indexed corpus) |
| **Q22** | Unanswerable | `entity_question` | `6` ch / `19.5ms` | `16` n, `23` e, `6` p / `37.8ms` | `6` ch + `20` n (`30` e) / `39.8ms` | **Zero Hallucination** (evaluated live via `/api/query`: retrieved DataWatch context, explicitly stated GPU VRAM & training cost are *not specified*) |

### 3.2 Live OpenRouter Synthesis Summary (`8` Representative Questions + Upload Cycle)
- **Groundedness & Citations:** `100%` of inspected live answers (`Q01`, `Q04`, `Q08`, `Q10`, `Q13`, `Q16`, `Q19`, `Q22`, `AcceptanceProbe.md`) cited matching `[Chunk N]` labels or entity subgraphs and strictly refused to hallucinate missing specs (`PSI` in `Q16`, `GPU VRAM/cost` in `Q22`, recipes in `Q19`).
- **Hallucinations Observed:** **Zero** unsupported claims or fabricated entities observed across all live test outputs.

---

## 4. Identified Bugs (UI, Edge Cases & Incomplete Behaviors)

1. **`KnowledgeGraphCanvas.tsx` Toolbar Height Included in Canvas Pixel Sizing (`Medium` — UI Layout):**
   - `containerRef` (`line 490`) wraps the entire card (toolbar + canvas wrapper), whereas `canvas` fills only the `flex-1` sub-container (`line 562`). `canvas.width/height` reads `container.clientHeight` instead of the canvas element's parent height, causing vertical aspect discrepancy when the filter toolbar wraps.
2. **`KnowledgeGraphCanvas.tsx` Continuous Idle `requestAnimationFrame` + Edge Label Overlap (`Low–Medium` — UI Readability & CPU):**
   - `render()` schedules `requestAnimationFrame(render)` indefinitely (`line 379`) even after `d3-force` converges (`alpha == 0`), keeping idle GPU/CPU busy, and renders every edge's relationship label at the exact segment midpoint when `k > 0.88`, causing label overlap on parallel/dense edges.
3. **`ArenaCompare.tsx` Pure KG Panel Omits Retrieved Entity List When `paths` Is Empty (`Low` — UI UX):**
   - Pure KG (`vector`=`0` chunks) hides `Retrieved Sources` (`res.chunks` empty), so if a 1-seed query has `paths=[]`, users see `Nodes: N` badge counts in the header without an inline expandable list of retrieved graph entity names inside the panel body.
4. **`graph_store.py` `run_cypher()` Local Mirror Ignores Cypher `WHERE` Clauses (`Medium` — Functional Parity):**
   - Offline emulator evaluates keyword presence (`"match"`, `"-["`, `"count"`) rather than Cypher `WHERE` predicates, returning generic rows even for filtered Cypher queries.
5. **Runtime Config Changes Lost on Restart (`Medium` — Config Persistence):**
   - `POST /api/config` (`Settings` / `LLM & Stack`) updates in-memory `settings` only; switching model or embedding provider reverts to `.env` after server restart.
6. **`ingestor.py` Deprecated `fitz` Import & Discarded PDF Page Numbers (`Low`):**
   - PyMuPDF emits `FutureWarning: The 'fitz' API is deprecated` (`use import pymupdf`), and multi-page PDF page numbers are discarded upon joining text.

---

## 5. Performance Observations

- **Retrieval Speed:** Local `retrieve_context()` completes in **`12.6–21.3ms`** (Pure RAG), **`13.4–82.2ms`** (Pure KG), and **`14.4–44.5ms`** (Hybrid).
- **LLM Synthesis Speed (OpenRouter Free Tier):** Observed latencies ranged from **`3.3s–10.2s`** on `baidu/ernie-5.5-flash-preview:free` and `nvidia/nemotron-3.5-super-vl:free` up to **`20.2s–39.1s`** on `google/gemma-4-26b-a4b-it:free` / dense multi-hop compare synthesis (with frequent upstream `429` triggering ~`0.3s–0.5s` fallback failover).
- **Scalability Bottlenecks Noted in Code:**
  - `_compute_analytics()` runs PageRank + Label Propagation on the full graph on every `expand_subgraph()` query (`graph_store.py:558`).
  - `delete_document()` rebuilds `IndexFlatIP` by re-embedding all remaining chunks and entities (`O(N)`).
  - LLM KG extraction caps at `batches[:6]` (`~27,000` chars) to avoid free-tier quota saturation on large files.

---

## 6. Security and Reliability Observations

- **API Keys / Credentials Safety:** Verified safe — `.env` secrets are never hardcoded, returned to frontend, or leaked in error messages (`_extract_error_detail()` masks `openrouter_api_key`).
- **Reliability Fixes Verified:** OpenRouter daily limit (`free-models-per-day`) short-circuits remaining `:free` retries; SSE `{"error": ...}` frames are properly trapped; `DELETE /api/documents/{missing}` returns `404` without pointless re-embedding; upload endpoint enforces a `25 MB` cap.
- **Deployment Security Gaps (Acceptable for Localhost Only):** Zero authentication/RBAC, wildcard `CORSMiddleware` (`allow_origins=["*"]`), and unrestricted URL fetching in `/api/ingest/url` (`fetch_url_text()` lacks private/loopback IP SSRF guards).

---

## 7. Unverified Components (Explicitly Separated)

1. **Verified End-to-End:**
   - Backend `25/25` unit/regression suite (`test_docx_ingestion.py` + `test_routing_and_relevance.py`).
   - Frontend `tsc -b && vite build` compilation & HTTP `200` static bundle serving.
   - All 9 file extraction formats + 5 invalid file rejections.
   - `22`-question × `3`-mode (`66` runs) retrieval matrix + `8` representative live OpenRouter LLM syntheses + full temporary document upload-extract-stream-delete lifecycle + server restart persistence (`integrity_ok: true`).
2. **Partially Verified:**
   - **Frontend Interactive UI Rendering (8 Views):** Verified via TypeScript build, source audit, API contract testing, and server logs from interactive sessions (`19:51–19:59`), **not** via automated Chrome DevTools DOM/visual screenshot traversal (DevTools port unavailable).
   - **Query Lab Cypher Console & Settings Persistence:** Tested on **Local Mirror** (`backend="local_mirror"`); Settings in-memory update tested by contract inspection rather than cross-restart persistence (known in-memory design).
3. **Unverified (External Dependencies Missing):**
   - **Native Neo4j Database (`bolt://localhost:7687`):** Offline throughout audit (`WinError 1225`); Cypher `MERGE` writes, `Sync Neo4j`, uniqueness constraints, and native Neo4j multi-hop traversal were **not** verified against a running Neo4j server.
   - **OpenRouter Cloud Embeddings (`nvidia/nemotron-3.5-embed-8b:free`):** Model presence verified in `/api/v1/embeddings/models`, live embedding vector generation & dimension compatibility untouched (`EMBEDDING_PROVIDER=local` active).

---

## 8. Recommended Fixes Prioritized by Severity

1. **[P0 — Security, Before LAN/Cloud Hosting]** Restrict `allow_origins` in `main.py`, add API authentication middleware, and add private/loopback IP SSRF validation to `fetch_url_text()` (`ingestor.py`).
2. **[P1 — UI Correctness]** Move `containerRef` in `KnowledgeGraphCanvas.tsx` from the outer `km-card` wrapper to the inner `flex-1` canvas container (`line 562`) and pause `requestAnimationFrame` when `sim.alpha() < 0.005` and idle.
3. **[P1 — Functional Clarity]** Improve `run_cypher()` offline mirror (`graph_store.py`) to honor basic property filters or show an explicit banner in **Query Lab** listing supported offline patterns; display retrieved entity chips inside Pure KG comparison cards in `ArenaCompare.tsx`.
4. **[P2 — Performance & Provenance]** Cache PageRank/community analytics (`_compute_analytics`) until graph mutation, switch FAISS to `IndexIDMap2` for $O(1)$ delete, replace `import fitz` with `import pymupdf`, and attach PDF page numbers to `ChunkRecord`.

---

## 9. Final Readiness Assessment

- **Local Academic / Capstone Demonstration Readiness:** **APPROVED (Ready Now).** The live application at `http://127.0.0.1:8000` delivers fast, accurate, non-hallucinating Pure RAG, Pure KG (Local Mirror), and Hybrid GraphRAG responses with verified OpenRouter key failover (`14/50` daily free requests remaining at final check) and intact FAISS/graph persistence (`1` document, `87` chunks, `85` nodes, `131` edges).
- **Production / Native-Neo4j Multi-User Readiness:** **Pending Infrastructure & Hardening** — requires launching Neo4j (`docker compose up -d`), persisting configuration, and adding P0 auth/SSRF/CORS controls.
