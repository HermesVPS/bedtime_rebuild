"""Ideation — generate story concepts with built-in repetition checks.

Phase 1 of the rebuild. The repetition guard has two layers:
  1. Prompt-side: the recent history of titles is fed to the model as an
     explicit "do NOT repeat or paraphrase these" list.
  2. Local similarity: each new concept is scored against history and its
     batch-siblings (title word-overlap + shingle Jaccard) and flagged when it
     exceeds the threshold. No embeddings, no extra API cost.
"""
import json
import re

from . import llm
from .models import Concept

SYSTEM = (
    "You are a children's bedtime-story ideator. You invent original, emotionally "
    "resonant story concepts for a specific age group. You deliberately avoid "
    "clichés and never repeat an idea you have already seen, even in paraphrase."
)


def _norm(text):
    return re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower())


def _words(text):
    return set(_norm(text).split())


def _shingles(text, k=3):
    w = _norm(text).split()
    return {" ".join(w[i:i + k]) for i in range(len(w) - k + 1)}


def _jaccard(a, b):
    A, B = _shingles(a), _shingles(b)
    return len(A & B) / len(A | B) if A and B else 0.0


def _title_overlap(a, b):
    A, B = _words(a), _words(b)
    return len(A & B) / len(A | B) if A and B else 0.0


def _similarity(t1, l1, t2, l2):
    return max(_title_overlap(t1, t2), _jaccard(f"{t1} {l1}", f"{t2} {l2}"))


def _build_prompt(brief, count, avoid_titles):
    avoid = "\n".join(f"- {t}" for t in avoid_titles)
    avoid_block = (
        f"\n\nIdeas you must NOT repeat (already generated — do not echo or closely "
        f"paraphrase any of these):\n{avoid}"
    ) if avoid else ""
    theme = "any theme of your choosing" if brief.topic.lower() == "surprise me" else f"theme: {brief.topic}"
    return (
        f"Generate {count} DISTINCT original bedtime-story concepts for children aged "
        f"{brief.age_group}. {theme}. Genre: {brief.genre}. Mood: {brief.mood}. "
        f"Each concept must be clearly different from every other one — no two about the "
        f"same animal, situation, or lesson.{avoid_block}\n\n"
        f'Return strict JSON only: {{"concepts":[{{"title":"...","logline":"one sentence"}}]}}'
    )


def _parse(raw):
    try:
        data = json.loads(raw)
        return [{"title": c["title"], "logline": c["logline"]} for c in data["concepts"]]
    except Exception:
        pass
    out = []
    for m in re.finditer(r'"title"\s*:\s*"([^"]+)"\s*,\s*"logline"\s*:\s*"([^"]+)"', raw):
        out.append({"title": m.group(1), "logline": m.group(2)})
    return out


def generate_concepts(brief, count=10, provider=None, model=None, threshold=0.5):
    """Generate `count` concepts for a brief, flagging any that repeat history."""
    history = list(Concept.objects.values("id", "title", "logline"))
    raw = llm.chat(
        _build_prompt(brief, count, [h["title"] for h in history[-30:]]),
        provider=provider, model=model, system=SYSTEM, json_mode=True, task="ideation",
    )
    parsed = _parse(raw)
    if not parsed:
        return []

    results = []
    for c in parsed:
        worst = None
        for h in history:
            s = _similarity(c["title"], c["logline"], h["title"], h["logline"])
            if s >= threshold and (worst is None or s > worst["score"]):
                worst = {"id": h["id"], "score": s, "title": h["title"]}
        for kept in results:
            s = _similarity(c["title"], c["logline"], kept["title"], kept["logline"])
            if s >= threshold and (worst is None or s > worst["score"]):
                worst = {"id": kept["id"], "score": s, "title": kept["title"]}

        obj = Concept.objects.create(
            brief=brief,
            title=c["title"],
            logline=c["logline"],
            duplicate_of_id=worst["id"] if worst else None,
            similarity=round(worst["score"], 3) if worst else 0.0,
        )
        results.append({"id": obj.id, "title": obj.title, "logline": obj.logline,
                        "duplicate": bool(worst), "similarity": obj.similarity})
    return results
