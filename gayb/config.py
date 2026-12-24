from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from .model_router import VALID_ROLES


@dataclass(frozen=True)
class DesktopConfig:
    ollama_url: str
    database: Path
    model_roles: dict[str, str]


def _validate_ollama_url(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("ollama_url doit être une URL non vide.")
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("ollama_url doit être une URL HTTP ou HTTPS valide.")
    return value.rstrip("/")


def load_config(path: str | Path | None = None) -> DesktopConfig:
    configured_path = path or os.getenv("GAYB_CONFIG")
    data = {}
    if configured_path is None:
        default_path = Path.home() / ".gayb" / "config.json"
        if default_path.exists():
            configured_path = default_path
    if configured_path is not None:
        config_path = Path(configured_path).expanduser()
        with config_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("Le fichier de configuration GAYB doit contenir un objet JSON.")
    unknown_keys = set(data) - {"ollama_url", "database", "model_roles"}
    if unknown_keys:
        raise ValueError(f"Clés de configuration inconnues : {sorted(unknown_keys)}")
    ollama_url = _validate_ollama_url(
        data.get("ollama_url", os.getenv("GAYB_OLLAMA_URL", "http://127.0.0.1:11434"))
    )
    database = data.get(
        "database",
        os.getenv("GAYB_DB_PATH", str(Path.home() / ".gayb" / "gayb.sqlite3")),
    )
    model_roles = data.get("model_roles", {})
    if not isinstance(database, str) or not database.strip():
        raise ValueError("database doit être un chemin non vide.")
    if not isinstance(model_roles, dict):
        raise ValueError("model_roles doit être un objet JSON.")
    for name, role in model_roles.items():
        if not isinstance(name, str) or not isinstance(role, str) or role not in VALID_ROLES:
            raise ValueError(f"Rôle de modèle invalide pour '{name}'.")
    return DesktopConfig(
        ollama_url=ollama_url,
        database=Path(database).expanduser(),
        model_roles=dict(model_roles),
    )
