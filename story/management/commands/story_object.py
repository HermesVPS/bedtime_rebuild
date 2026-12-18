"""Assemble the story object (canonical JSON contract) and optionally export it.

Usage:
    manage.py story_object --development-id 1
    manage.py story_object --development-id 1 --out story-objects/ember.json
    manage.py story_object            # most recent development, prints JSON
"""
import json

from django.core.management.base import BaseCommand

from story.models import StoryDevelopment
from story.story_object import build_story_object, write_story_object


class Command(BaseCommand):
    help = "Assemble the story object (title, characters, setting, scenes) from phases 4-6."

    def add_arguments(self, parser):
        parser.add_argument("--development-id", type=int)
        parser.add_argument("--out", help="Write the JSON to this path instead of printing it")

    def handle(self, *args, **opts):
        dev = self._get_development(opts["development_id"])
        if not dev:
            self.stderr.write("No development found — build the bibles and prompt pack first.")
            return

        try:
            if opts["out"]:
                obj = write_story_object(dev, opts["out"])
                self.stdout.write(
                    f"Story object written to {opts['out']}: "
                    f"{len(obj['characters'])} characters, {len(obj['scenes'])} scenes."
                )
            else:
                obj = build_story_object(dev)
                self.stdout.write(json.dumps(obj, indent=2, ensure_ascii=False))
        except ValueError as e:
            self.stderr.write(str(e))

    @staticmethod
    def _get_development(dev_id):
        if dev_id:
            return StoryDevelopment.objects.get(id=dev_id)
        return StoryDevelopment.objects.order_by("-created_at").first()
