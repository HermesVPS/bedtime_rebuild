"""Clean, swappable LLM client.

Entry points:
  - `chat()` — text generation. Providers are OpenAI-compatible (DeepSeek,
    OpenAI, Perplexity, OpenRouter, Gemini) and chosen by name; model/
    temperature/tokens are overridable per call so we can pressure-test which
    model fits best. Every call is recorded in `story.ModelCall` for cost.
  - `generate_image()` — image generation for the illustration phase (Gemini
    nano-banana line, plus OpenAI).
"""
import base64
import json
import logging
import urllib.request

from django.conf import settings
from openai import OpenAI

logger = logging.getLogger(__name__)

# Provider defaults. Model IDs are a snapshot (checked 2026-11-30) and are
# overridable via LLM_MODEL env, the web form, or --model flag. Run
# `manage.py models --provider <name>` to see the live list, newest first.
# Token prices are approximate and model-specific — override via env if you
# need exact cost tracking.
PROVIDERS = {
    "deepseek": {
        "base_url": "https://api.deepseek.com",
        "key_attr": "DEEPSEEK_API_KEY",
        "model": "deepseek-flash",           # DeepSeek-V4.1-Flash (also: deepseek-v4-pro)
        "in_cost": 0.27e-6,
        "out_cost": 1.10e-6,
    },
    "openai": {
        "base_url": None,
        "key_attr": "OPENAI_API_KEY",
        "model": "gpt-6.2-sol",
        "in_cost": 2.5e-6,
        "out_cost": 10e-6,
    },
    "perplexity": {
        "base_url": "https://api.perplexity.ai",
        "key_attr": "PERPLEXITY_API_KEY",
        "model": "sonar",                    # also: sonar-pro, sonar-reasoning
        "in_cost": 3.0e-6,
        "out_cost": 15e-6,
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "key_attr": "OPENROUTER_API_KEY",
        "model": "anthropic/claude-fable-5.2",
        "in_cost": 3.0e-6,
        "out_cost": 15e-6,
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "key_attr": "GOOGLE_API_KEY",
        # FREE-tier models: gemini-3.6-flash (default), gemini-3.8-flash,
        # gemini-3.5-flash-lite. gemini-4-neon is PAID-tier only.
        "model": "gemini-3.6-flash",
        "in_cost": 0.0,      # $0 on free tier (paid flash ≈ $0.75/$3.75 per 1M)
        "out_cost": 0.0,
    },
}

# Image models for the illustration phase. "nano" = Gemini's nano-banana line.
IMAGE_MODELS = {
    "gemini": "gemini-nano-banana-2.1",
    "openai": "gpt-image-2.6-sunburst",
}


def chat(prompt, *, provider=None, model=None, system="You are a helpful assistant.",
         temperature=None, max_tokens=None, json_mode=False, task=""):
    provider = provider or settings.LLM_PROVIDER
    if provider not in PROVIDERS:
        raise ValueError(f"unknown provider '{provider}' (choices: {list(PROVIDERS)})")

    meta = PROVIDERS[provider]
    key = getattr(settings, meta["key_attr"], "")
    if not key:
        raise RuntimeError(f"{meta['key_attr']} is not set (provider '{provider}')")

    client = OpenAI(api_key=key, base_url=meta["base_url"]) if meta["base_url"] else OpenAI(api_key=key)
    model = model or settings.LLM_MODEL or meta["model"]
    temperature = settings.LLM_TEMPERATURE if temperature is None else temperature
    max_tokens = max_tokens or settings.LLM_MAX_TOKENS

    kwargs = dict(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    )
    # Newer OpenAI models (gpt-5/6, o-series) reject any temperature but the
    # default 1, so omit it there. Other providers honor 0.0-2.0.
    if provider != "openai":
        kwargs["temperature"] = temperature
    # OpenAI gpt-* models want max_completion_tokens; OpenAI-compatible hosts want max_tokens.
    if provider == "openai":
        kwargs["max_completion_tokens"] = max_tokens
    else:
        kwargs["max_tokens"] = max_tokens
    # Gemini's OpenAI-compat layer is inconsistent with response_format
    # json_object, so skip it there — callers fall back to prompting + lenient
    # JSON parsing (see story.ideation._parse).
    if json_mode and provider != "gemini":
        kwargs["response_format"] = {"type": "json_object"}

    logger.info("chat → %s/%s (task=%s)", provider, model, task or "-")
    logger.debug("request: temperature=%s max_tokens=%s json_mode=%s", temperature, max_tokens, json_mode)

    resp = client.chat.completions.create(**kwargs)
    content = resp.choices[0].message.content
    usage = resp.usage
    cost = (usage.prompt_tokens * meta["in_cost"]) + (usage.completion_tokens * meta["out_cost"])
    logger.info("chat done: %d in / %d out tokens · $%.5f", usage.prompt_tokens, usage.completion_tokens, cost)

    from .models import ModelCall
    ModelCall.objects.create(
        provider=provider, model=model, task=task,
        input_tokens=usage.prompt_tokens, output_tokens=usage.completion_tokens, cost=cost,
    )
    return content


EMBED_MODEL = "text-embedding-3-small"


def embed(text, *, model=EMBED_MODEL):
    """Return an embedding vector (list[float]) for a single text via OpenAI."""
    key = getattr(settings, "OPENAI_API_KEY", "")
    if not key:
        raise RuntimeError("OPENAI_API_KEY not set (needed for embeddings)")
    logger.info("embed → %s (%d chars)", model, len(text))
    client = OpenAI(api_key=key)
    resp = client.embeddings.create(model=model, input=[text])
    vec = resp.data[0].embedding
    logger.debug("embed done: %d dims", len(vec))
    return vec


def generate_image(prompt, *, provider="gemini", model=None):
    """Generate an image, returning raw image bytes.

    Ready for the illustration phase (not yet wired to a view). Gemini uses the
    native nano-banana REST endpoint; OpenAI uses the Images API.
    """
    if provider == "gemini":
        return _gemini_image(prompt, model or IMAGE_MODELS["gemini"])
    if provider == "openai":
        return _openai_image(prompt, model or IMAGE_MODELS["openai"])
    raise ValueError(f"unsupported image provider '{provider}' (gemini|openai)")


def _gemini_image(prompt, model):
    key = getattr(settings, "GOOGLE_API_KEY", "")
    if not key:
        raise RuntimeError("GOOGLE_API_KEY not set")
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE"]},
    }).encode()
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
        data=body, method="POST",
        headers={"Content-Type": "application/json"},
    )
    data = json.loads(urllib.request.urlopen(req, timeout=180).read())
    for part in data["candidates"][0]["content"]["parts"]:
        if "inlineData" in part:
            return base64.b64decode(part["inlineData"]["data"])
    raise RuntimeError("no image in Gemini response")


def _openai_image(prompt, model):
    client = OpenAI(api_key=getattr(settings, "OPENAI_API_KEY", ""))
    resp = client.images.generate(model=model, prompt=prompt, n=1, size="1536x1024")
    item = resp.data[0]
    if getattr(item, "b64_json", None):
        return base64.b64decode(item.b64_json)
    return urllib.request.urlopen(item.url, timeout=120).read()
