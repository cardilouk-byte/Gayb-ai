"""Koneksyon ak modèl IA.

De mod:
- mistral : API Mistral (https://api.mistral.ai/v1/chat/completions) - bezwen kle.
- ollama  : modèl lokal (http://localhost:11434/api/chat) - pa bezwen entènèt.

Si founisè prensipal la pa reponn, n eseye lòt la. Si toude pa mache,
fonksyon lokal yo (rechèch, statistik) kontinye mache.
"""

import json

import requests
from django.conf import settings


def _mistral(messages):
    resp = requests.post(
        "https://api.mistral.ai/v1/chat/completions",
        headers={"Authorization": f"Bearer {settings.MISTRAL_API_KEY}"},
        json={"model": settings.MISTRAL_MODEL, "messages": messages, "temperature": 0.3},
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _ollama(messages):
    resp = requests.post(
        f"{settings.OLLAMA_URL}/api/chat",
        json={"model": settings.OLLAMA_MODEL, "messages": messages, "stream": False},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"]


def chat(messages):
    """Voye konvèsasyon an bay founisè IA a. Retounen tèks repons lan."""
    provider = settings.AI_PROVIDER
    last_error = None
    for name, fn in ([(provider, _mistral if provider == "mistral" else _ollama)]
                     + [p for p in (("mistral", _mistral), ("ollama", _ollama)) if p[0] != provider]):
        try:
            return fn(messages)
        except Exception as exc:  # rezo, kle pa bon, Ollama pa demare...
            last_error = f"{name}: {exc}"
    raise ConnectionError(
        f"Pa gen founisè IA disponib ({last_error}). "
        "Fonksyon lokal yo kontinye mache. Verifye MISTRAL_API_KEY nan .env oswa si Ollama ap kouri."
    )


def is_online():
    try:
        requests.get("https://api.mistral.ai", timeout=3)
        return True
    except Exception:
        return False
