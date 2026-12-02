from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .development import develop_concept
from .forms import IdeationForm
from .ideation import generate_concepts
from .models import Concept, StoryBrief, StoryDevelopment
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
