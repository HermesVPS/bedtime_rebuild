"""Write the full book (all chapters) for a story development, from the terminal.

Usage:
    manage.py write --development-id 1
    manage.py write --development-id 1 --words 600 --provider openai
    manage.py write                   # uses the most recent development
"""
from django.core.management.base import BaseCommand

from story.models import StoryDevelopment
from story.writing import write_book


class Command(BaseCommand):
    help = "Write every chapter of a story development into prose."

    def add_arguments(self, parser):
        parser.add_argument("--development-id", type=int)
        parser.add_argument("--words", type=int, default=450)
        parser.add_argument("--provider")
        parser.add_argument("--model")

    def handle(self, *args, **opts):
        dev = None
        if opts["development_id"]:
            dev = StoryDevelopment.objects.get(id=opts["development_id"])
        else:
            dev = StoryDevelopment.objects.order_by("-created_at").first()
        if not dev:
            self.stderr.write("No development found — develop a concept first.")
            return

        self.stdout.write(f"Writing '{dev.concept.title}' ({opts['words']} words/chapter)...\n")
        chapters = write_book(dev, words=opts["words"],
                              provider=opts["provider"], model=opts["model"])
        for ch in chapters:
            self.stdout.write(f"\n=== Ch {ch.number}: {ch.title} ===\n{ch.content}\n")
        self.stdout.write(f"\n{len(chapters)} chapters written.")
