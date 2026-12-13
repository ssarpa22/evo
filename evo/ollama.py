"""Optional, read-only health checks for a local Ollama server."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"


def get_ollama_status(base_url: str = DEFAULT_OLLAMA_URL, timeout: float = 1.5) -> dict[str, Any]:
    """Return local Ollama availability and installed model names.

    This function only calls the local tags endpoint. It does not download
    models, invoke generation, or expose the service to the network.
    """
    url = base_url.rstrip("/") + "/api/tags"
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = [
            item.get("name", "unknown")
            for item in payload.get("models", [])
            if isinstance(item, dict)
        ]
        return {"available": True, "models": models, "error": None}
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        return {"available": False, "models": [], "error": str(exc)}
