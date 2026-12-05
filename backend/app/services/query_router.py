from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Set

QUERY_STOPWORDS: Set[str] = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "between", "by",
    "can", "could", "describe", "did", "difference", "differences", "do", "does",
    "document", "documents", "explain", "file", "files", "for", "from", "give",
    "have", "how", "in", "into", "is", "it", "its", "me", "of", "on", "or",
    "paper", "papers", "summarize", "summary", "tell", "that", "the", "their",
    "them", "there", "these", "this", "those", "to", "used", "using", "was",
    "were", "what", "when", "where", "which", "who", "why", "will", "with", "would",
}

_GREETING_EXACT = {
    "hi", "hii", "hiii", "hello", "hey", "heyy", "hiya", "yo", "sup",
    "good morning", "good afternoon", "good evening", "how are you",
    "hi how are you", "hii how are you", "hello how are you", "hey how are you",
    "howdy", "greetings", "thanks", "thank you", "ok", "okay",
}

_GREETING_PREFIX_RE = re.compile(
    r"^(?:hi+|hello|hey+|howdy|good\s+(?:morning|afternoon|evening)|greetings)\b[\s,!?.]*(?:how\s+are\s+you(?:\s+doing)?|there)?[\s!?.]*$",
    re.IGNORECASE,
)

_RELATIONSHIP_KEYWORDS = (
    "connect", "connected", "connection", "relationship", "relationships",
    "depend", "depends", "dependency", "dependencies", "link", "linked",
    "path", "trace", "impact", "affect", "affected", "interact", "interacts",
    "flow", "between", "difference", "compare", "vs",
)

_DOCUMENT_KEYWORDS = (
    "document", "documents", "paper", "pdf", "docx", "file", "files",
    "report", "spec", "specification", "prompt", "summarize", "summary",
    "according to", "mentioned", "cite", "citation",
)

_TECH_STACK_KEYWORDS = (
    "technology", "technologies", "tech stack", "stack", "framework", "frameworks",
    "library", "libraries", "language", "languages", "frontend", "backend",
    "tool", "tools", "styling", "design system", "architecture", "system",
)

_OFF_TOPIC_HINTS = (
    "recipe", "cook", "cooking", "bake", "baking", "banana", "pizza", "pasta",
    "weather", "forecast", "cricket", "football", "soccer", "fifa", "world cup",
    "olympics", "tournament", "movie", "song", "lyrics", "horoscope", "zodiac",
    "joke", "poem",
)


@dataclass(frozen=True)
class QueryRoute:
    intent: str  # greeting | document_question | entity_question | relationship_question | technical_question | out_of_context
    skip_retrieval: bool
    is_tech_stack_query: bool
    content_tokens: Set[str]
    direct_reply: str | None = None


def stem_token(tok: str) -> str:
    """Conservative English inflection stemmer for corpus vocabulary matching."""
    t = tok.lower().strip()
    if len(t) <= 3:
        return t
    if t.endswith("ies") and len(t) >= 5:
        return t[:-3] + "y"
    if t.endswith(("shes", "ches", "xes", "zes", "sses")) and len(t) >= 5:
        return t[:-2]
    if t.endswith("ing") and len(t) >= 6:
        return t[:-3]
    if t.endswith("ed") and len(t) >= 5:
        return t[:-2]
    if t.endswith("s") and not t.endswith("ss") and len(t) >= 4:
        return t[:-1]
    return t


