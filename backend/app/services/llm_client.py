from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


MODEL_PROFILES: List[Dict[str, Any]] = [
    {
        "id": "google/gemma-4-26b-a4b-it:free",
        "name": "Google Gemma 4 26B A4B",
        "params": "26B Total / 4B Active MoE",
        "context": 262144,
        "structured_outputs": True,
        "role": "Primary Default",
        "verdict": "Chosen",
        "reason": (
            "Fast 26B-A4B MoE instruction model with 262K context window and native response_format JSON support."
        ),
    },
    {
        "id": "baidu/ernie-5.5-flash-preview:free",
        "name": "ERNIE 5.5 Flash Preview",
        "params": "280B MoE",
        "context": 1024000,
        "structured_outputs": True,
        "role": "Fallback #1",
        "verdict": "Fallback",
        "reason": (
            "1M context window with native structured_outputs and response_format JSON support."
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
            "1M context window and structured_outputs support; reasoning tokens excluded during JSON extraction."
        ),
    },
    {
        "id": "openrouter/free",
        "name": "OpenRouter Auto Free Router",
        "params": "Auto",
        "context": 128000,
        "structured_outputs": True,
        "role": "Fallback #3",
        "verdict": "Fallback",
        "reason": (
            "Automatic free-tier router when upstream providers hit temporary 429 rate limits."
        ),
    },
    {
        "id": "google/gemma-4-31b-it:free",
        "name": "Gemma 4 31B Instruct",
        "params": "30.7B Dense",
        "context": 262144,
        "structured_outputs": True,
        "role": "Optional Alternative",
        "verdict": "Not Default",
        "reason": (
            "31B dense instruction model sharing the Google AI Studio free-tier rate-limit pool."
        ),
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
    @staticmethod
    def _is_key_configured() -> bool:
        settings.reload_if_env_changed()
        key = (settings.openrouter_api_key or "").strip()
        if not key:
            return False
        lowered = key.lower()
        if lowered.startswith("your_") or "placeholder" in lowered or key == "changeme":
            return False
        return True

    @staticmethod
    def _extract_error_detail(status_code: int, body_text: str) -> str:
        msg = ""
        try:
            parsed = json.loads(body_text)
            if isinstance(parsed, dict):
                err = parsed.get("error")
                if isinstance(err, dict):
                    msg = str(err.get("message") or "")
                elif isinstance(err, str):
                    msg = err
        except Exception:
            pass
        detail = (msg or body_text[:200]).strip()
        # Never echo any key material
        if settings.openrouter_api_key and settings.openrouter_api_key in detail:
            detail = detail.replace(settings.openrouter_api_key, "[REDACTED]")
        return detail or f"HTTP {status_code}"

    def _headers(self) -> Dict[str, str]:
        settings.reload_if_env_changed()
        return {
            "Authorization": f"Bearer {settings.openrouter_api_key.strip()}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "KnowledgeMesh GraphRAG Studio",
        }

    def _model_chain(self, preferred: Optional[str] = None) -> List[str]:
        settings.reload_if_env_changed()
        chain: List[str] = []
        for m in [preferred or settings.openrouter_model, *settings.fallback_model_list]:
            if m and m not in chain:
                chain.append(m)
        return chain

    @staticmethod
    def _is_free_model(model_id: str) -> bool:
        return model_id.endswith(":free") or model_id == "openrouter/free"

    @staticmethod
    def _is_daily_free_quota_error(status_code: int, detail: str) -> bool:
        if status_code != 429:
            return False
        low = detail.lower()
        return "free-models-per-day" in low or "free_daily_limit" in low

    @staticmethod
    def _retry_after_seconds(headers: httpx.Headers) -> float:
        raw = headers.get("retry-after") or headers.get("Retry-After")
        if not raw:
            return 0.0
        try:
            return min(max(float(raw.strip()), 0.0), 2.0)
        except ValueError:
            return 0.0

    async def chat_complete(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 3500,
        json_mode: bool = False,
    ) -> Tuple[str, str]:
        """Returns (content, model_used) with automatic fallback across OpenRouter models."""
        if not self._is_key_configured():
            raise RuntimeError("OpenRouter API key is not configured in .env (set OPENROUTER_API_KEY).")

        chain = self._model_chain(model)
        errors: List[str] = []
        daily_free_exhausted = False

        async with httpx.AsyncClient(timeout=25.0) as client:
            for candidate in chain:
                if daily_free_exhausted and self._is_free_model(candidate):
                    continue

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
                    if resp.status_code in (401, 402, 403):
                        detail = self._extract_error_detail(resp.status_code, resp.text)
                        if resp.status_code == 402:
                            raise RuntimeError(f"OpenRouter insufficient credits (HTTP 402): {detail}")
                        raise RuntimeError(
                            f"OpenRouter authentication failed (HTTP {resp.status_code}): {detail}"
                        )
                    if resp.status_code != 200:
                        detail = self._extract_error_detail(resp.status_code, resp.text)
                        err_entry = f"{candidate} HTTP {resp.status_code}: {detail}"
                        errors.append(err_entry)
                        logger.warning("OpenRouter fallback triggered: %s", err_entry)
                        if self._is_daily_free_quota_error(resp.status_code, detail):
                            daily_free_exhausted = True
                            continue
                        if resp.status_code == 429:
                            wait_s = self._retry_after_seconds(resp.headers)
                            if wait_s > 0:
                                await asyncio.sleep(wait_s)
                        continue
                    data = resp.json()
                    msg = data["choices"][0]["message"]
                    content = (msg.get("content") or "").strip()
                    if not content:
                        err_entry = f"{candidate} returned empty content"
                        errors.append(err_entry)
                        logger.warning("OpenRouter fallback triggered: %s", err_entry)
                        continue
                    return content, data.get("model", candidate)
                except RuntimeError:
                    raise
                except httpx.TimeoutException:
                    err_entry = f"{candidate}: Request timed out"
                    errors.append(err_entry)
                    logger.warning("OpenRouter request timed out: %s", err_entry)
                except Exception as exc:
                    err_entry = f"{candidate}: {exc}"
                    errors.append(err_entry)
                    logger.warning("OpenRouter request failed: %s", err_entry)

        summary = "; ".join(errors) if errors else "No candidate models configured"
        raise RuntimeError(f"All OpenRouter models failed ({summary})")

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.25,
        max_tokens: int = 3500,
    ) -> AsyncGenerator[Dict[str, str], None]:
        """Streams delta tokens with automatic fallback if primary fails before first token."""
        if not self._is_key_configured():
            raise RuntimeError("OpenRouter API key is not configured in .env (set OPENROUTER_API_KEY).")

        chain = self._model_chain(model)
        errors: List[str] = []
        daily_free_exhausted = False

        async with httpx.AsyncClient(timeout=45.0) as client:
            for candidate in chain:
                if daily_free_exhausted and self._is_free_model(candidate):
                    continue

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
                        if resp.status_code in (401, 402, 403):
                            body_text = (await resp.aread()).decode(errors="ignore")
                            detail = self._extract_error_detail(resp.status_code, body_text)
                            if resp.status_code == 402:
                                raise RuntimeError(f"OpenRouter insufficient credits (HTTP 402): {detail}")
                            raise RuntimeError(
                                f"OpenRouter authentication failed (HTTP {resp.status_code}): {detail}"
                            )
                        if resp.status_code != 200:
                            body_text = (await resp.aread()).decode(errors="ignore")
                            detail = self._extract_error_detail(resp.status_code, body_text)
                            err_entry = f"{candidate} HTTP {resp.status_code}: {detail}"
                            errors.append(err_entry)
                            logger.warning("Stream fallback: %s", err_entry)
                            if self._is_daily_free_quota_error(resp.status_code, detail):
                                daily_free_exhausted = True
                                continue
                            if resp.status_code == 429:
                                wait_s = self._retry_after_seconds(resp.headers)
                                if wait_s > 0:
                                    await asyncio.sleep(wait_s)
                            continue

                        yielded_any = False
                        stream_err: Optional[str] = None
                        async for line in resp.aiter_lines():
                            if not line.startswith("data: "):
                                continue
                            raw = line[6:].strip()
                            if raw == "[DONE]":
                                break
                            try:
                                chunk = json.loads(raw)
                            except Exception:
                                continue
                            if isinstance(chunk, dict) and chunk.get("error"):
                                err_obj = chunk["error"]
                                msg = err_obj.get("message") if isinstance(err_obj, dict) else str(err_obj)
                                stream_err = f"{candidate} stream error: {msg}"
                                break
                            try:
                                delta = chunk["choices"][0].get("delta", {})
                                text = delta.get("content") or ""
                                if text:
                                    if not yielded_any:
                                        yield {"type": "model", "model": chunk.get("model", candidate)}
                                        yielded_any = True
                                    yield {"type": "token", "text": text}
                            except Exception:
                                continue

                        if stream_err and yielded_any:
                            raise RuntimeError(stream_err)
                        if yielded_any:
                            return
                        err_entry = stream_err or f"{candidate} streamed 0 tokens"
                        errors.append(err_entry)
                        logger.warning("Stream fallback: %s", err_entry)
                except RuntimeError:
                    raise
                except httpx.TimeoutException:
                    err_entry = f"{candidate}: Stream request timed out"
                    errors.append(err_entry)
                    logger.warning("Stream timeout: %s", err_entry)
                except Exception as exc:
                    err_entry = f"{candidate}: {exc}"
                    errors.append(err_entry)
                    logger.warning("Stream error: %s", err_entry)

        summary = "; ".join(errors) if errors else "No streaming models configured"
        raise RuntimeError(f"All streaming models failed ({summary})")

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
        parsed = _extract_json_block(content)
        if not parsed or not isinstance(parsed.get("entities"), list) or len(parsed.get("entities", [])) == 0:
            logger.warning(
                "KG JSON extraction from %s returned no entities (raw preview: %.180r)",
                model_used,
                content,
            )
            if len(text_batch.strip()) >= 60:
                raise RuntimeError(f"{model_used} returned empty or invalid KG JSON.")
            return {"entities": [], "relations": []}, model_used
        return {
            "entities": parsed.get("entities", []),
            "relations": parsed.get("relations", []) if isinstance(parsed.get("relations"), list) else [],
        }, model_used

    async def get_key_status(self) -> Dict[str, Any]:
        if not self._is_key_configured():
            return {
                "configured": False,
                "valid": False,
                "error": "OPENROUTER_API_KEY is not configured in .env.",
            }
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.get(
                    f"{settings.openrouter_base_url}/key",
                    headers={"Authorization": f"Bearer {settings.openrouter_api_key.strip()}"},
                )
                if resp.status_code != 200:
                    detail = self._extract_error_detail(resp.status_code, resp.text)
                    return {
                        "configured": True,
                        "valid": False,
                        "error": f"HTTP {resp.status_code}: {detail}",
                    }
                raw_data = resp.json().get("data", {})
                safe_fields = {
                    k: raw_data[k]
                    for k in ("is_free_tier", "limit", "usage", "limit_remaining", "free_model_daily_requests")
                    if k in raw_data
                }
                return {"configured": True, "valid": True, **safe_fields}
        except Exception as exc:
            return {"configured": True, "valid": False, "error": str(exc)}


llm_client = OpenRouterClient()
