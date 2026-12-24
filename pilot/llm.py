"""Minimal API helpers (OpenAI Responses API and Google's OpenAI-compatible endpoint), standard library only.

Keys are not read here: in my setup a proxy injects the Authorization header. To run it yourself, replace
"Bearer dummy" with your key from an environment variable.
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request


def post(url: str, body: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer dummy"})
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()[:1000]}")


def call_openai(model: str, system: str, user: str, effort: str, max_out: int) -> tuple[str, int, int, dict]:
    d = post("https://api.openai.com/v1/responses", {"model": model, "instructions": system, "input": user,
                                                     "reasoning": {"effort": effort}, "max_output_tokens": max_out})
    u = d.get("usage", {})
    text = "\n".join(p.get("text", "") for o in d.get("output", []) if o.get("type") == "message"
                     for p in o.get("content", []) if p.get("type") == "output_text").strip()
    return text, u.get("input_tokens", 0), u.get("output_tokens", 0), d   # output_tokens уже містить міркування


def call_google(model: str, system: str, user: str, level: str, max_out: int) -> tuple[str, int, int, dict]:
    d = post("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
             {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
              "max_tokens": max_out, "extra_body": {"google": {"thinking_config": {"thinking_level": level}}}})
    u = d.get("usage", {})
    text = d["choices"][0].get("message", {}).get("content") or ""
    # міркування не входять у completion_tokens, але оплачуються як вихід
    out = max(u.get("completion_tokens", 0), u.get("total_tokens", 0) - u.get("prompt_tokens", 0))
    return text, u.get("prompt_tokens", 0), out, d
