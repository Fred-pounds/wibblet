"""Ricky's brain providers: bring your own key (or run a model locally, for free).

  gemini      Google Gemini (free key from aistudio.google.com)
  claude      Anthropic Claude (official `anthropic` SDK: pip install anthropic)
  openai      OpenAI
  groq        Groq (free tier, very fast)
  openrouter  OpenRouter (one key, many models, some free)
  ollama      Ollama on this computer (free, offline, no key)
  lmstudio    LM Studio on this computer (free, offline, no key)
  custom      any other OpenAI-compatible server (you give the address)

Keys are saved one per provider in ~/.wibblet/secrets/<provider>.key (folder 0700, file 0600),
only ever sent to that provider, and always in a header, never in a URL.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

from wibblet import core

SECRETS = os.path.join(core.HOME, "secrets")
UA = "Wibblet/1.0"  # some providers (Groq) block Python's default "Python-urllib" User-Agent


class BrainError(Exception):
    pass


PROVIDERS = {
    "gemini": {"label": "Google Gemini", "kind": "gemini", "needs_key": True, "free": "free key",
               "key_url": "https://aistudio.google.com/apikey",
               "base": "https://generativelanguage.googleapis.com/v1beta"},
    "claude": {"label": "Anthropic Claude", "kind": "claude", "needs_key": True, "free": "paid",
               "key_url": "https://platform.claude.com/settings/keys", "default_model": "claude-opus-5-5"},
    "openai": {"label": "OpenAI", "kind": "openai", "needs_key": True, "free": "paid",
               "key_url": "https://platform.openai.com/api-keys", "base": "https://api.openai.com/v1",
               "prefer": ["mini", "nano"]},
    "groq": {"label": "Groq", "kind": "openai", "needs_key": True, "free": "free tier",
             "key_url": "https://console.groq.com/keys", "base": "https://api.groq.com/openai/v1",
             "prefer": ["llama-3.3-70b", "llama", "qwen", "gemma"]},
    "openrouter": {"label": "OpenRouter", "kind": "openai", "needs_key": True, "free": "some free models",
                   "key_url": "https://openrouter.ai/keys", "base": "https://openrouter.ai/api/v1",
                   "prefer": [":free"]},
    "ollama": {"label": "Ollama (on this computer)", "kind": "openai", "needs_key": False, "free": "free, offline",
               "key_url": "https://ollama.com/download", "base": "http://127.0.0.1:11434/v1", "local": True},
    "lmstudio": {"label": "LM Studio (on this computer)", "kind": "openai", "needs_key": False,
                 "free": "free, offline", "key_url": "https://lmstudio.ai", "base": "http://127.0.0.1:1234/v1",
                 "local": True},
    "custom": {"label": "Other OpenAI-compatible server", "kind": "openai", "needs_key": False, "free": "",
               "key_url": "", "base": ""},
}
SKIP_MODELS = ("embed", "whisper", "tts", "audio", "image", "dall-e", "moderation", "guard", "transcribe",
               "realtime", "search", "vision", "rerank")


# ---------------------------------------------------------------- choosing a provider + keys
def current():
    """The provider Ricky uses. Old installs that only have a Gemini key keep using Gemini."""
    p = core.settings().get("brain_provider")
    if p in PROVIDERS:
        return p
    return "gemini" if get_key("gemini") else None


def info(p=None):
    return PROVIDERS[p or current()]


def label(p=None):
    p = p or current()
    return PROVIDERS[p]["label"] if p in PROVIDERS else "my brain"


def _key_file(p):
    return os.path.join(SECRETS, f"{p}.key")


KEY_SHAPES = re.compile(r"(sk-ant-[\w-]{20,}|sk-or-[\w-]{20,}|gsk_\w{20,}|AIza[\w-]{20,}|sk-[\w-]{20,})")


def clean_key(text):
    """People paste all sorts: a whole curl example, 'Bearer ...', quotes. Pull out just the key."""
    text = (text or "").strip().strip("'\"")
    if not text:
        return None
    m = KEY_SHAPES.search(text)
    if m:
        return m.group(1)
    m = re.search(r"Bearer\s+([^\s'\"\\]+)", text)
    if m:
        return m.group(1)
    if re.search(r"\s", text) or len(text) > 300:
        raise BrainError("That doesn't look like a key. Paste just the key itself (one long word, no spaces) 🔑")
    return text


def scrub(msg, k):
    """Never show a key on screen or in a log."""
    msg = str(msg)
    if k:
        msg = msg.replace(k, "••••")
    return KEY_SHAPES.sub("••••", msg)


def get_key(p):
    try:
        with open(_key_file(p)) as f:
            return f.read().strip() or None
    except OSError:
        return None


def save_key(p, k):
    os.makedirs(SECRETS, mode=0o700, exist_ok=True)
    os.chmod(SECRETS, 0o700)
    fd = os.open(_key_file(p), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(k.strip())


def forget_key(p):
    try:
        os.remove(_key_file(p))
    except OSError:
        pass


def base_url(p):
    if p == "custom":
        return (core.settings().get("brain_custom_url") or "").rstrip("/")
    return PROVIDERS[p].get("base", "")


def ready(p):
    """Has everything it needs to try a call (a key, or a local/custom server address)."""
    if p not in PROVIDERS:
        return False
    if PROVIDERS[p]["needs_key"]:
        return bool(get_key(p))
    return bool(base_url(p))


# ---------------------------------------------------------------- HTTP (Gemini + OpenAI-compatible)
def _http(url, body=None, headers=None, timeout=40, who="the brain", retry=True):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", "User-Agent": UA, **(headers or {})},
                                 method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        with e:  # an error response still holds its connection open
            raw = e.read()[:400]
        try:
            err = json.loads(raw).get("error", {})
            msg = err.get("message", "") if isinstance(err, dict) else str(err)
        except Exception:
            msg = raw.decode("utf-8", "replace").strip()  # e.g. a firewall page, not the provider's API
        if e.code == 429:
            raise BrainError(f"I'm out of brain juice for a bit ({who} rate limit). Try again later! 😴")
        if e.code == 401 or ("api key" in msg.lower() or "api_key" in msg.lower()):
            raise BrainError(f"{who} didn't accept that key 🔑 ({msg[:80] or e.code})")
        if e.code == 403:
            raise BrainError(f"{who} blocked the request (403: {msg[:100]})")
        if e.code == 404:
            raise BrainError(f"{who}: model not found (404). {msg[:100]}")
        if e.code >= 500:
            if retry:
                time.sleep(3)
                return _http(url, body, headers, timeout, who, retry=False)
            raise BrainError(f"{who} is busy right now. I'll try again later 🧠💤")
        raise BrainError(f"{who} error {e.code}: {msg[:120]}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        slow = isinstance(e, TimeoutError) or "timed out" in str(e)
        if slow and retry:  # sometimes it's just slow: one more go
            return _http(url, body, headers, timeout, who, retry=False)
        if slow:
            raise BrainError(f"{who} is too slow right now. I'll try again soon 🐢")
        raise BrainError(f"I can't reach {who} right now (offline, or not running?) 📡")


def _gemini_headers(k):
    return {"x-goog-api-key": k or ""}


def _openai_headers(k):
    return {"Authorization": f"Bearer {k}"} if k else {}


def _strip_thinking(text):
    """Local reasoning models (qwen3, deepseek-r1...) may wrap their thoughts in <think> tags."""
    return re.sub(r"<think>.*?(</think>|$)", "", text, flags=re.S).strip()


# ---------------------------------------------------------------- models
def list_models(p, k=None):
    k = k if k is not None else get_key(p)
    kind, who = PROVIDERS[p]["kind"], label(p)
    if kind == "gemini":
        data = _http(base_url(p) + "/models?pageSize=200", headers=_gemini_headers(k), who=who)
        out = []
        for m in data.get("models", []):
            name = m.get("name", "").split("/", 1)[-1]
            if "generateContent" in m.get("supportedGenerationMethods", []):
                out.append(name)
        return out
    if kind == "claude":
        return [PROVIDERS[p]["default_model"], "claude-sonnet-5-5", "claude-haiku-5-5"]
    if not base_url(p):
        raise BrainError("Tell me the server address first (fun brain url http://...)")
    data = _http(base_url(p) + "/models", headers=_openai_headers(k), who=who, timeout=15)
    return [m.get("id", "") for m in data.get("data", []) if m.get("id")]


def pick_model(p, k=None):
    """A sensible default model for a provider (you can always choose another)."""
    kind = PROVIDERS[p]["kind"]
    if kind == "claude":
        return PROVIDERS[p]["default_model"]
    names = [n for n in list_models(p, k) if not any(bad in n.lower() for bad in SKIP_MODELS)]
    if kind == "gemini":
        names = [n for n in names if "gemini" in n and "flash" in n
                 and not any(b in n for b in ("thinking", "learnlm", "robotics", "computer", "live"))]

        def rank(n):
            ver = [float(x) for x in re.findall(r"gemini-(\d+(?:\.\d+)?)", n)] or [0]
            return ("preview" not in n and "exp" not in n, ver[0], "lite" not in n, "latest" not in n)
        if not names:
            raise BrainError("This key can't use any Gemini Flash model 🤔")
        return sorted(names, key=rank)[-1]
    if not names:
        raise BrainError(f"{label(p)} has no chat models I can use" +
                         (" (try: ollama pull qwen3:1.7b)" if p == "ollama" else ""))
    for pref in PROVIDERS[p].get("prefer", []):
        hits = [n for n in names if pref in n.lower()]
        if hits:
            return sorted(hits)[0]
    return names[0]


def model(p):
    """The chosen model for p (picked once, then remembered)."""
    st = core.settings()
    models = dict(st.get("brain_models") or {})
    m = models.get(p) or (st.get("brain_model") if p == "gemini" else None)  # older installs
    if not m:
        m = pick_model(p)
        models[p] = m
        core.set_setting("brain_models", models)
    return m


def set_model(p, m):
    models = dict(core.settings().get("brain_models") or {})
    if m:
        models[p] = m
    else:
        models.pop(p, None)
    core.set_setting("brain_models", models)
    if p == "gemini":
        core.set_setting("brain_model", m)


# ---------------------------------------------------------------- one call
def call(p, system, contents, as_json=False, temperature=0.9, timeout=40, k=None, model_name=None):
    """Send one request. contents: [("user"|"model"|"assistant", text), ...]. Returns the reply text."""
    k = k if k is not None else get_key(p)
    m = model_name or model(p)
    kind, who = PROVIDERS[p]["kind"], label(p)
    if kind == "gemini":
        cfg = {"temperature": temperature, "maxOutputTokens": 2048}
        if as_json:
            cfg["responseMimeType"] = "application/json"
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "model" if r in ("model", "assistant") else "user", "parts": [{"text": t}]}
                             for r, t in contents],
                "generationConfig": cfg}
        try:
            data = _http(f"{base_url(p)}/models/{m}:generateContent", body, _gemini_headers(k), timeout, who)
        except BrainError as e:
            if "404" in str(e):  # model retired: pick again next time
                set_model(p, None)
            raise
        try:
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(x.get("text", "") for x in parts if not x.get("thought")).strip()
        except (KeyError, IndexError):
            return ""
    if kind == "claude":
        return _claude(k, m, system, contents, timeout)
    msgs = [{"role": "system", "content": system}]
    msgs += [{"role": "assistant" if r in ("model", "assistant") else "user", "content": t} for r, t in contents]
    body = {"model": m, "messages": msgs, "temperature": temperature, "max_tokens": 2048, "stream": False}
    if PROVIDERS[p].get("local"):
        timeout = max(timeout, 120)  # small laptops can be slow, and it costs nothing to wait
    data = _http(base_url(p) + "/chat/completions", body, _openai_headers(k), timeout, who)
    try:
        text = data["choices"][0]["message"].get("content") or ""
    except (KeyError, IndexError):
        text = ""
    return _strip_thinking(text)


# Claude through Anthropic's official SDK (optional dependency).
CLAUDE_FALLBACK_MODELS = ("claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5")


def _claude(k, m, system, contents, timeout):
    try:
        import anthropic
    except ImportError:
        raise BrainError("Claude needs Anthropic's Python package. Install it with: "
                         "pip install --user anthropic  (or pipx/venv), then try again 📦")
    # No key saved? The SDK also finds ANTHROPIC_API_KEY or an `ant auth login` sign-in by itself.
    client = anthropic.Anthropic(api_key=k, timeout=timeout) if k else anthropic.Anthropic(timeout=timeout)
    req = {"model": m, "max_tokens": 16000, "system": system,
           "messages": [{"role": "assistant" if r in ("model", "assistant") else "user", "content": t}
                        for r, t in contents]}
    if re.match(r"claude-(opus|sonnet|haiku|fable)-5", m):
        req["output_config"] = {"effort": "low"}  # Ricky's replies are short; keeps them quick
    try:
        if m in CLAUDE_FALLBACK_MODELS:  # if the model declines, the API retries on a fallback model
            resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **req)
        else:
            resp = client.messages.create(**req)
    except anthropic.AuthenticationError:
        raise BrainError("Claude didn't accept that key 🔑")
    except anthropic.PermissionDeniedError:
        raise BrainError("That Claude key isn't allowed to use this model 🔒")
    except anthropic.NotFoundError:
        set_model("claude", None)
        raise BrainError(f"Claude: model {m} not found")
    except anthropic.RateLimitError:
        raise BrainError("I'm out of brain juice for a bit (Claude rate limit). Try again later! 😴")
    except anthropic.APIStatusError as e:
        if e.status_code >= 500:
            raise BrainError("Claude is busy right now. I'll try again later 🧠💤")
        raise BrainError(f"Claude error {e.status_code}: {str(e.message)[:120]}")
    except (anthropic.APITimeoutError, anthropic.APIConnectionError):
        raise BrainError("I can't reach Claude right now (offline?) 📡")
    if resp.stop_reason == "refusal":
        raise BrainError("Claude would rather not answer that one 🙊")
    return "".join(b.text for b in resp.content if b.type == "text").strip()
