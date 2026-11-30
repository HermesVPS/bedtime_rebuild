# bedtime_rebuild

Bedtime story engine, rebuilt from the ground up. **Phase 1 = ideation** — generate
story concepts with built-in repetition checks and swappable LLM providers.

## What's here

- `story/` — the engine app:
  - `models.py` — `StoryBrief` (the brief), `Concept` (title + logline, with
    duplicate flags), `ModelCall` (per-call cost tracking).
  - `llm.py` — swappable client: DeepSeek / OpenAI / Gemini / Perplexity /
    OpenRouter, env-driven, records token usage + cost; `generate_image()`
    for the illustration phase (Gemini nano-banana + OpenAI).
  - `ideation.py` — concept generation with a two-layer repetition guard
    (prompt-side avoid-list + local title/shingle similarity).
  - web form (`/`) + results page + `manage.py ideate` CLI.
- `_settings/` — minimal clean Django settings (SQLite, no SaaS baggage).

## Setup

```bash
python3.13 -m venv .venv
.venv/bin/pip install -e .          # or: pip install django openai python-decouple
cp .env.example .env                # fill in your API keys
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
```

## CLI

```bash
.venv/bin/python manage.py ideate --topic courage --age 4-6 --count 5
.venv/bin/python manage.py ideate --topic space --provider openai   # pressure-test models
```

## Pressure-testing models

- Env: `LLM_PROVIDER` (`deepseek`|`openai`|`gemini`|`perplexity`|`openrouter`), `LLM_MODEL`.
- `manage.py models --provider X` lists a provider's live models (newest first).
- Per-run: the form's provider dropdown, or `--provider` / `--model` flags.
- Every call is logged in `ModelCall` with tokens + `$` cost so you can compare
  quality vs price across providers.
