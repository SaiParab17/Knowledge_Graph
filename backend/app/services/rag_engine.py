from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Any, AsyncGenerator, Dict, List

from app.models import QueryRequest
from app.services.embeddings import embedding_service
from app.services.graph_store import graph_store
from app.services.llm_client import llm_client
from app.services.vector_store import vector_store


def _build_rag_prompt(
    question: str,
    chunks: List[Dict[str, Any]],
    subgraph: Dict[str, Any],
    mode: str,
) -> List[Dict[str, str]]:
    chunk_lines = []
    for idx, item in enumerate(chunks, start=1):
        c = item["chunk"]
        chunk_lines.append(
            f"[Chunk {idx} | {c.doc_title} | rrf={item.get('rrf_score', 0):.4f} | vec={item.get('dense_score', 0):.3f}]\n{c.text}"
        )

    node_lines = [
        f"- {n['name']} ({n['type']}): {n.get('description') or 'Graph entity'}"
        for n in subgraph.get("nodes", [])[:25]
    ]
    edge_lines = [
        f"- ({e['source_name']}) -[:{e['type']}]-> ({e['target_name']})"
        + (f" — {e['description']}" if e.get("description") else "")
        for e in subgraph.get("edges", [])[:40]
    ]
    path_lines = [" -> ".join(p) for p in subgraph.get("paths", [])[:6]]

    context_sections = []
    if mode in ("hybrid", "vector") and chunk_lines:
        context_sections.append("### RETRIEVED VECTOR + BM25 DOCUMENT CHUNKS\n" + "\n\n".join(chunk_lines))
    if mode in ("hybrid", "graph") and (node_lines or edge_lines):
        graph_block = "### NEO4J KNOWLEDGE GRAPH SUBGRAPH\n"
        if node_lines:
            graph_block += "Entities:\n" + "\n".join(node_lines) + "\n\n"
        if edge_lines:
            graph_block += "Relationships:\n" + "\n".join(edge_lines) + "\n\n"
        if path_lines:
            graph_block += "Multi-hop Bridge Paths:\n" + "\n".join(f"- {p}" for p in path_lines)
        context_sections.append(graph_block)

    system = (
        "You are KnowledgeMesh Copilot, an Enterprise Technical Intelligence assistant combining "
        "Neo4j Knowledge Graph relationships with FAISS + BM25 semantic RAG.\n"
        "Rules:\n"
        "1. Ground your answer strictly in the context provided for the active retrieval mode.\n"
        "2. When document chunks are present, cite them inline as [Chunk 1], [Chunk 2], etc.\n"
        "3. When Knowledge Graph triples or multi-hop bridge paths are present, highlight key entities in **bold** and trace dependencies clearly.\n"
        "4. If the active mode's context lacks information, explicitly note what is missing rather than inventing facts."
    )

    user = (
        f"Retrieval Mode: {mode.upper()}\n\n"
        + ("\n\n".join(context_sections) if context_sections else "No indexed context available for this mode.")
        + f"\n\n### TECHNICAL QUESTION\n{question}"
    )

    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _find_lexical_graph_seeds(question: str) -> List[str]:
    q_lower = question.lower()
    q_tokens = set(re.findall(r"[a-z0-9_]+", q_lower))
    scored: List[tuple[str, float]] = []

    for nid, attrs in graph_store.graph.nodes(data=True):
        name = str(attrs.get("name", ""))
        name_lower = name.lower()
        aliases = [str(a).lower() for a in attrs.get("aliases", [])]
        if name_lower and name_lower in q_lower:
            scored.append((nid, 10.0 + graph_store.graph.degree(nid) * 0.1))
            continue
        if any(a in q_lower for a in aliases if a):
            scored.append((nid, 9.0))
            continue
        name_tokens = set(re.findall(r"[a-z0-9_]+", name_lower))
        overlap = len(q_tokens & name_tokens)
        if overlap > 0:
            scored.append((nid, float(overlap)))

    scored.sort(key=lambda x: x[1], reverse=True)
    return [nid for nid, _ in scored]


async def retrieve_context(req: QueryRequest) -> Dict[str, Any]:
    """
    Supports three cleanly isolated retrieval behaviors:
    - 'vector': Pure RAG (FAISS Dense + BM25 + RRF chunks only; zero graph traversal)
    - 'graph':  Pure Knowledge Graph (Entity linking + Neo4j multi-hop traversal only; zero document chunks)
    - 'hybrid': KnowledgeMesh (FAISS + BM25 RRF chunks + Neo4j 2-hop subgraph + bridge paths)
    """
    t0 = time.perf_counter()
    q_vec = await embedding_service.embed_query(req.question)

    chunks: List[Dict[str, Any]] = []
    if req.mode in ("hybrid", "vector"):
        hybrid_res = await vector_store.search_chunks_hybrid(
            req.question, q_vec, top_k=req.top_k_chunks
        )
        chunks = hybrid_res["hybrid"]

    entity_hits: List[tuple[str, float]] = []
    seed_ids: List[str] = []
    if req.mode in ("hybrid", "graph"):
        seed_ids.extend(_find_lexical_graph_seeds(req.question))
        entity_hits = await vector_store.search_entities(q_vec, top_k=req.top_k_entities)
        for eid, score in entity_hits:
            if score > 0.25 and eid not in seed_ids:
                seed_ids.append(eid)

        if req.mode == "hybrid":
            for item in chunks:
                for eid in item["chunk"].entity_ids:
                    if eid not in seed_ids:
                        seed_ids.append(eid)

        seed_ids = seed_ids[: max(req.top_k_entities, 6)]
        subgraph = await graph_store.expand_subgraph(seed_ids, hops=req.graph_hops)
    else:
        subgraph = {"seed_ids": [], "nodes": [], "edges": [], "paths": [], "cypher_used": ""}

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    serialized_chunks = [
        {
            "citation": f"Chunk {idx}",
            "chunk_id": item["chunk"].chunk_id,
            "doc_id": item["chunk"].doc_id,
            "doc_title": item["chunk"].doc_title,
            "chunk_index": item["chunk"].chunk_index,
            "text": item["chunk"].text,
            "rrf_score": item["rrf_score"],
            "dense_score": item["dense_score"],
            "bm25_score": item["bm25_score"],
            "entity_ids": item["chunk"].entity_ids,
        }
        for idx, item in enumerate(chunks, start=1)
    ]

    return {
        "retrieval_ms": elapsed_ms,
        "chunks": serialized_chunks,
        "raw_chunks": chunks,
        "subgraph": subgraph,
        "entity_hits": [{"id": eid, "score": round(sc, 4)} for eid, sc in entity_hits],
    }


