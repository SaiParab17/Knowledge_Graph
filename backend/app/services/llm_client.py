from __future__ import annotations

import json
import logging
import re
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


MODEL_PROFILES: List[Dict[str, Any]] = [
    {
        "id": "baidu/ernie-5.5-flash-preview:free",
        "name": "ERNIE 5.5 Flash Preview",
        "params": "280B MoE",
        "context": 1024000,
        "structured_outputs": True,
        "role": "Primary Default (Recommended)",
        "verdict": "Chosen",
        "reason": (
            "1M context window, native structured_outputs + response_format, 2.6s median latency in live probing, "
            "clean non-empty JSON triples without burning completion budget on hidden CoT, and zero upstream 429 throttling."
        ),
    },
    {
        "id": "google/gemma-4-31b-it:free",
        "name": "Gemma 4 31B Instruct",
        "params": "30.7B Dense",
        "context": 262144,
        "structured_outputs": False,
        "role": "Fallback #1",
        "verdict": "Fallback",
        "reason": (
            "Strong 31B reasoning & multimodal density, but its shared free-tier upstream frequently returns HTTP 429 "
            "rate-limit errors under bursty GraphRAG indexing."
        ),
    },
    {
        "id": "nvidia/nemotron-3.5-super-vl:free",
        "name": "Nemotron 3.5 Super VL",
        "params": "120B Total / 12B Active MoE",
        "context": 1000000,
        "structured_outputs": True,
        "role": "Fallback #2",
        "verdict": "Fallback",
        "reason": (
            "Huge 1M context and structured_outputs, but defaults to verbose internal reasoning tokens that can exhaust "
            "short max_tokens budgets and leave content empty unless reasoning is suppressed or given large token limits."
        ),
    },
    {
        "id": "nvidia/nemotron-3-ultra-550b-a55b:free",
        "name": "Nemotron 3 Ultra 550B",
        "params": "550B Total / 55B Active MoE",
        "context": 1000000,
        "structured_outputs": False,
        "role": "Heavy Reasoning Alternative",
        "verdict": "Not Default",
        "reason": (
            "Massive reasoning model, but lacks native response_format / structured_outputs enforcement in OpenRouter "
            "parameters, making automated Neo4j triple JSON extraction brittle."
        ),
    },
    {
        "id": "recursive/flint-v1.0:free",
        "name": "Recursive Flint v1.0",
        "params": "40B Total / 2.5B Active MoE",
        "context": 262144,
        "structured_outputs": False,
        "role": "Fallback #3",
        "verdict": "Not Default",
        "reason": "Specialized mainly for coding-agent loops with only 2.5B active params—weaker entity/relation recall on prose.",
    },
    {
        "id": "liquid/lfm-3-1.7b:free",
        "name": "Liquid LFM-3 1.7B",
        "params": "1.7B",
        "context": 262144,
        "structured_outputs": True,
        "role": "Ultra-light Edge",
        "verdict": "Rejected",
        "reason": "Too small (1.7B) for multi-hop GraphRAG synthesis and nuanced coreference/entity extraction.",
    },
]


def _extract_json_block(text: str) -> Optional[Dict[str, Any]]:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Remove trailing commas before closing brackets
        repaired = re.sub(r",\s*([}\]])", r"\1", cleaned)
        try:
            return json.loads(repaired)
        except json.JSONDecodeError:
            return None


