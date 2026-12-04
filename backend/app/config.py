from __future__ import annotations

import os
from pathlib import Path
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "baidu/ernie-5.5-flash-preview:free"
    openrouter_fallback_models: str = (
        "google/gemma-4-31b-it:free,"
        "nvidia/nemotron-3.5-super-vl:free,"
        "nvidia/nemotron-3.5-lightning:free,"
        "recursive/flint-v1.0:free,"
        "openrouter/free"
    )

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "nexusgraph123"
    neo4j_database: Optional[str] = None

    embedding_provider: str = "local"  # "local" or "openrouter"
    local_embedding_model: str = "BAAI/bge-small-en-v1.5"
    openrouter_embedding_model: str = "nvidia/nemotron-3.5-embed-8b:free"

    data_dir: str = str(ROOT_DIR / "data")

    @property
    def data_path(self) -> Path:
        p = Path(self.data_dir)
        if not p.is_absolute():
            p = ROOT_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def fallback_model_list(self) -> List[str]:
        return [m.strip() for m in self.openrouter_fallback_models.split(",") if m.strip()]


settings = Settings()
