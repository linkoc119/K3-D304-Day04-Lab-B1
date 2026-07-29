from __future__ import annotations

from typing import Any
from urllib.parse import quote

import requests

from tools._shared import TIMEOUT, err


def wikipedia_summary(title: str = "", language: str = "en", sentences: int = 3) -> dict[str, Any]:
    """Return a short Wikipedia summary for a topic/title."""
    try:
        topic = (title or "").strip()
        if not topic:
            raise ValueError("title is required")
        lang = (language or "en").strip() or "en"
        url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{quote(topic)}"
        response = requests.get(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "AI20k-Day04-Research-Agent/1.0 (educational lab; wikipedia tool)",
            },
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        extract = (data.get("extract") or "").strip()
        if sentences and sentences > 0 and extract:
            parts = [p.strip() for p in extract.split(". ") if p.strip()]
            extract = ". ".join(parts[: int(sentences)])
            if extract and not extract.endswith("."):
                extract += "."
        desktop = ((data.get("content_urls") or {}).get("desktop") or {})
        item = {
            "title": data.get("title") or topic,
            "url": desktop.get("page") or url,
            "source": f"{lang}.wikipedia.org",
            "summary": extract or data.get("description") or "",
            "description": data.get("description"),
        }
        return {
            "tool": "wikipedia",
            "title": topic,
            "language": lang,
            "items": [item],
        }
    except Exception as exc:
        return err("wikipedia", exc)
