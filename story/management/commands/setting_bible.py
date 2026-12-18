"""Build the setting bible (phase 5) for a story development, from the terminal.

Usage:
    manage.py setting_bible --development-id 1
    manage.py setting_bible --development-id 1 --provider openai
    manage.py setting_bible            # uses the most recent development
"""
from django.core.management.base import BaseCommand

from story.models import StoryDevelopment
from story.setting_bible import build_setting_bible


class Command(BaseCommand):
    help = "Expand a development's places into canonical illustrated setting profiles."

    def add_arguments(self, parser):
        parser.add_argument("--development-id", type=int)
        parser.add_argument("--provider")
        parser.add_argument("--model")

    def handle(self, *args, **opts):
        dev = self._get_development(opts["development_id"])
        if not dev:
            self.stderr.write("No development found — develop a concept first.")
            return

        self.stdout.write(f"Building setting bible for '{dev.concept.title}'...\n")
        bible = build_setting_bible(dev, provider=opts["provider"], model=opts["model"])
        if not bible:
            self.stderr.write("Setting bible failed.")
            return

        for s in bible.settings:
            self.stdout.write(f"\n=== {s.get('name', '?')} ({s.get('mood', '')}) ===")
            self.stdout.write(f"  VISUAL: {s.get('visual_description', '')}")
            self.stdout.write(f"  IMAGE:  {s.get('image_prompt', '')}")
        self.stdout.write("\n=== STORY WORLD ===")
        self.stdout.write(f"  {bible.setting.get('description', '')}")
        self.stdout.write(f"  IMAGE: {bible.setting.get('image_prompt', '')}")
        self.stdout.write(f"\n{len(bible.settings)} place profiles built.")

    @staticmethod
    def _get_development(dev_id):
        if dev_id:
            return StoryDevelopment.objects.get(id=dev_id)
        return StoryDevelopment.objects.order_by("-created_at").first()
