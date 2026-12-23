"""Shared HTTP helper, HTML stripper, and secret redaction for job APIs."""
from html.parser import HTMLParser
import re
import time

import requests

MAX_DESC_LEN = 15000


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def get_text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self._parts)).strip()


def strip_html(raw: str) -> str:
    """Strip HTML tags using stdlib HTMLParser and truncate to 15,000 chars."""
    parser = _TextExtractor()
    parser.feed(raw or "")
    return parser.get_text()[:MAX_DESC_LEN]


def redact_secrets(text: str, secrets: list[str] | None = None) -> str:
    """Remove any secret values from error messages."""
    out = text
    for s in secrets or []:
        if s:
            out = out.replace(s, "***")
    return out


def get_json(url: str, params: dict | None = None, secrets: list[str] | None = None) -> dict | list:
    """GET JSON with 10s timeout, retry on 429/5xx, and secret redaction."""
    for attempt in range(3):
        try:
            resp = requests.get(url, params=params, timeout=10)
            if resp.status_code == 429 and attempt < 2:
                retry_after = int(resp.headers.get("Retry-After", "2") or "2")
                time.sleep(min(retry_after, 5))
                continue
            if resp.status_code >= 500 and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            return resp.json()
        except requests.Timeout:
            if attempt < 2:
                continue
            raise RuntimeError("Job API request timed out.") from None
        except requests.RequestException as exc:
            msg = redact_secrets(str(exc), secrets)
            raise RuntimeError(f"Job API request failed: {msg}") from None
    raise RuntimeError("Job API request failed after retries.")
