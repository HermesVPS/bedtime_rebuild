from django.core.management.base import BaseCommand

from story.ideation import generate_concepts
from story.models import StoryBrief


class Command(BaseCommand):
    help = "Generate story concepts for a brief (quick CLI verification, no web UI needed)."

    def add_arguments(self, parser):
        parser.add_argument("--topic", default="courage")
        parser.add_argument("--age", default="4-6")
        parser.add_argument("--genre", default="fantasy adventure")
        parser.add_argument("--mood", default="cozy bedtime")
        parser.add_argument("--count", type=int, default=5)
        parser.add_argument("--provider")
        parser.add_argument("--model")

    def handle(self, *args, **opts):
        brief = StoryBrief.objects.create(
            topic=opts["topic"], age_group=opts["age"],
            genre=opts["genre"], mood=opts["mood"],
        )
        results = generate_concepts(
            brief, count=opts["count"], provider=opts["provider"], model=opts["model"],
        )
        if not results:
            self.stderr.write("No concepts returned.")
            return
        for r in results:
            flag = f"  [DUP ~{r['similarity']}]" if r["duplicate"] else ""
            self.stdout.write(f"- {r['title']} — {r['logline'][:90]}{flag}")
        self.stdout.write(f"\n{len(results)} concepts for '{opts['topic']}' (brief #{brief.id}).")
