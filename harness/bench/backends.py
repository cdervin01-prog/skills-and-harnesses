#!/usr/bin/env python3
"""Backends for the bench. One job: given a prompt, return (text, reason).

  local   llama.cpp via a pty (required: it writes the completion to the tty)
  gemini  Google Generative Language API, OpenAI-compatible chat endpoint

The harness, the scorer and the arms know nothing about this file.

Key handling: read from $GEMINI_API_KEY, or a file at ~/.gemini_key (mode 600).
Never accept a key on the command line — it lands in shell history and in ps output.

Reason codes returned as the second element:
  ""            ok
  "echo"        output contained the prompt (local only; an API cannot echo)
  "truncated"   the arm's expected terminator never appeared
  "timeout"     request exceeded its budget
  "http:<code>" API refused (401 bad key, 429 rate limit, 404 bad model)
  "empty"       API returned nothing usable
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
GEMINI_DEFAULT_MODEL = "gemini-2.5-flash"

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1017"
ERGO_MODEL = "amazon/ergo-1.0"
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
DEEPSEEK_DEFAULT_MODEL = "deepseek-flash"

LLAMA = Path.home() / "llama.cpp/build/bin/llama-cli"
MODEL = Path.home() / "village-ai/qwen3-4b-Q4_K_M.gguf"


# ---------------------------------------------------------------- key handling
def _parse_key_file(text: str) -> str:
    """Accept a bare key OR a shell assignment (`export FOO="sk-..."`).

    The latter is what ~/.deepseek_key actually contains; reading it raw sends
    the whole `export ...` line as the auth header, which fails with a confusing
    "Missing Authentication header".
    """
    t = text.strip()
    if not t:
        return ""
    if "=" in t.split("\n")[0] and not t.startswith("sk-"):
        line = t.split("\n")[0]
        t = line.split("=", 1)[1].strip()
    return t.strip().strip('"').strip("'").strip()


def load_key(env: str = "GEMINI_API_KEY", path: Path | None = None) -> str:
    key = os.environ.get(env, "").strip()
    if key:
        return _parse_key_file(key)
    p = path or (Path.home() / ".gemini_key")
    if p.exists():
        mode = p.stat().st_mode & 0o777
        if mode & 0o077:
            raise PermissionError(
                f"{p} is mode {oct(mode)}; keys must be 600. Run: chmod 600 {p}"
            )
        return _parse_key_file(p.read_text(encoding="utf-8"))
    raise FileNotFoundError(
        f"no API key: set ${env} or write it to {p} (chmod 600)"
    )


# ---------------------------------------------------------------------- gemini
def openai_style(
    url: str,
    prompt: str,
    seed: int | None,
    max_tokens: int = 1600,
    model: str = "",
    temperature: float = 0.7,
    timeout: int = 180,
    retries: int = 2,
    key_env: str = "DEEPSEEK_API_KEY",
    key_file: Path | None = None,
    extra_headers: dict | None = None,
) -> tuple[str, str, dict]:
    """OpenAI-compatible chat completion. Used for DeepSeek direct and OpenRouter."""
    import requests

    try:
        key = load_key(key_env, key_file)
    except (FileNotFoundError, PermissionError) as e:
        return "", f"key:{e}", {}

    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if seed is not None:
        body["seed"] = seed

    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    headers.update(extra_headers or {})

    meta: dict = {"seed_supported": True}
    last = ""
    for attempt in range(retries + 1):
        try:
            r = requests.post(url, headers=headers, json=body, timeout=timeout)
        except requests.Timeout:
            last = "timeout"
            continue
        except requests.RequestException as e:
            last = f"http:net:{type(e).__name__}"
            continue

        if r.status_code == 429 or r.status_code >= 500:
            last = f"http:{r.status_code}"
            time.sleep(2 * (attempt + 1))
            continue
        if r.status_code != 200:
            return "", f"http:{r.status_code}", {"body": r.text[:300]}

        try:
            j = r.json()
        except ValueError:
            return "", "empty", {"body": r.text[:300]}

        choices = j.get("choices") or []
        choice = choices[0] if choices else {}
        text = (choice.get("message", {}).get("content") or "")
        finish = choice.get("finish_reason")
        usage = j.get("usage") or {}
        meta.update({
            "tokens_in": usage.get("prompt_tokens"),
            "tokens_out": usage.get("completion_tokens"),
            "model": j.get("model", model),
            "finish_reason": finish,
            "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
        })
        if not text.strip():
            # Distinguish "thought until the budget ran out" from "broken".
            # A reasoning model at a small max_tokens returns content='' with
            # finish_reason='length' — that is truncation, not an API fault.
            if finish == "length":
                return "", "reasoning-truncated", meta
            return "", "empty", meta
        return text, "", meta

    return "", last or "empty", meta


def deepseek(prompt: str, seed: int | None, max_tokens: int = 1600,
             model: str = DEEPSEEK_DEFAULT_MODEL, timeout: int = 180) -> tuple[str, str, dict]:
    return openai_style(
        DEEPSEEK_URL, prompt, seed, max_tokens=max_tokens, model=model,
        timeout=timeout, key_env="DEEPSEEK_API_KEY",
        key_file=Path.home() / ".deepseek_key",
    )


def ergo(prompt: str, seed: int | None, max_tokens: int = 3000,
         model: str = ERGO_MODEL, timeout: int = 240) -> tuple[str, str, dict]:
    """Amazon Ergo 1.0 via OpenRouter. Reasoning model: budget for thinking."""
    return openai_style(
        OPENROUTER_URL, prompt, seed, max_tokens=max_tokens, model=model,
        timeout=timeout, key_env="OPENROUTER_API_KEY",
        key_file=Path.home() / ".openrouter_key",
        extra_headers={"HTTP-Referer": "https://localhost", "X-Title": "harness-bench"},
    )


def openrouter(prompt: str, seed: int | None, max_tokens: int = 1600,
               model: str = OPENROUTER_DEFAULT_MODEL, timeout: int = 180) -> tuple[str, str, dict]:
    return openai_style(
        OPENROUTER_URL, prompt, seed, max_tokens=max_tokens, model=model,
        timeout=timeout, key_env="OPENROUTER_API_KEY",
        key_file=Path.home() / ".openrouter_key",
        extra_headers={"HTTP-Referer": "https://localhost", "X-Title": "harness-bench"},
    )


def gemini(
    prompt: str,
    seed: int | None,
    max_tokens: int = 1600,
    model: str = GEMINI_DEFAULT_MODEL,
    temperature: float = 0.7,
    timeout: int = 120,
    retries: int = 2,
) -> tuple[str, str, dict]:
    """Returns (text, reason, meta). meta carries token counts reported by the API."""
    import requests

    try:
        key = load_key()
    except (FileNotFoundError, PermissionError) as e:
        return "", f"key:{e}", {}

    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    # Gemini's OpenAI-compat endpoint rejects unknown fields outright.
    # `seed` is not supported: sending it AND the whole request 400s.
    # Consequence for the bench: Gemini runs are independent samples, not
    # reproducible draws. Record that; do not claim determinism.
    if seed is not None and model.startswith("gemini"):
        meta_seed_unsupported = True

    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    meta: dict = {"seed_supported": False}
    last = ""
    for attempt in range(retries + 1):
        try:
            r = requests.post(GEMINI_URL, headers=headers, json=body, timeout=timeout)
        except requests.Timeout:
            last = "timeout"
            continue
        except requests.RequestException as e:
            last = f"http:net:{type(e).__name__}"
            continue

        if r.status_code == 429 or r.status_code >= 500:
            last = f"http:{r.status_code}"
            time.sleep(2 * (attempt + 1))
            continue
        if r.status_code != 200:
            return "", f"http:{r.status_code}", {"body": r.text[:300]}

        try:
            j = r.json()
        except ValueError:
            return "", "empty", {"body": r.text[:300]}

        choices = j.get("choices") or []
        text = (choices[0].get("message", {}).get("content") or "") if choices else ""
        usage = j.get("usage") or {}
        meta = {
            "tokens_in": usage.get("prompt_tokens"),
            "tokens_out": usage.get("completion_tokens"),
            "model": j.get("model", model),
        }
        if not text.strip():
            return "", "empty", meta
        return text, "", meta

    return "", last or "empty", meta


# ----------------------------------------------------------------------- local
def clean_local(raw: str, prompt: str = "") -> tuple[str, bool]:
    """Strip llama.cpp chrome and the echoed prompt."""
    out = re.sub(r"\x1b\[[0-9;]*m", "", raw).replace("\r", "")
    marker = "[Start thinking]"
    removed = marker in out
    if removed:
        out = out.split(marker, 1)[1]
    lines = []
    for ln in out.splitlines():
        if ln.startswith("> ") or "Prompt:" in ln or "Exiting" in ln:
            continue
        if re.match(r"^\s*(/|available commands|-----)", ln):
            continue
        if re.match(
            r"^\s*(llama_|llm_load|load_|print_info|main:|build:|model |modalities|ftype|n_ctx|libggml)",
            ln,
        ):
            continue
        lines.append(ln)
    text = "\n".join(lines).strip()
    if prompt:
        tail = prompt.strip()[-40:]
        if tail and text[:200].find(tail) != -1:
            removed = False
    return text, removed


def local(
    prompt: str,
    seed: int,
    n_predict: int = 1600,
    timeout: int = 300,
    model_path: Path | None = None,
) -> tuple[str, str, dict]:
    path = model_path or MODEL
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write(prompt)
        pf = f.name
    try:
        cmd = (
            f"{LLAMA} -m {path} -f {pf} -n {n_predict} --seed {seed} "
            f"--temp 0.7 --no-warmup -t 4 --simple-io -st"
        )
        r = subprocess.run(
            ["script", "-qec", cmd, "/dev/null"],
            capture_output=True, text=True, timeout=timeout,
        )
        text, ok = clean_local(r.stdout, prompt)
        if not ok:
            return text, "echo", {}
        return text, "", {}
    except subprocess.TimeoutExpired:
        return "<TIMEOUT>", "timeout", {}
    finally:
        os.unlink(pf)


# ------------------------------------------------------------------- dispatch
def run(
    prompt: str,
    seed: int | None,
    backend: str = "local",
    max_tokens: int = 1600,
    timeout: int = 300,
    model: str | None = None,
) -> tuple[str, str, dict]:
    if backend == "deepseek":
        return deepseek(prompt, seed, max_tokens=max_tokens,
                        model=model or DEEPSEEK_DEFAULT_MODEL, timeout=timeout)
    if backend == "ergo":
        return ergo(prompt, seed, max_tokens=max_tokens,
                    model=model or ERGO_MODEL, timeout=timeout)
    if backend == "openrouter":
        return openrouter(prompt, seed, max_tokens=max_tokens,
                          model=model or OPENROUTER_DEFAULT_MODEL, timeout=timeout)
    if backend == "gemini":
        return gemini(
            prompt, seed, max_tokens=max_tokens,
            model=model or GEMINI_DEFAULT_MODEL, timeout=timeout,
        )
    return local(prompt, seed if seed is not None else 1, n_predict=max_tokens, timeout=timeout)
