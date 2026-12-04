from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import faiss
import numpy as np
from rank_bm25 import BM25Okapi

from app.config import settings
from app.models import ChunkRecord
from app.services.embeddings import embedding_service

logger = logging.getLogger(__name__)


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


class HybridVectorStore:
    """
    Dual-tier FAISS + BM25 Vector & Lexical Index:
    1. Chunk FAISS IndexFlatIP (cosine similarity over L2-normalized embeddings)
    2. Entity FAISS IndexFlatIP (semantic entity linking from query -> graph nodes)
    3. BM25Okapi lexical index over chunks
    4. Reciprocal Rank Fusion (RRF) combining dense + lexical scores
    """

    def __init__(self, data_dir: Optional[Path] = None) -> None:
        self.base_dir = (data_dir or settings.data_path) / "vector_store"
        self.base_dir.mkdir(parents=True, exist_ok=True)

        self.chunk_index_path = self.base_dir / "chunks.faiss"
        self.entity_index_path = self.base_dir / "entities.faiss"
        self.meta_path = self.base_dir / "metadata.json"

        self.dim: int = embedding_service.dimension
        self.chunk_index: faiss.IndexFlatIP = faiss.IndexFlatIP(self.dim)
        self.entity_index: faiss.IndexFlatIP = faiss.IndexFlatIP(self.dim)

        self.chunks: List[ChunkRecord] = []
        self.chunk_vectors: Optional[np.ndarray] = None

        self.entity_ids: List[str] = []
        self.entity_texts: List[str] = []
        self.entity_vectors: Optional[np.ndarray] = None

        self.documents: Dict[str, Dict[str, Any]] = {}
        self.bm25: Optional[BM25Okapi] = None

        self._load()

    def _rebuild_bm25(self) -> None:
        if not self.chunks:
            self.bm25 = None
            return
        corpus = [_tokenize(f"{c.doc_title} {c.text}") for c in self.chunks]
        self.bm25 = BM25Okapi(corpus)

    def _ensure_index_dim(self, dim: int) -> None:
        if dim != self.dim:
            self.dim = dim
            self.chunk_index = faiss.IndexFlatIP(dim)
            self.entity_index = faiss.IndexFlatIP(dim)
            self.chunk_vectors = None
            self.entity_vectors = None

    def save(self) -> None:
        faiss.write_index(self.chunk_index, str(self.chunk_index_path))
        faiss.write_index(self.entity_index, str(self.entity_index_path))
        payload = {
            "dim": self.dim,
            "chunks": [c.model_dump() for c in self.chunks],
            "entity_ids": self.entity_ids,
            "entity_texts": self.entity_texts,
            "documents": self.documents,
        }
        self.meta_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _load(self) -> None:
        if not self.meta_path.exists():
            return
        try:
            payload = json.loads(self.meta_path.read_text(encoding="utf-8"))
            self.dim = int(payload.get("dim", 384))
            self.chunks = [ChunkRecord(**c) for c in payload.get("chunks", [])]
            self.entity_ids = list(payload.get("entity_ids", []))
            self.entity_texts = list(payload.get("entity_texts", []))
            self.documents = dict(payload.get("documents", {}))

            if self.chunk_index_path.exists():
                self.chunk_index = faiss.read_index(str(self.chunk_index_path))
            else:
                self.chunk_index = faiss.IndexFlatIP(self.dim)

            if self.entity_index_path.exists():
                self.entity_index = faiss.read_index(str(self.entity_index_path))
            else:
                self.entity_index = faiss.IndexFlatIP(self.dim)

            self._rebuild_bm25()
            logger.info(
                "Loaded FAISS store: %d chunks, %d entities, dim=%d",
                self.chunk_index.ntotal,
                self.entity_index.ntotal,
                self.dim,
            )
        except Exception as exc:
            logger.error("Failed loading FAISS store (%s); starting fresh", exc)

    async def add_chunks(self, new_chunks: List[ChunkRecord], doc_meta: Dict[str, Any]) -> None:
        self.documents[doc_meta["doc_id"]] = doc_meta
        if not new_chunks:
            self.save()
            return

        texts = [f"{c.doc_title}\n{c.text}" for c in new_chunks]
        vecs = await embedding_service.embed_texts(texts)
        self._ensure_index_dim(vecs.shape[1])

        self.chunk_index.add(vecs)
        self.chunks.extend(new_chunks)
        self._rebuild_bm25()
        self.save()

    async def upsert_entities(self, entities: List[Dict[str, str]]) -> None:
        """Index canonical entities into the dedicated Entity FAISS index."""
        if not entities:
            return

        existing = {eid: idx for idx, eid in enumerate(self.entity_ids)}
        added = False
        to_embed_ids: List[str] = []
        to_embed_texts: List[str] = []

        for ent in entities:
            eid = ent["id"]
            text = f"{ent['name']} ({ent.get('type', 'Concept')}): {ent.get('description', '')}"
            if eid in existing:
                idx = existing[eid]
                if len(text) > len(self.entity_texts[idx]):
                    self.entity_texts[idx] = text
                    added = True
            else:
                to_embed_ids.append(eid)
                to_embed_texts.append(text)

        if to_embed_ids:
            vecs = await embedding_service.embed_texts(to_embed_texts)
            self._ensure_index_dim(vecs.shape[1])
            self.entity_index.add(vecs)
            self.entity_ids.extend(to_embed_ids)
            self.entity_texts.extend(to_embed_texts)
            added = True

        if added:
            self.save()

    async def search_chunks_dense(self, query_vec: np.ndarray, top_k: int = 8) -> List[Tuple[ChunkRecord, float]]:
        if self.chunk_index.ntotal == 0 or not self.chunks:
            return []
        k = min(top_k, self.chunk_index.ntotal)
        q = query_vec.reshape(1, -1).astype(np.float32)
        if q.shape[1] != self.chunk_index.d:
            return []
        scores, indices = self.chunk_index.search(q, k)
        results: List[Tuple[ChunkRecord, float]] = []
        for idx, score in zip(indices[0], scores[0]):
            if 0 <= idx < len(self.chunks):
                results.append((self.chunks[idx], float(score)))
        return results

    def search_chunks_bm25(self, query: str, top_k: int = 8) -> List[Tuple[ChunkRecord, float]]:
        if not self.bm25 or not self.chunks:
            return []
        tokens = _tokenize(query)
        if not tokens:
            return []
        scores = self.bm25.get_scores(tokens)
        ranked_indices = np.argsort(scores)[::-1][:top_k]
        results: List[Tuple[ChunkRecord, float]] = []
        for idx in ranked_indices:
            if scores[idx] > 0:
                results.append((self.chunks[int(idx)], float(scores[idx])))
        return results

    async def search_chunks_hybrid(
        self, query: str, query_vec: np.ndarray, top_k: int = 6, rrf_k: int = 60
    ) -> Dict[str, Any]:
        dense = await self.search_chunks_dense(query_vec, top_k=max(top_k * 2, 10))
        bm25 = self.search_chunks_bm25(query, top_k=max(top_k * 2, 10))

        rrf_scores: Dict[str, float] = {}
        chunk_map: Dict[str, ChunkRecord] = {}
        dense_map: Dict[str, float] = {}
        bm25_map: Dict[str, float] = {}

        for rank, (chunk, score) in enumerate(dense, start=1):
            cid = chunk.chunk_id
            chunk_map[cid] = chunk
            dense_map[cid] = score
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)

        for rank, (chunk, score) in enumerate(bm25, start=1):
            cid = chunk.chunk_id
            chunk_map[cid] = chunk
            bm25_map[cid] = score
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)

        ordered = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        fused = [
            {
                "chunk": chunk_map[cid],
                "rrf_score": round(score, 5),
                "dense_score": round(dense_map.get(cid, 0.0), 4),
                "bm25_score": round(bm25_map.get(cid, 0.0), 4),
            }
            for cid, score in ordered
        ]

        return {
            "hybrid": fused,
            "dense": [{"chunk": c, "score": round(s, 4)} for c, s in dense[:top_k]],
            "bm25": [{"chunk": c, "score": round(s, 4)} for c, s in bm25[:top_k]],
        }

    async def search_entities(self, query_vec: np.ndarray, top_k: int = 6) -> List[Tuple[str, float]]:
        if self.entity_index.ntotal == 0 or not self.entity_ids:
            return []
        k = min(top_k, self.entity_index.ntotal)
        q = query_vec.reshape(1, -1).astype(np.float32)
        if q.shape[1] != self.entity_index.d:
            return []
        scores, indices = self.entity_index.search(q, k)
        out: List[Tuple[str, float]] = []
        for idx, score in zip(indices[0], scores[0]):
            if 0 <= idx < len(self.entity_ids):
                out.append((self.entity_ids[int(idx)], float(score)))
        return out

    async def rebuild_from_chunks(self, remaining_chunks: List[ChunkRecord]) -> None:
        self.chunks = remaining_chunks
        self.chunk_index = faiss.IndexFlatIP(self.dim)
        if remaining_chunks:
            texts = [f"{c.doc_title}\n{c.text}" for c in remaining_chunks]
            vecs = await embedding_service.embed_texts(texts)
            self._ensure_index_dim(vecs.shape[1])
            self.chunk_index.add(vecs)
        self._rebuild_bm25()
        self.save()

    async def delete_document(self, doc_id: str) -> None:
        self.documents.pop(doc_id, None)
        remaining = [c for c in self.chunks if c.doc_id != doc_id]
        await self.rebuild_from_chunks(remaining)

    async def clear(self) -> None:
        self.chunks = []
        self.entity_ids = []
        self.entity_texts = []
        self.documents = {}
        self.bm25 = None
        self.chunk_index = faiss.IndexFlatIP(self.dim)
        self.entity_index = faiss.IndexFlatIP(self.dim)
        self.save()

    def stats(self) -> Dict[str, Any]:
        return {
            "total_documents": len(self.documents),
            "total_chunks": len(self.chunks),
            "faiss_chunk_vectors": int(self.chunk_index.ntotal),
            "faiss_entity_vectors": int(self.entity_index.ntotal),
            "embedding_dimension": int(self.dim),
            "embedding_provider": settings.embedding_provider,
            "embedding_model": (
                settings.local_embedding_model
                if settings.embedding_provider == "local"
                else settings.openrouter_embedding_model
            ),
        }


vector_store = HybridVectorStore()
