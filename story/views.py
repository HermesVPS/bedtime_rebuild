import json

from django.contrib import messages
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify

from .character_bible import build_character_bible
from .development import develop_concept
from .forms import IdeationForm
from .ideation import generate_concepts
from .models import Concept, StoryBrief, StoryDevelopment
from .prompt_pack import build_prompt_pack
from .setting_bible import build_setting_bible
from .story_object import build_story_object
from .writing import write_book


def ideate(request):
    briefs = StoryBrief.objects.prefetch_related("concepts").all()[:5]
    if request.method == "POST":
        form = IdeationForm(request.POST)
        if form.is_valid():
            brief = form.save()
            try:
                concepts = generate_concepts(
                    brief,
                    count=form.cleaned_data["count"],
                    provider=form.cleaned_data.get("provider") or None,
                )
            except Exception as e:  # surface model/key errors instead of a 500
                messages.error(request, f"Generation failed: {e}")
                return render(request, "story/ideate.html", {"form": form, "briefs": briefs})
            dups = sum(1 for c in concepts if c["duplicate"])
            messages.success(request, f"Generated {len(concepts)} concepts ({dups} flagged as repeats).")
            return redirect("story:brief", brief_id=brief.id)
    else:
        form = IdeationForm()
    return render(request, "story/ideate.html", {"form": form, "briefs": briefs})


def brief(request, brief_id):
    b = get_object_or_404(StoryBrief, pk=brief_id)
    return render(request, "story/brief.html", {"brief": b, "concepts": b.concepts.all()})


def select(request, concept_id):
    c = get_object_or_404(Concept, pk=concept_id)
    c.selected = True
    c.save()
    return redirect("story:development", concept_id=c.id)


def development(request, concept_id):
    concept = get_object_or_404(Concept, pk=concept_id)
    dev = StoryDevelopment.objects.filter(concept=concept).first()
    if request.method == "POST":
        try:
            dev = develop_concept(concept, provider=request.POST.get("provider") or None)
            if not dev:
                messages.error(request, "Story development failed — could not parse the model response.")
            else:
                messages.success(request, "Story developed.")
        except Exception as e:
            messages.error(request, f"Story development failed: {e}")
    return render(request, "story/development.html", {"concept": concept, "development": dev})


def book(request, development_id):
    dev = get_object_or_404(StoryDevelopment, pk=development_id)
    chapters = dev.chapters.all()
    if request.method == "POST":
        try:
            chapters = write_book(dev, provider=request.POST.get("provider") or None)
            messages.success(request, f"Wrote {len(chapters)} chapters.")
        except Exception as e:
            messages.error(request, f"Book writing failed: {e}")
    return render(request, "story/book.html", {"development": dev, "chapters": chapters})


def bibles(request, development_id):
    """Phase 4 + 5: build/see the character and setting bibles for a development."""
    dev = get_object_or_404(StoryDevelopment, pk=development_id)
    if request.method == "POST":
        action = request.POST.get("action")
        provider = request.POST.get("provider") or None
        try:
            if action == "character":
                bible = build_character_bible(dev, provider=provider)
                if bible:
                    messages.success(request, f"Character bible built ({len(bible.characters)} characters).")
                else:
                    messages.error(request, "Character bible failed — could not parse the model response.")
            elif action == "setting":
                bible = build_setting_bible(dev, provider=provider)
                if bible:
                    messages.success(request, f"Setting bible built ({len(bible.settings)} places).")
                else:
                    messages.error(request, "Setting bible failed — could not parse the model response.")
        except Exception as e:
            messages.error(request, f"Bible build failed: {e}")
        return redirect("story:bibles", development_id=dev.id)

    return render(request, "story/bibles.html", {
        "development": dev,
        "character_bible": getattr(dev, "character_bible", None),
        "setting_bible": getattr(dev, "setting_bible", None),
    })


def prompts(request, development_id):
    """Phase 6: build/see the scene prompt pack and export the story object."""
    dev = get_object_or_404(StoryDevelopment, pk=development_id)
    if request.method == "POST":
        provider = request.POST.get("provider") or None
        force = request.POST.get("force") == "1"
        try:
            pack = build_prompt_pack(dev, provider=provider, force=force)
            if pack:
                messages.success(request, f"Prompt pack built ({len(pack.scenes)} scenes).")
            else:
                messages.error(request, "Prompt pack failed — write the book first.")
        except Exception as e:
            messages.error(request, f"Prompt pack failed: {e}")
        return redirect("story:prompts", development_id=dev.id)

    return render(request, "story/prompts.html", {
        "development": dev,
        "pack": getattr(dev, "prompt_pack", None),
        "character_bible": getattr(dev, "character_bible", None),
        "setting_bible": getattr(dev, "setting_bible", None),
    })


def story_object_json(request, development_id):
    """Download the canonical story object (phases 4-6 assembled) as JSON."""
    dev = get_object_or_404(StoryDevelopment, pk=development_id)
    try:
        obj = build_story_object(dev)
    except ValueError as e:
        return HttpResponseBadRequest(str(e), content_type="text/plain")
    body = json.dumps(obj, indent=2, ensure_ascii=False) + "\n"
    resp = HttpResponse(body, content_type="application/json")
    filename = f"{slugify(dev.concept.title) or 'story'}-story-object.json"
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp
