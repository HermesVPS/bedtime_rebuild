# bedtime_rebuild

Bedtime story engine, rebuilt from the ground up. **Phases 1–6 are built**:
ideation → story development → book writing → character bible → setting bible →
prompt pack (with the canonical story-object export).

## What's here

- `story/` — the engine app:
  - `models.py` — `StoryBrief`, `Concept` (title + logline, duplicate flags),
    `StoryDevelopment` (cast/settings/themes/outline), `Chapter`, `CharacterBible`,
    `SettingBible`, `PromptPack`, `ModelCall` (per-call cost tracking).
  - `llm.py` — swappable client: DeepSeek (default `deepseek-flash`) / OpenAI /
    Gemini / Perplexity / OpenRouter, env-driven, records token usage + cost;
    `generate_image()` for the illustration phase (Gemini nano-banana + OpenAI).
  - `ideation.py` — concept generation with a three-layer repetition guard
    (prompt-side avoid-list, local title/shingle similarity, semantic embeddings).
  - `development.py` — concept → characters/settings/themes/plot outline.
  - `writing.py` — outline → chapter prose, continuity-aware, capped tokens.
  - `character_bible.py` — cast → canonical illustrated profiles (visual
    description, voice style, continuity notes, reference-portrait image prompt).
  - `setting_bible.py` — places → reference plates + consolidated story-world setting.
  - `prompt_pack.py` — chapters split into scenes (verbatim text) with image +
    image-to-video prompts.
  - `story_object.py` — assembles the canonical JSON contract (title, characters,
    setting, scenes) consumed by the render phases.
  - `parsing.py` / `style.py` / `context.py` — shared JSON salvage, illustration
    style prefix, cast/setting prompt summaries.
  - Web pages: `/` (ideate), `/brief/<id>/`, `/development/<id>/`, `/book/<id>/`,
    `/bibles/<id>/`, `/prompts/<id>/`, `/story-object/<id>.json`.
- `story-objects/` — exported story-object JSON (the engine's deliverable).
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
# 1. ideate
manage.py ideate --topic courage --age 4-6 --count 5
# 2. develop a concept into structure
manage.py develop --concept-id 8 --chapters 6
# 3. write the book
manage.py write --development-id 1 --words 450
# 4-5. character + setting bibles
manage.py character_bible --development-id 1
manage.py setting_bible --development-id 1
# 6. prompt pack (scenes + image/motion prompts)
manage.py prompt_pack --development-id 1            # --force to rebuild
# export the canonical story object
manage.py story_object --development-id 1 --out story-objects/my-story.json
```

All commands take `--provider` / `--model` to pressure-test models.

## Pressure-testing models

- Env: `LLM_PROVIDER` (`deepseek`|`openai`|`gemini`|`perplexity`|`openrouter`), `LLM_MODEL`.
- `manage.py models --provider X` lists a provider's live models (newest first).
- Per-run: the form's provider dropdown, or `--provider` / `--model` flags.
- Every call is logged in `ModelCall` with tokens + `$` cost so you can compare
  quality vs price across providers.
