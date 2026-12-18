"""Build the character bible (phase 4) for a story development, from the terminal.

Usage:
    manage.py character_bible --development-id 1
    manage.py character_bible --development-id 1 --provider openai
    manage.py character_bible          # uses the most recent development
"""
from django.core.management.base import BaseCommand

from story.character_bible import build_character_bible
from story.models import StoryDevelopment


class Command(BaseCommand):
    help = "Expand a development's cast into canonical illustrated character profiles."

    def add_arguments(self, parser):
        parser.add_argument("--development-id", type=int)
        parser.add_argument("--provider")
        parser.add_argument("--model")

    def handle(self, *args, **opts):
        dev = self._get_development(opts["development_id"])
        if not dev:
            self.stderr.write("No development found — develop a concept first.")
            return

        self.stdout.write(f"Building character bible for '{dev.concept.title}'...\n")
        bible = build_character_bible(dev, provider=opts["provider"], model=opts["model"])
        if not bible:
            self.stderr.write("Character bible failed.")
            return

        for c in bible.characters:
            self.stdout.write(f"\n=== {c.get('name', '?')} ({c.get('role', '?')}) ===")
            self.stdout.write(f"  VISUAL:     {c.get('visual_description', '')}")
            self.stdout.write(f"  VOICE:      {c.get('voice_style', '')}")
            self.stdout.write(f"  CONTINUITY: {c.get('continuity_notes', '')}")
            self.stdout.write(f"  IMAGE:      {c.get('image_prompt', '')}")
        self.stdout.write(f"\n{len(bible.characters)} character profiles built.")

    @staticmethod
    def _get_development(dev_id):
        if dev_id:
            return StoryDevelopment.objects.get(id=dev_id)
        return StoryDevelopment.objects.order_by("-created_at").first()