GENERIC_QUERY_FRAMING_TOKENS: Set[str] = {
    "about", "advantage", "advantages", "architecture", "author", "authors",
    "benefit", "benefits", "built", "component", "components", "connect",
    "connected", "connection", "context", "create", "created", "creator",
    "creators", "define", "dependency", "dependencies", "describe", "design",
    "detail", "details", "develop", "developed", "developer", "developers",
    "entity", "entities", "example", "examples", "explain", "feature",
    "features", "flow", "goal", "goals", "help", "implement", "implementation",
    "information", "interact", "interacts", "interaction", "issue", "issues",
    "layer", "layers", "limitation", "limitations", "main", "mention",
    "mentioned", "method", "methods", "metric", "metrics", "overview", "part",
    "parts", "perform", "performs", "problem", "process", "purpose", "relate",
    "related", "relation", "relationship", "relationships", "role", "roles",
    "stack", "step", "steps", "structure", "support", "supported", "system",
    "systems", "tech", "technologies", "technology", "tool", "tools", "work",
    "working", "workflow", "works",
}


def extract_content_tokens(text: str) -> Set[str]:
    tokens = re.findall(r"[a-z0-9_]+", text.lower())
    return {t for t in tokens if len(t) >= 2 and t not in QUERY_STOPWORDS}


def extract_focus_tokens(text: str) -> Set[str]:
    """Return substantive subject tokens, omitting generic framing words when possible."""
    tokens = extract_content_tokens(text)
    focused = {t for t in tokens if t not in GENERIC_QUERY_FRAMING_TOKENS}
    return focused or tokens


def classify_query(question: str) -> QueryRoute:
    cleaned = question.strip()
    normalized = re.sub(r"[^\w\s]", " ", cleaned.lower())
    normalized = re.sub(r"\s+", " ", normalized).strip()
    content_tokens = extract_content_tokens(cleaned)

    # 1. Greeting detection
    if normalized in _GREETING_EXACT or _GREETING_PREFIX_RE.match(cleaned):
        if "thank" in normalized:
            reply = "You're welcome! Let me know if you'd like to query your documents or explore the knowledge graph."
        else:
            reply = "Hello! I'm doing well. Ask a question about your indexed documents or knowledge graph whenever you're ready."
        return QueryRoute(
            intent="greeting",
            skip_retrieval=True,
            is_tech_stack_query=False,
            content_tokens=content_tokens,
            direct_reply=reply,
        )

    lower = cleaned.lower()
    is_tech_stack = any(
        kw in lower
        for kw in ("technologies", "tech stack", "frameworks", "libraries", "programming language", "used in the frontend", "used in the backend")
    )

    # 2. Explicit out-of-context check (non-technical everyday topics)
    if any(re.search(rf"\b{re.escape(w)}\b", lower) for w in _OFF_TOPIC_HINTS):
        return QueryRoute(
            intent="out_of_context",
            skip_retrieval=False,  # Let retrieval check corpus with strict thresholds just in case a doc actually mentions it
            is_tech_stack_query=False,
            content_tokens=content_tokens,
        )

    # 3. Relationship question
    if any(kw in lower for kw in _RELATIONSHIP_KEYWORDS):
        return QueryRoute(
            intent="relationship_question",
            skip_retrieval=False,
            is_tech_stack_query=is_tech_stack,
            content_tokens=content_tokens,
        )

    # 4. Document question
    if any(kw in lower for kw in _DOCUMENT_KEYWORDS):
        return QueryRoute(
            intent="document_question",
            skip_retrieval=False,
            is_tech_stack_query=is_tech_stack,
            content_tokens=content_tokens,
        )

    # 5. Entity question ("what is X", "who is X", "define X")
    if re.match(r"^(?:what\s+is|who\s+is|define|describe)\b", lower) and not is_tech_stack:
        return QueryRoute(
            intent="entity_question",
            skip_retrieval=False,
            is_tech_stack_query=False,
            content_tokens=content_tokens,
        )

    # 6. Technical / general architecture question
    if any(kw in lower for kw in _TECH_STACK_KEYWORDS) or len(content_tokens) >= 1:
        return QueryRoute(
            intent="technical_question",
            skip_retrieval=False,
            is_tech_stack_query=is_tech_stack,
            content_tokens=content_tokens,
        )

    return QueryRoute(
        intent="out_of_context",
        skip_retrieval=False,
        is_tech_stack_query=False,
        content_tokens=content_tokens,
    )
