# KnowledgeMesh Retrieval Quality Correction Report

## 1. Executive Summary

During retrieval-only QA verification across the `3`-document corpus (`227` chunks, `201` graph entities, `257` graph edges, `384`-dim `BAAI/bge-small-en-v1.5` FAISS embeddings), unanswerable queries referencing an indexed anchor entity (such as `"What is the pricing and Kubernetes Helm chart deployment command for DataWatch Enterprise Cloud?"`) returned full retrieval payloads (`6` vector chunks, `24` graph nodes, `26–32` edges, and `5` bridge paths) instead of rejecting unindexed concepts.

Evidence-based relevance gating and lexical seed fixes were implemented in [query_router.py](file:///d:/3rd%20year/EDI/Project/edi5/backend/app/services/query_router.py), [vector_store.py](file:///d:/3rd%20year/EDI/Project/edi5/backend/app/services/vector_store.py), and [rag_engine.py](file:///d:/3rd%20year/EDI/Project/edi5/backend/app/services/rag_engine.py) without modifying the indexed corpus, FAISS indexes, embedding dimensions, or frontend UI. Post-edit regression tests pass **31/31**, and all unanswerable test queries across `vector`, `graph`, and `hybrid` modes now return `0` chunks, `0` nodes, `0` edges, `0` paths, and explicit `insufficient_evidence: true` + `missing_terms` metadata while preserving answerable, relationship, multi-hop, ambiguous, and partially answerable queries.

---

## 2. Root Causes Identified

Empirical inspection of FAISS cosine similarity scores, BM25 scores, chunk token document frequency (`df`), and graph seed selection (`check_df.py`, `inspect_scores.py`, `probe_edge_queries.py`) exposed four root causes:

1. **No Corpus-Vocabulary / Out-of-Vocabulary (OOV) Evidence Gate on Queries:**
   - `_filter_chunks()` accepted any chunk with `dense_score >= 0.56` independently of whether the core subject terms in the user's question existed anywhere in the indexed knowledge base.
   - For `"What is the pricing and Kubernetes Helm chart deployment command for DataWatch Enterprise Cloud?"`, `pricing`, `helm`, and `cloud` appeared in **0 chunks and 0 graph entities**, while `"kubernetes"` only existed once inside chunk `#31` of `DataWatch_Neo_Brutalist_Frontend_Prompt.md` under `# 23. DO NOT IMPLEMENT COMPLEX FEATURES YET`. Tangential chunks mentioning `"DataWatch"`, `"deployment"`, `"command"`, or `"kubernetes"` reached `dense_score = 0.664–0.6944`, passing `_MIN_CHUNK_DENSE_SCORE = 0.56` (compared against `0.7782–0.8653` on answerable technical/stack queries).
2. **Ubiquitous Anchor Entity Inflation:**
   - Tokens like `datawatch` (`112/227 = 49.3%` chunks), `data` (`136/227 = 59.9%`), and `drift` (`132/227 = 58.1%`) appear across a large fraction of the corpus. In `_find_lexical_graph_seeds()`, any query mentioning `"DataWatch"` received lexical score `10.0 + degree * 0.05` on the hub node `DataWatch` (`degree=57`), seeding 2-hop graph expansion across `24` unrelated UI/architecture nodes and building spurious shortest bridge paths even when the query's target topic (`pricing`, `Stripe billing`, `Oracle RAC`, `FAISS IVFPQ`, `Apollo GraphQL`) did not exist.
3. **Stopword-Named Graph Entities & Weak Single-Token Multi-Word Overlaps:**
   - `_find_lexical_graph_seeds()` matched `name_lower` against raw `question.lower()` without excluding `QUERY_STOPWORDS`, causing graph node `Are` (`id='are'`, `deg=2`) to match every question containing `"are"`.
   - Multi-word entities such as `Distribution Chart` matched single generic words (`"chart"` in `"Kubernetes Helm chart"`) when `len(overlap_tokens) == 1`.
4. **Unconstrained Entity FAISS Fallback in Pure KG (`graph` Mode):**
   - `search_entities()` frequently returns `0.65–0.70` cosine similarity on broad architectural nodes (`DataWatch`, `DataWatch Frontend`, `Data Observability`, `Monitor`) above `_MIN_ENTITY_DENSE_SCORE = 0.64`, causing `graph` mode to return `24` nodes even on unknown/out-of-domain queries like `"Explain Kubernetes Helm chart rollback strategies."`.

---

## 3. Changes Implemented

### A. [query_router.py](file:///d:/3rd%20year/EDI/Project/edi5/backend/app/services/query_router.py)
- Added `stem_token()` (conservative English plural/verb inflection normalization avoiding short prefix collisions such as `"prom"` vs `"prompt"`).
- Added `GENERIC_QUERY_FRAMING_TOKENS` and `extract_focus_tokens()` to separate concrete domain nouns/subjects from generic English framing terms (`technologies`, `features`, `developed`, `overview`, `role`, `components`, etc.).

### B. [vector_store.py](file:///d:/3rd%20year/EDI/Project/edi5/backend/app/services/vector_store.py)
- Added cached `HybridVectorStore.corpus_token_stats()` (keyed by `(len(self.chunks), len(self.entity_ids))`) returning `vocab`, `stems`, `chunk_df`, `num_chunks`, and `ubiquitous` (`df / num_chunks > 0.35` when `num_chunks >= 10`).

### C. [rag_engine.py](file:///d:/3rd%20year/EDI/Project/edi5/backend/app/services/rag_engine.py)
- Updated `_find_lexical_graph_seeds()`:
  - Ignores entity names/aliases in `QUERY_STOPWORDS` or with empty content tokens (blocks `Are`).
  - Down-weights single ubiquitous-token anchor matches (`base = 4.0` vs `10.0`).
  - Requires either `>= 2` overlapping tokens or a single non-generic, non-ubiquitous distinctive token on compact (`<= 2` word) entities.
- Added `_corpus_grounding_stats()` and `_assess_query_grounding()` combining four principled evidence gates (active when corpus has `>= 5` chunks or graph nodes):
  1. **Zero vocabulary match (`no_corpus_vocabulary_match`):** `>= 1` OOV focus term, zero grounded focus terms, and `best_dense < 0.78` and `top_entity_score < 0.78`.
  2. **Ubiquitous-anchor-only target miss (`ubiquitous_anchor_only_missing_target`):** `>= 1` OOV focus term (`oov_ratio >= 0.40`), zero non-ubiquitous grounded focus terms, and `best_dense < 0.78`.
  3. **Majority unindexed terms (`majority_terms_missing_from_corpus`):** `>= 2` OOV terms (`oov_ratio >= 0.50`) without strong multi-concept core support (`best_dense >= 0.74` and `>= 2` distinctive focus tokens co-occurring in a chunk).
  4. **Multiple missing concepts with weak evidence (`multiple_missing_concepts_weak_evidence`):** `>= 2` OOV terms combined with `best_dense < 0.74`, `strong_distinctive_dense < 0.70`, and `top_entity_score < 0.74`.
- Wired `_assess_query_grounding()` consistently through `retrieve_context()`, `run_mode_once()`, `compare_all_modes()`, and `stream_graphrag_answer()`, returning `insufficient_evidence`, `missing_terms`, and empty chunks/subgraph across `vector`, `graph`, and `hybrid` when ungrounded, while passing `missing_terms` into `_build_rag_prompt()` so both unanswerable and partially answerable prompts explicitly flag unindexed concepts.
- Refined `_select_graph_seeds()` on partially answerable queries (`missing_terms` present) to prioritize distinctive non-ubiquitous entities and require `>= 0.72` entity dense similarity (or distinctive lexical match).

---

## 4. Before-and-After Retrieval Metrics

Measured directly against the persisted `3`-document corpus (`227` chunks, `201` entities, `257` graph edges) with zero OpenRouter calls (`retrieve_context()` across `vector`, `graph`, `hybrid`):

| Query (Category) | Mode | Before (`chunks / nodes / edges / paths`) | After (`chunks / nodes / edges / paths`) | `insufficient_evidence` | `missing_terms` |
|---|---|---|---|---|---|
| `"What is the pricing and Kubernetes Helm chart deployment command for DataWatch Enterprise Cloud?"` *(Unanswerable — Known Anchor + Unindexed Topics)* | Vector / Graph / Hybrid | `6 / 0 / 0 / 0` · `0 / 24 / 26 / 5` · `6 / 24 / 32 / 5` | **`0 / 0 / 0 / 0`** across all 3 modes | **`true`** | `cloud, helm, pricing` |
| `"What is the pricing for DataWatch?"` *(Unanswerable — Ubiquitous Anchor + Missing Target)* | Vector / Graph / Hybrid | *(not isolated previously; anchor hub expanded)* | **`0 / 0 / 0 / 0`** across all 3 modes | **`true`** | `pricing` |
| `"What is the Stripe billing webhook and monthly subscription cost for DataWatch?"` *(Unanswerable — Stripe Billing)* | Vector / Graph / Hybrid | *(6 chunks `dense <= 0.6522`)* | **`0 / 0 / 0 / 0`** across all 3 modes | **`true`** | `billing, cost, stripe, subscription, webhook` |
| `"How do I configure Oracle RAC replication in DataWatch?"` *(Unanswerable — Oracle RAC)* | Vector / Graph / Hybrid | *(6 chunks `dense <= 0.6748`)* | **`0 / 0 / 0 / 0`** across all 3 modes | **`true`** | `oracle, rac, replication` |
| `"What is the FAISS IVFPQ quantization latency in DataWatch?"` *(Unanswerable — Technical Trap)* | Vector / Graph / Hybrid | *(6 chunks `dense <= 0.7214, bm25=0.04`)* | **`0 / 0 / 0 / 0`** across all 3 modes | **`true`** | `faiss, ivfpq, latency, quantization` |
| `"Does DataWatch expose an Apollo GraphQL federation gateway?"` *(Unanswerable — Architecture Trap)* | Vector / Graph / Hybrid | *(6 chunks `dense <= 0.7033`)* | **`0 / 0 / 0 / 0`** across all 3 modes | **`true`** | `apollo, federation, gateway, graphql` |
| `"Explain Kubernetes Helm chart rollback strategies."` *(Out-of-Domain Technical)* | Vector / Graph / Hybrid | *(6 chunks `dense <= 0.6846`, hub `Distribution Chart`)* | **`0 / 0 / 0 / 0`** across all 3 modes | **`true`** | `helm, rollback, strategies` |
| `"Who is Elon Musk?"` / `"What is Terraform?"` *(Unknown Entities)* | Vector / Graph / Hybrid | `0` chunks, weak entity noise | **`0 / 0 / 0 / 0`** across all 3 modes | **`true`** | `elon, musk` / `terraform` |
| `"What is the best recipe for sourdough pizza dough?"` *(Out-of-Domain)* | Vector / Graph / Hybrid | `0 / 0 / 0 / 0` | **`0 / 0 / 0 / 0`** across all 3 modes | **`true`** | `best, dough, pizza, recipe, sourdough` |
| `"Who developed DataWatch?"` *(Known Factual)* | Vector / Graph / Hybrid | `6 / 0 / 0 / 0` · `0 / 24 / 28 / 6` · `6 / 24 / 29 / 6` | **`6 / 0 / 0 / 0` · `0 / 15 / 19 / 6` · `6 / 19 / 28 / 6`** | `false` | `[]` |
| `"What is the role of Dr. Deepali Joshi?"` *(Known Entity / Person)* | Vector / Graph / Hybrid | *(preserved)* | **`1 / 0 / 0 / 0` · `0 / 4 / 4 / 0` · `1 / 19 / 32 / 6`** | `false` | `[]` |
| `"How does DataWatch perform statistical drift detection and schema consistency validation?"` *(Known Technical)* | Vector / Graph / Hybrid | `6 / 0 / 0 / 0` · `0 / 24 / 41 / 5` · `6 / 24 / 43 / 5` | **`6 / 0 / 0 / 0` · `0 / 24 / 41 / 5` · `6 / 24 / 43 / 5`** | `false` | `[]` |
| `"Explain PSI"` *(Short Concept)* | Vector / Graph / Hybrid | *(preserved)* | **`6 / 0 / 0 / 0` · `0 / 9 / 12 / 1` · `6 / 9 / 12 / 1`** | `false` | `[]` |
| `"What components and technologies does DataWatch connect to or use?"` *(Relationship)* | Vector / Graph / Hybrid | `6 / 0 / 0 / 0` · `0 / 24 / 26 / 3` · `6 / 24 / 27 / 3` | **`6 / 0 / 0 / 0` · `0 / 21 / 25 / 3` · `6 / 24 / 33 / 3`** | `false` | `[]` |
| `"How do Data Profiling and Drift Detection interact across layers in DataWatch?"` *(Multi-Hop)* | Vector / Graph / Hybrid | `6 / 0 / 0 / 0` · `0 / 24 / 41 / 6` · `6 / 24 / 41 / 6` | **`6 / 0 / 0 / 0` · `0 / 24 / 41 / 6` · `6 / 24 / 40 / 6`** | `false` | `[]` |
| `"How does it handle errors?"` *(Ambiguous Short)* | Vector / Graph / Hybrid | *(preserved)* | **`6 / 0 / 0 / 0` · `0 / 0 / 0 / 0` · `6 / 17 / 12 / 1`** | `false` | `handle` |
| `"What drift metrics does DataWatch compute, and can it export Prometheus histograms?"` *(Partially Answerable)* | Vector / Graph / Hybrid | *(preserved)* | **`6 / 0 / 0 / 0` · `0 / 23 / 42 / 3` · `6 / 24 / 45 / 3`** | `false` | `prometheus` |

---

## 5. Regression Test Results

Command executed after final edits:
```powershell
& "d:\3rd year\EDI\Project\edi5\.venv\Scripts\python.exe" -m unittest discover -s backend/tests -v
```
Result: **`Ran 31 tests in 5.600s - OK`** (`0` failures, `0` errors), including:
- `EvidenceGatingRegressionTests.test_lexical_seed_ignores_stopword_named_entities_and_single_weak_overlaps` — verifies `Are` and single weak ubiquitous overlaps (`Distribution Chart`) are excluded while `Drift Detection` and `DataWatch` match properly.
- `EvidenceGatingRegressionTests.test_unanswerable_partially_answerable_and_answerable_across_three_modes` — validates 10 queries covering factual, technical, multi-hop, ambiguous, partially answerable, unknown entity, out-of-domain, and known-anchor unanswerable traps across all 3 retrieval modes (`vector`, `graph`, `hybrid`).
- All existing DOCX ingestion (`9`), query routing & relevance (`16`), Settings validation & persistence (`2`), and Local Mirror Cypher (`2`) tests continued to pass unchanged.

---

## 6. Remaining Limitations

1. **Paraphrases Using Unseen Specific Synonyms:** If a user asks an answerable question using entirely unfamiliar technical jargon absent from both the corpus vocabulary and `GENERIC_QUERY_FRAMING_TOKENS` while scoring `< 0.78` dense cosine similarity, the OOV gate may conservatively treat the query as insufficient evidence rather than risking hallucinated context.
2. **Corpus Quality Dependency for Graph Extraction:** Existing graph nodes extracted prior to stopword pruning (such as `"Are"` in the persisted graph store) still reside in `data/graph_store/graph_mirror.json` because the existing corpus was preserved untouched; `_find_lexical_graph_seeds()` neutralizes them at query time without requiring re-ingestion.
3. **LLM Free-Tier Quota Exhaustion During QA:** Full end-to-end OpenRouter LLM text generation for these 20 benchmark queries was intentionally avoided because the free-tier key had `0` daily requests remaining; retrieval, grounding flags, and prompt construction (`_build_rag_prompt`) were verified directly in Python and unit tests.
