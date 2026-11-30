"""Clean, swappable LLM client.

One entry point: `chat()`. Providers are OpenAI-compatible (DeepSeek, OpenAI,
Perplexity, OpenRouter) and chosen by name; model/temperature/tokens are
overridable per call so we can pressure-test which model fits best. Every call
is recorded in `story.ModelCall` for cost comparison.
"""
from django.conf import settings
from openai import OpenAI

# provider -> (base_url or None, settings key attr, default model, $/input-token, $/output-token)
PROVIDERS = {
    "deepseek": {
        "base_url": "https://api.deepseek.com",
        "key_attr": "DEEPSEEK_API_KEY",
        "model": "deepseek-chat",
        "in_cost": 0.27e-6,
        "out_cost": 1.10e-6,
    },
    "openai": {
        "base_url": None,
        "key_attr": "OPENAI_API_KEY",
        "model": "gpt-4o",
        "in_cost": 2.5e-6,
        "out_cost": 10e-6,
    },
    "perplexity": {
        "base_url": "https://api.perplexity.ai",
        "key_attr": "PERPLEXITY_API_KEY",
        "model": "sonar",
        "in_cost": 3.0e-6,
        "out_cost": 15e-6,
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "key_attr": "OPENROUTER_API_KEY",
        "model": "anthropic/claude-3.5-sonnet",
        "in_cost": 3.0e-6,
        "out_cost": 15e-6,
    },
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
        temperature=temperature,
    )
    # OpenAI gpt-* models want max_completion_tokens; OpenAI-compatible hosts want max_tokens.
    if provider == "openai":
        kwargs["max_completion_tokens"] = max_tokens
    else:
        kwargs["max_tokens"] = max_tokens
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    resp = client.chat.completions.create(**kwargs)
    content = resp.choices[0].message.content
    usage = resp.usage

    from .models import ModelCall
    ModelCall.objects.create(
        provider=provider,
        model=model,
        task=task,
        input_tokens=usage.prompt_tokens,
        output_tokens=usage.completion_tokens,
        cost=(usage.prompt_tokens * meta["in_cost"]) + (usage.completion_tokens * meta["out_cost"]),
    )
    return content
