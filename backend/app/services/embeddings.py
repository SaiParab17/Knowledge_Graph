from __future__ import annotations

import logging
from typing import List, Optional
import numpy as np
import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Dual-mode embedding service:
    - Primary (default): Local ONNX fastembed (BAAI/bge-small-en-v1.5, 384d) — zero API quota burn.
    - Optional: OpenRouter Embeddings API (nvidia/nemotron-3.5-embed-8b:free).
    All output vectors are L2-normalized float32 arrays for exact cosine similarity in FAISS IndexFlatIP.
    """

    def __init__(self) -> None:
        self._local_model = None
        self._dim: int = 384

    def _get_local_model(self):
        if self._local_model is None:
            from fastembed import TextEmbedding

            logger.info("Loading local fastembed model: %s", settings.local_embedding_model)
            self._local_model = TextEmbedding(model_name=settings.local_embedding_model)
        return self._local_model

    @property
    def dimension(self) -> int:
        return self._dim

    @staticmethod
    def _normalize(arr: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return (arr / norms).astype(np.float32)

    async def embed_texts(self, texts: List[str], provider_override: Optional[str] = None) -> np.ndarray:
        if not texts:
            return np.zeros((0, self._dim), dtype=np.float32)

        provider = provider_override or settings.embedding_provider
        if provider == "openrouter" and settings.openrouter_api_key:
            try:
                vecs = await self._embed_openrouter(texts)
                self._dim = vecs.shape[1]
                return self._normalize(vecs)
            except Exception as exc:
                logger.warning("OpenRouter embedding failed (%s), falling back to local fastembed", exc)

        model = self._get_local_model()
        raw = list(model.embed(texts))
        arr = np.vstack([np.asarray(v, dtype=np.float32) for v in raw])
        self._dim = arr.shape[1]
        return self._normalize(arr)

    async def embed_query(self, query: str) -> np.ndarray:
        # BGE models perform best on asymmetric retrieval when queries carry the standard instruction prefix
        prefixed = (
            f"Represent this sentence for searching relevant passages: {query}"
            if "bge" in settings.local_embedding_model.lower() and settings.embedding_provider == "local"
            else query
        )
        vecs = await self.embed_texts([prefixed])
        return vecs[0]

    async def _embed_openrouter(self, texts: List[str]) -> np.ndarray:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{settings.openrouter_base_url}/embeddings",
                headers={
                    "Authorization": f"Bearer {settings.openrouter_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.openrouter_embedding_model,
                    "input": texts,
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            items = sorted(payload["data"], key=lambda x: x["index"])
            return np.asarray([item["embedding"] for item in items], dtype=np.float32)


embedding_service = EmbeddingService()
