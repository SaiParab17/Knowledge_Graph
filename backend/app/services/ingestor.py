from __future__ import annotations

import hashlib
import io
import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

import httpx
from bs4 import BeautifulSoup

from app.models import ChunkRecord
from app.services.docx_extractor import extract_docx_text
from app.services.graph_store import graph_store
from app.services.llm_client import llm_client
from app.services.vector_store import vector_store

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {"pdf", "docx", "txt", "md", "markdown", "html", "htm", "json", "csv"}


def parse_uploaded_bytes(filename: str, raw: bytes) -> Tuple[str, str]:
    """Validate and extract clean text from PDF, DOCX, HTML, MD, TXT, JSON, or CSV."""
    if not raw or len(raw) == 0:
        raise ValueError("Uploaded file is empty (0 bytes).")

    lower = filename.strip().lower()
    if "." not in lower:
        raise ValueError("File must have a valid extension (PDF, DOCX, MD, TXT, HTML, JSON, CSV).")

    ext = lower.rsplit(".", 1)[-1]
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '.{ext}'. Supported formats: PDF, DOCX, MD, TXT, HTML, JSON, CSV."
        )

    if ext == "pdf":
        import fitz

        try:
            doc = fitz.open(stream=raw, filetype="pdf")
            pages = [page.get_text("text") for page in doc]
            extracted = "\n\n".join(pages).strip()
        except Exception as exc:
            raise ValueError(f"Failed to parse PDF '{filename}': {exc}") from exc
        if not extracted:
            raise ValueError(f"PDF '{filename}' contains no extractable text.")
        return extracted, "pdf"

    if ext == "docx":
        extracted = extract_docx_text(raw, filename)
        return extracted, "docx"

    if ext in ("html", "htm"):
        soup = BeautifulSoup(raw.decode("utf-8", errors="ignore"), "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        extracted = soup.get_text(separator="\n").strip()
        if not extracted:
            raise ValueError(f"HTML '{filename}' contains no extractable text.")
        return extracted, "html"

    # Markdown, TXT, JSON, CSV — strip UTF-8 BOM if present
    text = raw.decode("utf-8-sig", errors="replace").strip()
    if not text:
        raise ValueError(f"File '{filename}' contains no readable text.")
    normalized_ext = "md" if ext == "markdown" else ext
    return text, normalized_ext


async def fetch_url_text(url: str) -> Tuple[str, str]:
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        resp = await client.get(url, headers={"User-Agent": "KnowledgeMesh-Ingestor/1.0"})
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        title = (soup.title.string or url).strip() if soup.title else url
        for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
            tag.decompose()
        lines = [ln.strip() for ln in soup.get_text(separator="\n").splitlines() if len(ln.strip()) > 20]
        extracted = "\n\n".join(lines[:300]).strip()
        if len(extracted) < 20:
            raise ValueError("Web page did not yield enough readable text.")
        return title, extracted


def semantic_chunk_text(text: str, chunk_size: int = 650, overlap: int = 100) -> List[str]:
    """Paragraph- and sentence-aware chunker preserving semantic boundaries."""
    normalized = re.sub(r"\r\n", "\n", text).strip()
    if not normalized:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", normalized) if p.strip()]
    chunks: List[str] = []
    current = ""

    for para in paragraphs:
        if len(para) > chunk_size:
            sentences = re.split(r"(?<=[.!?])\s+", para)
            for sent in sentences:
                if len(current) + len(sent) + 1 <= chunk_size:
                    current = f"{current} {sent}".strip()
                else:
                    if current:
                        chunks.append(current)
                    tail = current[-overlap:] if overlap > 0 and len(current) > overlap else ""
                    current = f"{tail} {sent}".strip()
        elif len(current) + len(para) + 2 <= chunk_size:
            current = f"{current}\n\n{para}".strip() if current else para
        else:
            if current:
                chunks.append(current)
            tail = current[-overlap:] if overlap > 0 and len(current) > overlap else ""
            current = f"{tail}\n\n{para}".strip() if tail else para

    if current:
        chunks.append(current)
    return chunks


def _heuristic_fallback_triples(text: str, doc_title: str) -> Dict[str, Any]:
    """Lightweight regex/capitalized-phrase extraction fallback if LLM extraction is skipped or fails."""
    candidates = re.findall(r"\b(?:[A-Z][a-zA-Z0-9\-\.]+(?:\s+[A-Z][a-zA-Z0-9\-\.]+){0,2})\b", text)
    stop = {"The", "This", "That", "These", "When", "Where", "While", "However", "In", "On", "For", "With"}
    counts: Dict[str, int] = {}
    for c in candidates:
        if c not in stop and len(c) > 2:
            counts[c] = counts.get(c, 0) + 1
    top = [name for name, _ in sorted(counts.items(), key=lambda x: x[1], reverse=True)[:10]]
    entities = [{"name": name, "type": "Concept", "description": f"Key concept referenced in {doc_title}"} for name in top]
    relations = [
        {"source": top[i], "relation": "CO_OCCURS_WITH", "target": top[i + 1], "description": f"Mentioned together in {doc_title}"}
        for i in range(len(top) - 1)
    ]
    return {"entities": entities, "relations": relations}


async def ingest_document(
    title: str,
    text: str,
    source_type: str = "text",
    chunk_size: int = 650,
    chunk_overlap: int = 100,
    extract_with_llm: bool = True,
    precomputed_graph: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """
    Ordered, fault-isolated ingestion pipeline:
    1. Validation & Semantic Chunking
    2. Embedding Generation (384d) & FAISS Chunk + BM25 Indexing (committed before graph step)
    3. Entity & Relationship Extraction (LLM with non-destructive heuristic fallback on error)
    4. Graph Persistence (Neo4j / NetworkX mirror) & Entity FAISS Indexing
    5. Metadata & Chunk-Entity Linkage Persistence
    """
    cleaned = text.strip()
    if len(cleaned) < 20:
        raise ValueError("Document text is too short or empty (minimum 20 characters required).")

    doc_id = hashlib.sha1(f"{title}:{len(cleaned)}:{cleaned[:120]}".encode("utf-8")).hexdigest()[:12]
    raw_chunks = semantic_chunk_text(cleaned, chunk_size=chunk_size, overlap=chunk_overlap)
    if not raw_chunks:
        raise ValueError("Document produced zero readable chunks.")

    chunk_records = [
        ChunkRecord(
            chunk_id=f"{doc_id}_c{idx}",
            doc_id=doc_id,
            doc_title=title,
            chunk_index=idx,
            text=c_text,
            token_estimate=max(1, len(c_text) // 4),
            entity_ids=[],
        )
        for idx, c_text in enumerate(raw_chunks)
    ]

    created_at = datetime.now(timezone.utc).isoformat()
    initial_meta: Dict[str, Any] = {
        "doc_id": doc_id,
        "title": title,
        "source_type": source_type,
        "created_at": created_at,
        "chunk_count": len(chunk_records),
        "entity_count": 0,
        "relation_count": 0,
        "char_count": len(cleaned),
        "extractor_model": "pending",
        "vector_status": "indexed",
        "graph_status": "pending",
        "graph_error": None,
    }

    # Step 2: Embed & persist chunks in FAISS + BM25 first.
    # If embedding fails, nothing is persisted to vector_store or graph_store.
    await vector_store.add_chunks(chunk_records, initial_meta)

    # Step 3: Extract Knowledge Graph triples independently so LLM errors never destroy indexed vectors.
    all_entities: List[Dict[str, Any]] = []
    all_relations: List[Dict[str, Any]] = []
    model_used = "heuristic"
    graph_status = "indexed"
    graph_error: str | None = None

    if precomputed_graph is not None:
        all_entities = precomputed_graph.get("entities", [])
        all_relations = precomputed_graph.get("relations", [])
        model_used = "curated-seed"
    elif extract_with_llm:
        batch = ""
        batches: List[str] = []
        for c in raw_chunks:
            if len(batch) + len(c) > 4500 and batch:
                batches.append(batch)
                batch = c
            else:
                batch = f"{batch}\n\n{c}".strip()
        if batch:
            batches.append(batch)

        llm_errors: List[str] = []
        llm_succeeded = False
        for b in batches[:6]:
            try:
                extracted, model_used = await llm_client.extract_knowledge_graph(b, title)
                all_entities.extend(extracted.get("entities", []))
                all_relations.extend(extracted.get("relations", []))
                llm_succeeded = True
            except Exception as exc:
                err_msg = str(exc)
                logger.warning("LLM KG extraction failed for doc=%s (%s); using heuristic fallback", doc_id, err_msg)
                llm_errors.append(err_msg)
                fb = _heuristic_fallback_triples(b, title)
                all_entities.extend(fb["entities"])
                all_relations.extend(fb["relations"])

        if llm_errors:
            graph_error = llm_errors[0]
            if llm_succeeded:
                graph_status = "partial"
            else:
                graph_status = "fallback"
                model_used = "heuristic-fallback"
    else:
        fb = _heuristic_fallback_triples(cleaned, title)
        all_entities = fb["entities"]
        all_relations = fb["relations"]
        graph_status = "heuristic"

    # Step 4: Graph persistence & entity FAISS indexing
    new_nodes = 0
    new_edges = 0
    canonical_entities: List[Dict[str, str]] = []
    try:
        canonical_entities, new_nodes, new_edges = await graph_store.upsert_triples(
            all_entities, all_relations, doc_id=doc_id
        )
        await vector_store.upsert_entities(canonical_entities)
    except Exception as exc:
        logger.exception("Graph/entity persistence failed for doc=%s: %s", doc_id, exc)
        graph_status = "failed"
        graph_error = str(exc)

    # Step 5: Link chunks to canonical entities and update metadata
    chunk_entity_map: Dict[str, List[str]] = {}
    for cr in chunk_records:
        lower_c = cr.text.lower()
        chunk_entity_map[cr.chunk_id] = [
            e["id"]
            for e in canonical_entities
            if e["name"].lower() in lower_c
        ]

    final_meta_updates = {
        "entity_count": len({e["id"] for e in canonical_entities}),
        "relation_count": len(all_relations),
        "extractor_model": model_used,
        "vector_status": "indexed",
        "graph_status": graph_status,
        "graph_error": graph_error,
    }
    await vector_store.update_document_entities(doc_id, chunk_entity_map, final_meta_updates)

    return {
        **initial_meta,
        **final_meta_updates,
        "actual_chunk_count": len(chunk_records),
        "vector_indexed": True,
        "new_graph_nodes": new_nodes,
        "new_graph_edges": new_edges,
        "faiss_chunk_vectors": int(vector_store.chunk_index.ntotal),
    }
