#!/usr/bin/env python3
"""Free AI Hub — local-first chat and OpenAI-compatible gateway for free model tiers.

Providers:
  * Ollama on this PC (private, no key)
  * Pollinations free anonymous endpoint (no key; rate-limited)
  * OpenRouter free `:free` models (needs an OpenRouter key; free variants only)
  * OrcaRouter free models (needs an OrcaRouter key and an eligible account)

Secrets are read from %USERPROFILE%\\.secrets\\ai\\*.key or environment variables.
They are never sent to the browser, logged, or included in API responses.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

APP_DIR = Path(__file__).resolve().parent
HOST = "127.0.0.1"
DEFAULT_PORT = int(os.environ.get("FREE_AI_HUB_PORT", "8790"))
SECRETS_DIR = Path(os.environ.get("FREE_AI_HUB_SECRETS") or (Path.home() / ".secrets" / "ai"))
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
ORCAROUTER_URL = "https://api.orcarouter.ai/v1/chat/completions"
POLLINATIONS_URL = "https://text.pollinations.ai/openai"

POLLINATIONS_MODEL = "openai-fast"
ORCAROUTER_FREE = {
    "deepseek/deepseek-v4.1-flash-1214-free": "DeepSeek V4.1 Flash — OrcaRouter free",
    "z-ai/glm-5.3-flash-free": "GLM-5.3 Flash — OrcaRouter free",
    "orcarouter/free": "OrcaRouter Free pool (auto)",
}
OPENROUTER_FALLBACK = [
    ("nvidia/nemotron-3.5-lightning:free", "Nemotron 3.5 Lightning — OpenRouter free"),
    ("nvidia/nemotron-3.5-ultra-550b-a55b:free", "Nemotron 3.5 Ultra — OpenRouter free"),
    ("z-ai/glm-5.3:free", "GLM-5.3 — OpenRouter free"),
    ("google/gemma-4-31b-it:free", "Gemma 4 31B — OpenRouter free"),
]

# Be conservative with anonymous/free endpoints.
RATE_SECONDS = {"pollinations": 46.0, "openrouter": 3.0, "orcarouter": 6.0, "ollama": 0.0}
_last_call: dict[str, float] = {}
_rate_lock = threading.Lock()
_cache_lock = threading.Lock()
_cache: dict[str, tuple[float, Any]] = {}


class HubError(Exception):
    def __init__(self, message: str, status: int = 502, retry_after: int | None = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.retry_after = retry_after


def read_secret(env_name: str, filename: str) -> str:
    value = os.environ.get(env_name, "").strip()
    if value:
        return value
    path = SECRETS_DIR / filename
    if path.is_file():
        try:
            return path.read_text(encoding="utf-8").strip()
        except Exception:
            return ""
    return ""


def openrouter_key() -> str:
    return read_secret("OPENROUTER_API_KEY", "openrouter.key")


def orcarouter_key() -> str:
    return read_secret("ORCAROUTER_API_KEY", "orcarouter.key")


def _cached(name: str, ttl: float, fn):
    now = time.time()
    with _cache_lock:
        hit = _cache.get(name)
        if hit and now - hit[0] < ttl:
            return hit[1]
    value = fn()
    with _cache_lock:
        _cache[name] = (now, value)
    return value


def http_json(method: str, url: str, payload: Any | None = None, headers: dict[str, str] | None = None, timeout: int = 30):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    hdrs = {"User-Agent": "Free-AI-Hub/1.0", "Accept": "application/json"}
    if body is not None:
        hdrs["Content-Type"] = "application/json"
    hdrs.update(headers or {})
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"error": {"message": raw[:500] or f"HTTP {exc.code}"}}
        return exc.code, parsed
    except Exception as exc:  # network/unreachable
        return 0, {"error": {"message": str(exc)[:260]}}


def error_message(data: Any, status: int) -> str:
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            return str(err.get("message") or err.get("code") or err)[:420]
        if isinstance(err, str):
            return err[:420]
        if data.get("message"):
            return str(data["message"])[:420]
    return f"Provider returned HTTP {status}"


def fetch_ollama_models() -> list[dict[str, str]]:
    def load():
        status, data = http_json("GET", OLLAMA_URL + "/api/tags", timeout=4)
        if status != 200 or not isinstance(data, dict):
            return []
        names = []
        for m in data.get("models") or []:
            name = str(m.get("name") or "").strip()
            if name:
                names.append({"id": name, "label": name})
        return sorted(names, key=lambda x: x["id"])
    return _cached("ollama_models", 20.0, load)


def fetch_openrouter_free() -> list[dict[str, str]]:
    def load():
        status, data = http_json("GET", "https://openrouter.ai/api/v1/models", timeout=25)
        if status != 200 or not isinstance(data, dict):
            return [{"id": i, "label": label} for i, label in OPENROUTER_FALLBACK]
        models = []
        for m in data.get("data") or []:
            mid = str(m.get("id") or "")
            if not mid.endswith(":free"):
                continue
            models.append({"id": mid, "label": f"{m.get('name') or mid}"})
        models.sort(key=lambda x: x["id"])
        return models or [{"id": i, "label": label} for i, label in OPENROUTER_FALLBACK]
    return _cached("openrouter_free", 600.0, load)


def provider_statuses() -> list[dict[str, Any]]:
    or_key = openrouter_key()
    orca_key = orcarouter_key()
    ollama_models = fetch_ollama_models()
    or_models = fetch_openrouter_free() if or_key else []
    orca_models = [{"id": k, "label": v} for k, v in ORCAROUTER_FREE.items()] if orca_key else []
    return [
        {
            "id": "ollama",
            "name": "Ollama — local",
            "badge": "LOCAL · PRIVATE",
            "configured": bool(ollama_models),
            "available": bool(ollama_models),
            "note": "Runs on this PC. No API key, no cloud cost. Start Ollama and pull a model to add more.",
            "models": ollama_models,
        },
        {
            "id": "pollinations",
            "name": "Pollinations — free",
            "badge": "NO KEY · FREE",
            "configured": True,
            "available": True,
            "note": "Free anonymous endpoint (Nemotron 3.5 Lightning). Pollinations allows 1 reply per 45 seconds; the hub enforces that gap.",
            "models": [{"id": POLLINATIONS_MODEL, "label": "Nemotron 3.5 Lightning — Pollinations free"}],
        },
        {
            "id": "openrouter",
            "name": "OpenRouter — free models",
            "badge": "KEY NEEDED",
            "configured": bool(or_key),
            "available": bool(or_key),
            "note": (
                "Free ':free' model IDs only; paid models are refused by the hub. Limits: 20 req/min, 50/day (1,000/day after $10 lifetime credit)."
                if or_key
                else "No OpenRouter key found. Add a key at %USERPROFILE%\\.secrets\\ai\\openrouter.key to unlock the free models."
            ),
            "models": or_models,
        },
        {
            "id": "orcarouter",
            "name": "OrcaRouter — free models",
            "badge": "KEY SAVED",
            "configured": bool(orca_key),
            "available": bool(orca_key),
            "note": (
                "Only the free IDs below are allowed. OrcaRouter requires an established GitHub account or a paid purchase for its free pool; "
                "a newly created GitHub account may not qualify yet."
                if orca_key
                else "No OrcaRouter key found. Add one at %USERPROFILE%\\.secrets\\ai\\orcarouter.key."
            ),
            "models": orca_models,
        },
    ]


def sleep_until_allowed(provider: str) -> None:
    need = RATE_SECONDS.get(provider, 0.0)
    if need <= 0:
        return
    with _rate_lock:
        now = time.monotonic()
        ready_at = max(now, _last_call.get(provider, 0.0) + need)
        _last_call[provider] = ready_at
    delay = ready_at - time.monotonic()
    if delay > 8.0:
        label = "Pollinations allows 1 free reply every 45 seconds" if provider == "pollinations" else f"{provider} free tier is cooling down"
        raise HubError(f"{label}. Try again in {int(delay) + 1} seconds, or choose another free model (local Ollama has no cooldown).", 429, int(delay) + 1)
    if delay > 0:
        # Short waits are fine; longer free-tier gaps are reported instead of blocking the chat.
        time.sleep(delay)


def normalize_messages(messages: Any) -> list[dict[str, str]]:
    if not isinstance(messages, list) or not messages:
        raise HubError("Send at least one message.", 400)
    out = []
    for raw in messages[-24:]:
        if not isinstance(raw, dict):
            continue
        role = raw.get("role")
        if role not in ("system", "user", "assistant"):
            continue
        content = raw.get("content")
        if isinstance(content, list):
            content = "\n".join(str(p.get("text", "")) for p in content if isinstance(p, dict) and p.get("type") == "text")
        text = str(content or "").strip()
        if not text:
            continue
        out.append({"role": role, "content": text[:16000]})
    if not out:
        raise HubError("No usable text messages were sent.", 400)
    if sum(len(m["content"]) for m in out) > 60000:
        raise HubError("This conversation is too long. Start a new chat or shorten the message.", 413)
    return out


def call_ollama(model: str, messages: list[dict[str, str]], max_tokens: int) -> dict[str, Any]:
    available = {m["id"] for m in fetch_ollama_models()}
    if model not in available:
        raise HubError("That local model is not installed in Ollama. Refresh and choose an available model.", 400)
    status, data = http_json(
        "POST",
        OLLAMA_URL + "/api/chat",
        {"model": model, "messages": messages, "stream": False, "think": False, "options": {"temperature": 0.6, "num_predict": max_tokens}},
        timeout=300,
    )
    if status != 200:
        raise HubError("Ollama error: " + error_message(data, status), 502)
    reply = str(((data.get("message") or {}).get("content")) or "").strip()
    if not reply:
        raise HubError("Ollama returned an empty reply.", 502)
    return {"reply": reply, "model": data.get("model", model), "usage": {}}


def call_pollinations(model: str, messages: list[dict[str, str]], max_tokens: int) -> dict[str, Any]:
    if model != POLLINATIONS_MODEL:
        raise HubError("Only the free Pollinations model is enabled.", 400)
    status, data = http_json(
        "POST",
        POLLINATIONS_URL,
        {"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": 0.6},
        timeout=120,
    )
    if status != 200:
        raise HubError("Pollinations error: " + error_message(data, status), 502)
    try:
        reply = str(data["choices"][0]["message"]["content"]).strip()
    except Exception:
        reply = ""
    if not reply:
        raise HubError("Pollinations returned an empty reply.", 502)
    return {"reply": reply, "model": data.get("model", model), "usage": data.get("usage") or {}}


def _vendor_call(provider: str, url: str, key: str, model: str, messages: list[dict[str, str]], max_tokens: int) -> dict[str, Any]:
    status, data = http_json(
        "POST",
        url,
        {"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": 0.6},
        headers={"Authorization": "Bearer " + key, "X-Title": "Free AI Hub"},
        timeout=120,
    )
    if status == 401:
        raise HubError(f"{provider} rejected the API key. Check the key in your private vault.", 401)
    if status == 402:
        raise HubError(f"{provider} needs paid credit for that model. This hub only allows free models, so nothing was charged.", 402)
    if status == 429:
        raise HubError(f"{provider} says the free limit is reached or the account is not eligible yet. " + error_message(data, status), 429)
    if status != 200:
        raise HubError(f"{provider} error: " + error_message(data, status), 502)
    try:
        reply = str(data["choices"][0]["message"]["content"]).strip()
    except Exception:
        reply = ""
    if not reply:
        raise HubError(f"{provider} returned an empty reply.", 502)
    return {"reply": reply, "model": data.get("model", model), "usage": data.get("usage") or {}}


def call_openrouter(model: str, messages: list[dict[str, str]], max_tokens: int) -> dict[str, Any]:
    if not model.endswith(":free"):
        raise HubError("Paid OpenRouter models are blocked. Choose a ':free' model.", 400)
    key = openrouter_key()
    if not key:
        raise HubError("No OpenRouter key. Add %USERPROFILE%\\.secrets\\ai\\openrouter.key first.", 400)
    ids = {m["id"] for m in fetch_openrouter_free()}
    if model not in ids:
        raise HubError("That model is not in the current free list. Refresh the page and choose a ':free' model.", 400)
    return _vendor_call("OpenRouter", OPENROUTER_URL, key, model, messages, max_tokens)


def call_orcarouter(model: str, messages: list[dict[str, str]], max_tokens: int) -> dict[str, Any]:
    if model not in ORCAROUTER_FREE:
        raise HubError("Paid OrcaRouter models are blocked. Choose a free OrcaRouter model.", 400)
    key = orcarouter_key()
    if not key:
        raise HubError("No OrcaRouter key. Add %USERPROFILE%\\.secrets\\ai\\orcarouter.key first.", 400)
    return _vendor_call("OrcaRouter", ORCAROUTER_URL, key, model, messages, max_tokens)


CALLERS = {
    "ollama": call_ollama,
    "pollinations": call_pollinations,
    "openrouter": call_openrouter,
    "orcarouter": call_orcarouter,
}


def chat(provider: str, model: str, messages: Any, max_tokens: int = 1000) -> dict[str, Any]:
    provider = str(provider or "").strip().lower()
    if provider not in CALLERS:
        raise HubError("Unknown provider.", 400)
    normalized = normalize_messages(messages)
    max_tokens = max(64, min(int(max_tokens or 1000), 2500))
    sleep_until_allowed(provider)
    started = time.time()
    result = CALLERS[provider](str(model or ""), normalized, max_tokens)
    result.update({"ok": True, "provider": provider, "elapsed_ms": int((time.time() - started) * 1000)})
    return result


def model_alias(provider: str, model: str) -> str:
    return f"{provider}/{model}"


def api_models() -> list[dict[str, Any]]:
    out = []
    for p in provider_statuses():
        if not p["available"]:
            continue
        for m in p["models"]:
            out.append(
                {
                    "id": model_alias(p["id"], m["id"]),
                    "object": "model",
                    "owned_by": p["id"],
                    "display_name": m["label"],
                }
            )
    return out


def parse_alias(alias: str) -> tuple[str, str]:
    alias = str(alias or "")
    for provider in ("orcarouter", "openrouter", "pollinations", "ollama"):
        prefix = provider + "/"
        if alias.startswith(prefix):
            return provider, alias[len(prefix):]
    raise HubError("Unknown model alias. Use /v1/models to list available aliases.", 400)


class Handler(BaseHTTPRequestHandler):
    server_version = "FreeAIHub/1.0"

    def log_message(self, fmt: str, *args) -> None:  # do not log prompts or keys
        return

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def _json(self, obj: Any, status: int = 200) -> None:
        self._send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _read_json(self) -> Any:
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except Exception:
            size = 0
        if size <= 0 or size > 2_000_000:
            raise HubError("Request body is empty or too large.", 413)
        raw = self.rfile.read(size)
        try:
            return json.loads(raw.decode("utf-8", "replace"))
        except Exception:
            raise HubError("Invalid JSON body.", 400)

    def _local_ok(self) -> bool:
        """Block cross-site/browser abuse and DNS-rebinding probes to this local port."""
        port = self.server.server_address[1]
        host = (self.headers.get("Host") or "").strip().lower()
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        origin = (self.headers.get("Origin") or "").strip().lower().rstrip("/")
        if origin and origin not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
            return False
        return True

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        try:
            if not self._local_ok():
                self._json({"ok": False, "error": "This hub only accepts local requests from 127.0.0.1 or localhost."}, 403)
                return
            if path in ("/", "/index.html"):
                html = (APP_DIR / "ui.html").read_bytes()
                self._send(200, html, "text/html; charset=utf-8")
            elif path == "/favicon.ico":
                self._send(204, b"", "image/x-icon")
            elif path == "/api/status":
                self._json({"ok": True, "providers": provider_statuses(), "default_provider": "pollinations", "time": int(time.time())})
            elif path == "/v1/models":
                self._json({"object": "list", "data": api_models()})
            elif path == "/healthz":
                self._json({"ok": True})
            else:
                self._json({"error": {"message": "Not found"}}, 404)
        except Exception as exc:
            self._json({"ok": False, "error": str(exc)[:300]}, 500)

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        try:
            if not self._local_ok():
                self._json({"ok": False, "error": "This hub only accepts local requests from 127.0.0.1 or localhost."}, 403)
                return
            body = self._read_json()
            if path == "/api/chat":
                result = chat(body.get("provider", ""), body.get("model", ""), body.get("messages"), body.get("max_tokens", 1000))
                self._json(result)
            elif path == "/v1/chat/completions":
                if body.get("stream"):
                    raise HubError("Streaming is not supported by this local gateway. Send stream=false.", 400)
                provider, model = parse_alias(body.get("model", ""))
                result = chat(provider, model, body.get("messages"), body.get("max_tokens") or body.get("max_completion_tokens") or 1000)
                usage = result.get("usage") or {}
                self._json(
                    {
                        "id": "chatcmpl-freeaihub",
                        "object": "chat.completion",
                        "created": int(time.time()),
                        "model": model_alias(provider, str(result.get("model") or model)),
                        "choices": [{"index": 0, "message": {"role": "assistant", "content": result["reply"]}, "finish_reason": "stop"}],
                        "usage": usage,
                        "x_provider": provider,
                    }
                )
            else:
                self._json({"error": {"message": "Not found"}}, 404)
        except HubError as exc:
            payload = {"ok": False, "error": exc.message, "status": exc.status}
            if exc.retry_after:
                payload["retry_after"] = exc.retry_after
                self.send_response(exc.status)
                body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body_bytes)))
                self.send_header("Retry-After", str(exc.retry_after))
                self.end_headers()
                try:
                    self.wfile.write(body_bytes)
                except Exception:
                    pass
            else:
                self._json(payload, exc.status)
        except Exception as exc:
            self._json({"ok": False, "error": str(exc)[:300], "status": 500}, 500)


def serve(port: int, open_browser: bool) -> None:
    url = f"http://{HOST}:{port}/"
    try:
        httpd = ThreadingHTTPServer((HOST, port), Handler)
    except OSError:
        print(f"Free AI Hub is already running (or the port {port} is busy). Opening {url}", flush=True)
        if open_browser:
            webbrowser.open(url)
        return
    httpd.daemon_threads = True
    print(f"Free AI Hub running at {url}", flush=True)
    print("Free models only. Keys stay in your private .secrets folder.", flush=True)
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Free AI Hub — local chat and OpenAI-compatible gateway for free model tiers")
    parser.add_argument("command", nargs="?", default="serve", choices=["serve", "status", "ask"])
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--provider", default="pollinations")
    parser.add_argument("--model", default=None)
    parser.add_argument("--max-tokens", type=int, default=1000)
    parser.add_argument("text", nargs="*")
    args = parser.parse_args()
    if args.command == "serve":
        serve(args.port, not args.no_browser)
        return 0
    if args.command == "status":
        print(json.dumps(provider_statuses(), indent=2))
        return 0
    prompt = " ".join(args.text).strip()
    if not prompt:
        print("Usage: free_ai_hub.py ask \"your question\" [--provider ...] [--model ...]")
        return 2
    model = args.model or (POLLINATIONS_MODEL if args.provider == "pollinations" else "")
    try:
        result = chat(args.provider, model, [{"role": "user", "content": prompt}], args.max_tokens)
        print(result["reply"])
        return 0
    except HubError as exc:
        print("ERROR:", exc.message, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
