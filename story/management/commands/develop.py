"""Develop a concept into story structure (phase 2), from the terminal.

Usage:
    manage.py develop --concept-id 3
    manage.py develop --concept-id 3 --chapters 10 --provider openai
    manage.py develop                 # uses the selected concept, else latest
"""
from django.core.management.base import BaseCommand

from story.development import develop_concept
from story.models import Concept


class Command(BaseCommand):
    help = "Develop a selected concept into characters/settings/themes/outline."

    def add_arguments(self, parser):
        parser.add_argument("--concept-id", type=int)
        parser.add_argument("--chapters", type=int, default=8)
        parser.add_argument("--provider")
        parser.add_argument("--model")

    def handle(self, *args, **opts):
        concept = None
        if opts["concept_id"]:
            concept = Concept.objects.get(id=opts["concept_id"])
        else:
            concept = (Concept.objects.filter(selected=True).first()
                       or Concept.objects.order_by("-created_at").first())
        if not concept:
            self.stderr.write("No concept found — generate concepts first.")
            return

        self.stdout.write(f"Developing '{concept.title}' ({opts['chapters']} chapters)...\n")
        dev = develop_concept(concept, chapters=opts["chapters"],
                              provider=opts["provider"], model=opts["model"])
        if not dev:
            self.stderr.write("Development failed.")
            return

        self.stdout.write(f"CHARACTERS ({len(dev.characters)}):")
        for c in dev.characters:
            self.stdout.write(f"  - {c.get('name', '?')} — {c.get('role', '?')}")
        self.stdout.write(f"\nSETTINGS ({len(dev.settings)}):")
        for s in dev.settings:
            self.stdout.write(f"  - {s.get('name', '?')}")
        self.stdout.write(f"\nTHEMES: {', '.join(dev.themes)}")
        self.stdout.write(f"\nOUTLINE ({len(dev.plot_outline)} chapters):")
        for ch in dev.plot_outline:
            self.stdout.write(f"  {ch.get('chapter', '?')}. {ch.get('title', '?')}")
