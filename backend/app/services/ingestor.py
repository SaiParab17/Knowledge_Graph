from __future__ import annotations

import hashlib
import io
import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

import httpx
from bs4 import BeautifulSoup
from docx import Document as DocxDocument

from app.models import ChunkRecord
from app.services.graph_store import graph_store
from app.services.llm_client import llm_client
from app.services.vector_store import vector_store

logger = logging.getLogger(__name__)


def parse_uploaded_bytes(filename: str, raw: bytes) -> Tuple[str, str]:
    """Extract clean text from PDF, DOCX, HTML, MD, TXT, JSON, or CSV."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        try:
            import fitz

            doc = fitz.open(stream=raw, filetype="pdf")
            pages = [page.get_text("text") for page in doc]
            return "\n\n".join(pages).strip(), "pdf"
        except Exception:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(raw))
            pages = [page.extract_text() or "" for page in reader.pages]
            return "\n\n".join(pages).strip(), "pdf"

    if lower.endswith(".docx"):
        docx_doc = DocxDocument(io.BytesIO(raw))
        paras = [p.text for p in docx_doc.paragraphs if p.text.strip()]
        return "\n\n".join(paras).strip(), "docx"

    if lower.endswith((".html", ".htm")):
        soup = BeautifulSoup(raw.decode("utf-8", errors="ignore"), "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        return soup.get_text(separator="\n").strip(), "html"

    ext = lower.rsplit(".", 1)[-1] if "." in lower else "txt"
    return raw.decode("utf-8", errors="ignore").strip(), ext


async def fetch_url_text(url: str) -> Tuple[str, str]:
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        resp = await client.get(url, headers={"User-Agent": "NexusGraph-Ingestor/1.0"})
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        title = (soup.title.string or url).strip() if soup.title else url
        for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
            tag.decompose()
        lines = [ln.strip() for ln in soup.get_text(separator="\n").splitlines() if len(ln.strip()) > 20]
        return title, "\n\n".join(lines[:300])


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
    Full ingestion pipeline:
    1. Semantic chunking
    2. Batched LLM Knowledge Graph triple extraction (or precomputed seed triples)
    3. Entity resolution + Neo4j / Graph Mirror MERGE
    4. Dual FAISS indexing (Chunk embeddings + Entity embeddings) + BM25 rebuild
    """
    doc_id = hashlib.sha1(f"{title}:{len(text)}:{text[:120]}".encode("utf-8")).hexdigest()[:12]
    raw_chunks = semantic_chunk_text(text, chunk_size=chunk_size, overlap=chunk_overlap)
    if not raw_chunks:
        raise ValueError("Document produced zero readable chunks.")

    all_entities: List[Dict[str, Any]] = []
    all_relations: List[Dict[str, Any]] = []
    model_used = "heuristic"

    if precomputed_graph is not None:
        all_entities = precomputed_graph.get("entities", [])
        all_relations = precomputed_graph.get("relations", [])
        model_used = "curated-seed"
    elif extract_with_llm:
        # Batch chunks into ~4500-char windows to minimize OpenRouter API requests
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

        for b in batches[:4]:  # Cap batches per document to stay respectful of free-tier rate limits
            try:
                extracted, model_used = await llm_client.extract_knowledge_graph(b, title)
                all_entities.extend(extracted.get("entities", []))
                all_relations.extend(extracted.get("relations", []))
            except Exception as exc:
                logger.warning("LLM KG extraction failed (%s), using heuristic fallback", exc)
                fb = _heuristic_fallback_triples(b, title)
                all_entities.extend(fb["entities"])
                all_relations.extend(fb["relations"])
                model_used = "heuristic-fallback"
    else:
        fb = _heuristic_fallback_triples(text, title)
        all_entities = fb["entities"]
        all_relations = fb["relations"]

    canonical_entities, new_nodes, new_edges = await graph_store.upsert_triples(
        all_entities, all_relations, doc_id=doc_id
    )

    # Link chunks to mentioned canonical entities
    chunk_records: List[ChunkRecord] = []
    for idx, c_text in enumerate(raw_chunks):
        lower_c = c_text.lower()
        linked_eids = [
            e["id"]
            for e in canonical_entities
            if e["name"].lower() in lower_c
        ]
        chunk_records.append(
            ChunkRecord(
                chunk_id=f"{doc_id}_c{idx}",
                doc_id=doc_id,
                doc_title=title,
                chunk_index=idx,
                text=c_text,
                token_estimate=max(1, len(c_text) // 4),
                entity_ids=linked_eids,
            )
        )

    doc_meta = {
        "doc_id": doc_id,
        "title": title,
        "source_type": source_type,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "chunk_count": len(chunk_records),
        "entity_count": len({e["id"] for e in canonical_entities}),
        "relation_count": len(all_relations),
        "char_count": len(text),
        "extractor_model": model_used,
    }

    await vector_store.add_chunks(chunk_records, doc_meta)
    await vector_store.upsert_entities(canonical_entities)

    return {
        **doc_meta,
        "new_graph_nodes": new_nodes,
        "new_graph_edges": new_edges,
    }