class OpenRouterClient:
    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "NexusGraph GraphRAG Studio",
        }

    def _model_chain(self, preferred: Optional[str] = None) -> List[str]:
        chain: List[str] = []
        for m in [preferred or settings.openrouter_model, *settings.fallback_model_list]:
            if m and m not in chain:
                chain.append(m)
        return chain

    async def chat_complete(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 3500,
        json_mode: bool = False,
    ) -> Tuple[str, str]:
        """Returns (content, model_used) with automatic fallback across OpenRouter models."""
        last_error: Optional[str] = None
        async with httpx.AsyncClient(timeout=60.0) as client:
            for candidate in self._model_chain(model):
                payload: Dict[str, Any] = {
                    "model": candidate,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "reasoning": {"enabled": False}
                    if "ernie" in candidate or "lightning" in candidate or "super-vl" in candidate
                    else {"effort": "low", "exclude": True},
                }
                if json_mode and candidate in {
                    "baidu/ernie-5.5-flash-preview:free",
                    "nvidia/nemotron-3.5-super-vl:free",
                    "google/gemma-4-31b-it:free",
                    "google/gemma-4-26b-a4b-it:free",
                }:
                    payload["response_format"] = {"type": "json_object"}

                try:
                    resp = await client.post(
                        f"{settings.openrouter_base_url}/chat/completions",
                        headers=self._headers(),
                        json=payload,
                    )
                    if resp.status_code != 200:
                        last_error = f"{candidate} HTTP {resp.status_code}: {resp.text[:200]}"
                        logger.warning("OpenRouter fallback triggered: %s", last_error)
                        continue
                    data = resp.json()
                    msg = data["choices"][0]["message"]
                    content = (msg.get("content") or "").strip()
                    if not content:
                        last_error = f"{candidate} returned empty content"
                        logger.warning("OpenRouter fallback triggered: %s", last_error)
                        continue
                    return content, data.get("model", candidate)
                except Exception as exc:
                    last_error = f"{candidate}: {exc}"
                    logger.warning("OpenRouter request failed: %s", last_error)

        raise RuntimeError(f"All OpenRouter models failed. Last error: {last_error}")

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.25,
        max_tokens: int = 3500,
    ) -> AsyncGenerator[Dict[str, str], None]:
        """Streams delta tokens with automatic fallback if primary fails before first token."""
        last_error = ""
        async with httpx.AsyncClient(timeout=90.0) as client:
            for candidate in self._model_chain(model):
                payload: Dict[str, Any] = {
                    "model": candidate,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "stream": True,
                    "reasoning": {"enabled": False}
                    if "ernie" in candidate or "lightning" in candidate or "super-vl" in candidate
                    else {"effort": "low", "exclude": True},
                }

                try:
                    async with client.stream(
                        "POST",
                        f"{settings.openrouter_base_url}/chat/completions",
                        headers=self._headers(),
                        json=payload,
                    ) as resp:
                        if resp.status_code != 200:
                            body = await resp.aread()
                            last_error = f"{candidate} HTTP {resp.status_code}: {body.decode(errors='ignore')[:200]}"
                            logger.warning("Stream fallback: %s", last_error)
                            continue

                        yielded_any = False
                        async for line in resp.aiter_lines():
                            if not line.startswith("data: "):
                                continue
                            raw = line[6:].strip()
                            if raw == "[DONE]":
                                break
                            try:
                                chunk = json.loads(raw)
                                delta = chunk["choices"][0].get("delta", {})
                                text = delta.get("content") or ""
                                if text:
                                    if not yielded_any:
                                        yield {"type": "model", "model": chunk.get("model", candidate)}
                                        yielded_any = True
                                    yield {"type": "token", "text": text}
                            except Exception:
                                continue

                        if yielded_any:
                            return
                        last_error = f"{candidate} streamed 0 tokens"
                except Exception as exc:
                    last_error = f"{candidate}: {exc}"
                    logger.warning("Stream error: %s", last_error)

        raise RuntimeError(f"All streaming models failed: {last_error}")

    async def extract_knowledge_graph(self, text_batch: str, doc_title: str) -> Tuple[Dict[str, Any], str]:
        """Extracts typed entities & directional relationships from a document batch as strict JSON."""
        system = (
            "You are a precision Knowledge Graph Extraction engine for Neo4j. "
            "Extract the most important canonical entities and directional semantic relationships from the text. "
            "Use concise, normalized entity names (avoid generic pronouns). "
            "Allowed entity types: Technology, Concept, Organization, Person, Model, Algorithm, System, Metric, Dataset, Location, Event. "
            "Relationship types MUST be UPPER_SNAKE_CASE verbs (e.g. USES, POWERS, DEPENDS_ON, CREATED_BY, CONNECTS_TO, IMPROVES, PART_OF, COMPARED_WITH). "
            "Return ONLY valid JSON with keys 'entities' and 'relations'."
        )
        user = (
            f"Document Title: {doc_title}\n\n"
            f"Text:\n{text_batch[:7500]}\n\n"
            "Output JSON format:\n"
            '{"entities": [{"name": "...", "type": "...", "description": "1-sentence role"}], '
            '"relations": [{"source": "...", "relation": "UPPER_SNAKE_CASE", "target": "...", "description": "brief context"}]}'
        )
        content, model_used = await self.chat_complete(
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0.1,
            max_tokens=1600,
            json_mode=True,
        )
        parsed = _extract_json_block(content) or {"entities": [], "relations": []}
        return {
            "entities": parsed.get("entities", []) if isinstance(parsed.get("entities"), list) else [],
            "relations": parsed.get("relations", []) if isinstance(parsed.get("relations"), list) else [],
        }, model_used

    async def get_key_status(self) -> Dict[str, Any]:
        if not settings.openrouter_api_key:
            return {"configured": False}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{settings.openrouter_base_url}/key",
                    headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
                )
                resp.raise_for_status()
                return {"configured": True, **resp.json().get("data", {})}
        except Exception as exc:
            return {"configured": True, "error": str(exc)}


llm_client = OpenRouterClient()
