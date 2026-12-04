"""Shared helpers for all pipelines: token counting, cost accounting and Gemini calls."""
import os
import re
import threading
import time

import tiktoken
from dotenv import load_dotenv

load_dotenv()

# Windows without Developer Mode/admin can't create symlinks, which makes
# huggingface_hub's cache system (used by fastembed for pipeline2's embedder)
# silently produce incomplete model caches across retries -- some files land
# via the symlink path and fail, others via a fallback that succeeds, leaving
# a cache missing e.g. tokenizer_config.json. Disabling symlinks entirely
# makes every file use the same (slower but reliable) plain-copy path.
os.environ.setdefault('HF_HUB_DISABLE_SYMLINKS', '1')

enc = tiktoken.get_encoding('cl100k_base')

# Model is env-configurable so a retired model never breaks the pipelines (gemini-2.0-flash
# was retired by Google in 2026). Default to the current stable flash tier; override with
# GEMINI_MODEL in .env (e.g. gemini-2.5-flash, gemini-3.5-flash, or gemini-flash-latest).
GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash')

# Key pool: GEMINI_API_KEY is the primary, GEMINI_API_KEY_2 .. GEMINI_API_KEY_9 are
# fallbacks. A free-tier key that hits its quota (429) or is revoked (401/403) hands
# the call to the next key instead of stalling the request. Slots are logged by
# number, never by key.
_GEMINI_KEYS = list(dict.fromkeys(
    k.strip() for k in [os.getenv('GEMINI_API_KEY')] +
    [os.getenv(f'GEMINI_API_KEY_{i}') for i in range(2, 10)] if k and k.strip()
))

_clients: dict = {}
_active = 0
_dead: set = set()
_pool_lock = threading.Lock()


def _pool_client(i: int):
    """Return the Gemini client for key slot `i`, creating it on first use."""
    with _pool_lock:
        if i not in _clients:
            from google import genai
            _clients[i] = genai.Client(api_key=_GEMINI_KEYS[i])
        return _clients[i]


def setup_gemini():
    """Return a client for the active API key; raise if no key is configured."""
    if not _GEMINI_KEYS:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set")
    return _pool_client(_active)


def count_tokens(text: str) -> int:
    """Count tokens with tiktoken (the cross-pipeline comparison basis)."""
    return len(enc.encode(text))


def make_result(pipeline: str, answer: str, prompt_tok: int, comp_tok: int, latency: float) -> dict:
    """Build the result dict every pipeline returns, including total tokens and cost."""
    total = prompt_tok + comp_tok
    # gemini-2.5-flash pricing (non-thinking, ≤200K context): $0.15/1M input, $0.60/1M output
    # Override with GEMINI_INPUT_PRICE / GEMINI_OUTPUT_PRICE env vars if using a different model.
    input_price  = float(os.getenv('GEMINI_INPUT_PRICE',  '0.15'))   # per 1M tokens
    output_price = float(os.getenv('GEMINI_OUTPUT_PRICE', '0.60'))   # per 1M tokens
    cost = (prompt_tok * input_price + comp_tok * output_price) / 1_000_000
    return {
        'pipeline':          pipeline,
        'answer':            answer,
        'prompt_tokens':     prompt_tok,
        'completion_tokens': comp_tok,
        'total_tokens':      total,
        'latency_s':         latency,
        'cost_usd':          round(cost, 6),
    }


def _extract_text(response) -> str:
    """Extract text from a Gemini response, handling thinking-token responses where
    response.text raises ValueError instead of returning None."""
    # Fast path: works for standard (non-thinking) responses
    try:
        text = response.text
        if text:
            return text.strip()
    except (ValueError, AttributeError):
        pass

    # Slow path: iterate parts, collect only text parts (skip thought parts)
    try:
        parts = response.candidates[0].content.parts
        texts = [p.text for p in parts if hasattr(p, 'text') and p.text and not getattr(p, 'thought', False)]
        return " ".join(texts).strip()
    except Exception:
        pass

    return ""


# Actual token usage reported by the Gemini API for the LAST generate call
# (the brief requires actual API usage whenever available; tiktoken remains the
# cross-pipeline comparison basis and is disclosed as an estimate). Read this
# right after gemini_generate() returns.
LAST_USAGE: dict = {}


