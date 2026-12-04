# KnowledgeMesh — Enterprise Knowledge Graph + RAG Technical Intelligence System

**KnowledgeMesh** combines structured **Neo4j** multi-hop relationships with **FAISS** + **BM25** semantic retrieval and **OpenRouter LLM** synthesis via **FastAPI** and a **React + D3-Force Canvas** studio.

## Core Tech Stack
- **Knowledge Graph:** `neo4j` async Bolt driver (Cypher `MERGE`, uniqueness constraints, native 1–3 hop traversal) + persistent NetworkX mirror fallback with 1-click **Sync Neo4j**.
- **Vector & Lexical Retrieval:** Dual **FAISS `IndexFlatIP`** (384d cosine similarity for both Document Chunks and Entity Descriptions) + **BM25Okapi**, fused via **Reciprocal Rank Fusion (RRF)**.
- **Embeddings:** Local ONNX **FastEmbed (`BAAI/bge-small-en-v1.5`)** with optional OpenRouter `nvidia/nemotron-3.5-embed-8b:free`.
- **LLM Orchestration (OpenRouter):** Primary `baidu/ernie-5.5-flash-preview:free` (280B MoE, 1M context, native `structured_outputs` & `response_format`) + automatic fallback chain (`google/gemma-4-31b-it:free`, `nvidia/nemotron-3.5-super-vl:free`, `nvidia/nemotron-3.5-lightning:free`, `recursive/flint-v1.0:free`, `openrouter/free`).
- **Backend:** FastAPI + Uvicorn + SSE streaming (`sse-starlette`).
- **Frontend:** React 19 + TypeScript + Tailwind CSS v4 + interactive D3-Force HTML5 Canvas + **3-Way A/B Compare Arena** (`Pure RAG` vs `Pure Knowledge Graph` vs `KnowledgeMesh Hybrid`).

## Quick Start

### 1. Configure Environment
```bash
cp .env.example .env
# Add your OPENROUTER_API_KEY in .env
```

### 2. Optional: Start Neo4j 5.26 + APOC via Docker
```bash
docker compose up -d
```
*(If Neo4j isn't running yet, KnowledgeMesh runs on its local graph mirror and lets you sync to Neo4j anytime.)*

### 3. Install & Run
```powershell
# Backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r backend/requirements.txt

# Frontend build
cd frontend && npm install && npm run build && cd ..

# Launch KnowledgeMesh (http://127.0.0.1:8000)


.\start.ps1

pass:0XjxFr35nQTejuNZgNBsVVKX3gckGIg8w1QFUxTxDiI
```
