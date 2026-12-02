"""Book writing — turn a story development into chapter-by-chapter prose (phase 3).

Each chapter is written from its plot_outline entry with the full cast, settings
and themes supplied for consistency. The previous chapter's ending is fed to the
next prompt so the book flows and does not repeat beats — the same anti-repetition
concern as ideation, applied at chapter level.
"""
import logging

from . import llm
from .models import Chapter, StoryDevelopment

logger = logging.getLogger(__name__)

SYSTEM = (
    "You are a children's bedtime-story author. You write warm, read-aloud prose "
    "with simple sentences, consistent characters and settings, and a gentle, "
    "soothing rhythm suitable for reading at bedtime."
)


def _fmt_cast(dev):
    lines = []
    for c in dev.characters:
        lines.append(
            f"- {c.get('name', '?')} ({c.get('role', '?')}): "
            f"{c.get('personality', '')} — {c.get('appearance', '')}"
        )
    return "\n".join(lines)


def _fmt_settings(dev):
    return "\n".join(
        f"- {s.get('name', '?')}: {s.get('description', '')}" for s in dev.settings
    )


def _prev_tail(content, chars=400):
    return content[-chars:] if content else ""


def _build_prompt(dev, entry, words, prev_content, final):
    brief = dev.concept.brief
    prompt = (
        f"Write chapter {entry.get('chapter', '?')} of the children's bedtime book "
        f"'{dev.concept.title}'.\n\n"
        f"STORY: {dev.concept.logline}\n"
        f"AGE GROUP: {brief.age_group}\n"
        f"MOOD: {brief.mood}\n\n"
        f"CHARACTERS — keep names, appearance and personality consistent:\n{_fmt_cast(dev)}\n\n"
        f"SETTINGS:\n{_fmt_settings(dev)}\n\n"
        f"THEMES to weave in naturally (do NOT state them outright): {', '.join(dev.themes)}\n\n"
        f"THIS CHAPTER:\nTitle: {entry.get('title', '?')}\nSummary: {entry.get('summary', '?')}\n"
    )
    if prev_content:
        prompt += (
            f"\nPREVIOUS CHAPTER ENDING (for continuity — do NOT repeat these events):\n"
            f"...{_prev_tail(prev_content)}\n"
        )
    if final:
        prompt += "\nThis is the FINAL chapter — end with a warm, comforting resolution, not a cliffhanger.\n"
    else:
        prompt += "\nEnd with a gentle hook that leads naturally into the next chapter.\n"
    prompt += (
        f"\nWrite the chapter as warm read-aloud bedtime prose, around {words} words. "
        "Use simple, soothing sentences. Return ONLY the prose — no chapter heading, "
        "no title, no markdown."
    )
    return prompt


def write_chapter(dev, entry, words=450, provider=None, model=None, prev_content="", final=False,
                  max_tokens=1500, retries=2):
    """Write a single chapter from one plot_outline entry. Returns the Chapter."""
    prompt = _build_prompt(dev, entry, words, prev_content, final)
    logger.info("write_chapter: ch%s '%s' (%d words) provider=%s",
                entry.get("chapter"), entry.get("title"), words, provider or "env-default")
    logger.debug("prompt (first 300 chars): %s", prompt[:300])

    # Reasoning models (deepseek-v4-pro) can burn their token budget on
    # chain-of-thought and return an empty `content`. Retry a couple of times.
    content = ""
    for attempt in range(1, retries + 1):
        content = (llm.chat(prompt, provider=provider, model=model, system=SYSTEM,
                            json_mode=False, max_tokens=max_tokens, task="book-writing") or "").strip()
        if content:
            break
        logger.warning("chapter %s attempt %d/%d returned empty content",
                       entry.get("chapter"), attempt, retries)
    if not content:
        logger.error("chapter %s failed: empty content after %d attempts",
                     entry.get("chapter"), retries)

    chapter, _ = Chapter.objects.update_or_create(
        development=dev,
        number=entry.get("chapter"),
        defaults={
            "title": entry.get("title", ""),
            "content": content,
            "provider": provider or "",
            "model": model or "",
        },
    )
    logger.info("chapter %s written: %d chars", chapter.number, len(content))
    return chapter


def write_book(dev, words=450, provider=None, model=None, max_tokens=1500, force=False):
    """Write every chapter of `dev.plot_outline` in order, threading continuity.

    Skips chapters that already have content unless `force=True`, so re-running
    cheaply fills only the gaps (e.g. after an empty-chapter failure).
    """
    logger.info("write_book: '%s' — %d chapters", dev.concept.title, len(dev.plot_outline))
    prev_content = ""
    chapters = []
    total = len(dev.plot_outline)
    for idx, entry in enumerate(dev.plot_outline):
        existing = Chapter.objects.filter(development=dev, number=entry.get("chapter")).first()
        if existing and existing.content and not force:
            logger.info("chapter %s already written — skipping", entry.get("chapter"))
            chapters.append(existing)
            prev_content = existing.content
            continue
        ch = write_chapter(dev, entry, words=words, provider=provider, model=model,
                           prev_content=prev_content, final=(idx == total - 1), max_tokens=max_tokens)
        prev_content = ch.content if ch else prev_content
        chapters.append(ch)

    empties = [c.number for c in chapters if not (c and c.content)]
    if empties:
        logger.warning("write_book done: %d chapters, EMPTY: %s", len(chapters), empties)
    else:
        logger.info("write_book done: %d chapters", len(chapters))
    return chapters