async def run_mode_once(req: QueryRequest) -> Dict[str, Any]:
    ctx = await retrieve_context(req)
    messages = _build_rag_prompt(req.question, ctx["raw_chunks"], ctx["subgraph"], req.mode)
    t_llm = time.perf_counter()
    answer, model_used = await llm_client.chat_complete(messages, model=req.model)
    llm_ms = round((time.perf_counter() - t_llm) * 1000, 1)
    return {
        "mode": req.mode,
        "answer": answer,
        "model": model_used,
        "retrieval_ms": ctx["retrieval_ms"],
        "llm_ms": llm_ms,
        "chunk_count": len(ctx["chunks"]),
        "node_count": len(ctx["subgraph"].get("nodes", [])),
        "edge_count": len(ctx["subgraph"].get("edges", [])),
        "paths": ctx["subgraph"].get("paths", []),
        "chunks": ctx["chunks"],
        "subgraph": ctx["subgraph"],
    }


async def compare_all_modes(question: str, graph_hops: int = 2, top_k_chunks: int = 6, model: str | None = None) -> Dict[str, Any]:
    """Runs Vector-Only RAG, Graph-Only KG, and KnowledgeMesh Hybrid side-by-side for evaluation."""
    modes = ["vector", "graph", "hybrid"]
    tasks = [
        run_mode_once(
            QueryRequest(
                question=question,
                mode=m,
                graph_hops=graph_hops,
                top_k_chunks=top_k_chunks,
                model=model,
            )
        )
        for m in modes
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    formatted: Dict[str, Any] = {}
    for m, res in zip(modes, results):
        if isinstance(res, Exception):
            formatted[m] = {"mode": m, "error": str(res), "answer": f"Error: {res}"}
        else:
            formatted[m] = res
    return {"question": question, "results": formatted}


async def stream_graphrag_answer(req: QueryRequest) -> AsyncGenerator[str, None]:
    """Yields SSE JSON events for live pipeline trace, retrieved subgraph, tokens, and final metadata."""
    yield json.dumps({"type": "step", "stage": "embedding", "status": "running", "label": "Embedding query (384d BGE)"})
    ctx = await retrieve_context(req)

    if req.mode == "vector":
        step_label = f"Pure RAG: FAISS + BM25 ({len(ctx['chunks'])} chunks in {ctx['retrieval_ms']}ms)"
    elif req.mode == "graph":
        step_label = f"Pure KG: Neo4j {req.graph_hops}-Hop ({len(ctx['subgraph'].get('nodes', []))} nodes, {len(ctx['subgraph'].get('edges', []))} edges in {ctx['retrieval_ms']}ms)"
    else:
        step_label = f"KnowledgeMesh Hybrid ({len(ctx['chunks'])} chunks + {len(ctx['subgraph'].get('nodes', []))} nodes in {ctx['retrieval_ms']}ms)"

    yield json.dumps({
        "type": "step",
        "stage": "retrieval",
        "status": "done",
        "label": step_label,
    })

    yield json.dumps({
        "type": "context",
        "retrieval_ms": ctx["retrieval_ms"],
        "chunks": ctx["chunks"],
        "subgraph": ctx["subgraph"],
        "entity_hits": ctx["entity_hits"],
    })

    messages = _build_rag_prompt(req.question, ctx["raw_chunks"], ctx["subgraph"], req.mode)
    if req.history:
        trimmed = req.history[-4:]
        messages = [messages[0], *trimmed, messages[1]]

    yield json.dumps({"type": "step", "stage": "synthesis", "status": "running", "label": "Streaming OpenRouter LLM synthesis"})

    t_llm = time.perf_counter()
    model_used = req.model or "openrouter"
    try:
        async for ev in llm_client.stream_chat(messages, model=req.model):
            if ev["type"] == "model":
                model_used = ev["model"]
                yield json.dumps({"type": "model", "model": model_used})
            elif ev["type"] == "token":
                yield json.dumps({"type": "token", "text": ev["text"]})
    except Exception as exc:
        yield json.dumps({"type": "error", "message": str(exc)})
        return

    llm_ms = round((time.perf_counter() - t_llm) * 1000, 1)
    yield json.dumps({"type": "done", "model": model_used, "llm_ms": llm_ms, "retrieval_ms": ctx["retrieval_ms"]})
