from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import IdeationForm
from .ideation import generate_concepts
from .models import Concept, StoryBrief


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
    return redirect("story:brief", brief_id=c.brief_id)
