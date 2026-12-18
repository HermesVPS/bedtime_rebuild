"""Build the prompt pack (phase 6) — scenes with image + motion prompts.

Usage:
    manage.py prompt_pack --development-id 1
    manage.py prompt_pack --development-id 1 --force   # rebuild an existing pack
    manage.py prompt_pack                             # uses the most recent development
"""
from django.core.management.base import BaseCommand

from story.models import StoryDevelopment
from story.prompt_pack import build_prompt_pack


class Command(BaseCommand):
    help = "Segment the written book into scenes with image/video prompts."

    def add_arguments(self, parser):
        parser.add_argument("--development-id", type=int)
        parser.add_argument("--provider")
        parser.add_argument("--model")
        parser.add_argument("--target-chars", type=int, default=800,
                            help="Rough scene length in characters (default 800)")
        parser.add_argument("--max-scenes", type=int, default=4,
                            help="Max scenes per chapter (default 4)")
        parser.add_argument("--force", action="store_true",
                            help="Rebuild even if a prompt pack already exists")

    def handle(self, *args, **opts):
        dev = self._get_development(opts["development_id"])
        if not dev:
            self.stderr.write("No development found — develop and write a book first.")
            return

        self.stdout.write(f"Building prompt pack for '{dev.concept.title}'...\n")
        pack = build_prompt_pack(dev, provider=opts["provider"], model=opts["model"],
                                 target_chars=opts["target_chars"],
                                 max_scenes=opts["max_scenes"], force=opts["force"])
        if not pack:
            self.stderr.write("Prompt pack failed.")
            return

        for s in pack.scenes:
            self.stdout.write(f"\n[{s['number']}] ch{s['chapter']} — {s['heading']} ({len(s['text'])} chars)")
            self.stdout.write(f"  IMAGE: {s['image_prompt']}")
            self.stdout.write(f"  MOTION: {s['image_to_video_prompt']}")
        self.stdout.write(f"\n{len(pack.scenes)} scenes built.")

    @staticmethod
    def _get_development(dev_id):
        if dev_id:
            return StoryDevelopment.objects.get(id=dev_id)
        return StoryDevelopment.objects.order_by("-created_at").first()