def _next_key(exclude: set) -> int | None:
    """First live key slot after the active one that isn't in `exclude`."""
    n = len(_GEMINI_KEYS)
    for step in range(1, n + 1):
        i = (_active + step) % n
        if i not in _dead and i not in exclude:
            return i
    return None


def gemini_generate(client, prompt: str, max_tokens: int = 400) -> str:
    """`client` is kept for call-site compatibility; the call runs on the key pool."""
    global _active
    from google.genai import types
    # Gemini 2.5+ models "think" by default, which adds latency and can consume the
    # output budget. Disable it so generation stays fast and non-thinking. Older models
    # that don't support thinking simply ignore this config.
    cfg_kwargs = dict(temperature=0.0, max_output_tokens=max_tokens)
    # 2.x models switch thinking off with thinking_budget=0; later models reject that
    # (400 INVALID_ARGUMENT) and take thinking_level instead.
    try:
        if GEMINI_MODEL.startswith('gemini-2'):
            cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
        else:
            cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level='minimal')
    except Exception:
        pass
    if not _GEMINI_KEYS:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set")
    max_attempts = 8 + 2 * len(_GEMINI_KEYS)
    limited: set = set()   # slots that hit a rate limit during this call
    for attempt in range(max_attempts):
        slot = _active
        try:
            response = _pool_client(slot).models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(**cfg_kwargs),
            )
            global LAST_USAGE
            try:
                u = response.usage_metadata
                LAST_USAGE = {
                    "api_prompt_tokens": u.prompt_token_count,
                    "api_output_tokens": u.candidates_token_count,
                    "api_total_tokens": u.total_token_count,
                }
            except Exception:
                LAST_USAGE = {}
            return _extract_text(response)
        except Exception as e:
            err = str(e)
            err_l = err.lower()
            # Match status codes/names, not the word 'rate' -- every error body contains
            # "GenerateContent", which made auth failures look like rate limits.
            # A key is out for the rest of this process if it is rejected, if the model
            # is closed to its project ("no longer available to new users"), or if its
            # DAILY quota is spent -- waiting a minute cannot fix any of those.
            bad_key = any(s in err for s in ('401', '403', 'UNAUTHENTICATED',
                                              'PERMISSION_DENIED', 'API_KEY_INVALID'))
            model_closed = '404' in err and 'no longer available' in err_l
            daily_spent = 'PerDay' in err
            rate_limited = '429' in err or 'RESOURCE_EXHAUSTED' in err or 'quota' in err_l
            # 503/UNAVAILABLE (and transient 500s) are the server's problem, not the
            # caller's -- without a retry here every such blip surfaces as an exception,
            # and in eval that turns an infra hiccup into a spurious FAIL verdict.
            transient = '503' in err or 'unavailable' in err_l or 'overloaded' in err_l or '500' in err
            if bad_key or model_closed or daily_spent:
                _dead.add(slot)
                nxt = _next_key(set())
                if nxt is None:
                    raise
                why = 'rejected' if bad_key else 'model unavailable' if model_closed else 'daily quota spent'
                print(f'  [gemini] key {slot + 1} {why}, switching to key {nxt + 1}', flush=True)
                _active = nxt
                continue
            if rate_limited or transient:
                # Another key (a different project) is usually served straight away.
                limited.add(slot)
                nxt = _next_key(limited)
                if nxt is not None:
                    why = 'rate-limited' if rate_limited else 'overloaded'
                    print(f'  [gemini] key {slot + 1} {why}, switching to key {nxt + 1}', flush=True)
                    _active = nxt
                    continue
                limited.clear()   # every live key is limited: wait, then go round again
            if (rate_limited or transient) and attempt < max_attempts - 1:
                # The API tells us the exact wait in its error body (e.g. "retryDelay":
                # "49s") -- free-tier per-minute quotas can require longer waits than a
                # short fixed backoff ceiling ever reaches, so honor the server's number
                # when present instead of guessing.
                m = re.search(r"retryDelay['\"]?\s*:\s*['\"]?(\d+)", err)
                if m:
                    wait = int(m.group(1)) + 2
                elif transient and not rate_limited:
                    wait = min(30, 2 * (2 ** attempt))
                else:
                    wait = min(60, 3 * (2 ** attempt))
                label = 'rate limit' if rate_limited else 'server unavailable'
                print(f'  [{label}] waiting {wait}s (attempt {attempt + 1}/{max_attempts})…', flush=True)
                time.sleep(wait)
            else:
                raise
