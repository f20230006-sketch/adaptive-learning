"""Minimal OpenAI-compatible chat client for Groq. Python 3 standard library only.

Reads GROQ_API_KEY from the environment (or a .env file at the repo root). Retries on rate
limits (429) and server errors with backoff, and spaces requests out so the free tier is not
hammered. Set GROQ_API_URL to point at another OpenAI-compatible endpoint if needed.
"""

import json
import os
import time
import urllib.error
import urllib.request

import catalog

DEFAULT_URL = "https://api.groq.com/openai/v1/chat/completions"


def _env(name, default):
    """Env var or .env value, read before the models are chosen."""
    _load_dotenv()
    return os.environ.get(name) or default


def _load_dotenv():
    path = os.path.join(catalog.REPO_ROOT, ".env")
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


GRADER_MODEL = _env("GRADER_MODEL", "openai/gpt-oss-120b")
PRELABEL_MODEL = _env("PRELABEL_MODEL", "qwen/qwen3.8-27b")


class ChatClient:
    def __init__(self, model, min_interval=2.0, max_retries=6, timeout=90):
        _load_dotenv()
        self.url = os.environ.get("GROQ_API_URL", DEFAULT_URL)
        self.key = os.environ.get("GROQ_API_KEY", "")
        if not self.key and "groq.com" in self.url:
            raise SystemExit("GROQ_API_KEY is not set (environment or .env at the repo root)")
        self.model = model
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.timeout = timeout
        self._last = 0.0

    def complete(self, system, user, json_mode=True, temperature=0.0):
        """Returns (content_text, latency_seconds). Raises RuntimeError after retries."""
        payload = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        if "qwen" in self.model.lower():
            # Qwen reasoning models: keep the thinking out of the content so only JSON comes back
            payload["reasoning_format"] = os.environ.get("QWEN_REASONING_FORMAT", "hidden")
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "adaptive-learning-dataset/1.0",
        }
        if self.key:
            headers["Authorization"] = "Bearer " + self.key

        delay = 5.0
        last_error = None
        for attempt in range(self.max_retries):
            wait = self.min_interval - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            request = urllib.request.Request(self.url, data=body, headers=headers, method="POST")
            started = time.time()
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    data = json.loads(response.read().decode("utf-8"))
                content = data["choices"][0]["message"].get("content") or ""
                return content, time.time() - started
            except urllib.error.HTTPError as error:
                text = error.read().decode("utf-8", errors="replace")[:300]
                last_error = "HTTP %d: %s" % (error.code, text)
                if error.code == 429 or error.code >= 500:
                    if attempt + 1 == self.max_retries:
                        break
                    retry_after = error.headers.get("retry-after")
                    sleep_for = float(retry_after) if retry_after else delay
                    print("    %s, waiting %.0fs" % (last_error[:80], sleep_for))
                    time.sleep(sleep_for)
                    delay = min(delay * 2, 120)
                    continue
                if error.code == 400 and "json" in text.lower():
                    # json_object mode can reject a malformed generation; count it as invalid output
                    return "", time.time() - started
                raise RuntimeError(last_error)
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                last_error = str(error)
                if attempt + 1 == self.max_retries:
                    break
                time.sleep(delay)
                delay = min(delay * 2, 120)
        raise RuntimeError("gave up after %d tries: %s" % (self.max_retries, last_error))


def parse_json_object(text):
    """Parses a JSON object, tolerating code fences. Returns dict or None."""
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        value = json.loads(cleaned[start:end + 1])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None
