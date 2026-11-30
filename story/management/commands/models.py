"""List a provider's live model IDs (newest first where known).

Useful because hardcoded defaults go stale — this queries the provider's
/models endpoint so you can always see what's actually current.

Usage:
    manage.py models                # all providers
    manage.py models --provider openai
"""
import json
import urllib.request

from django.conf import settings
from django.core.management.base import BaseCommand

ENDPOINTS = {
    "deepseek": ("https://api.deepseek.com/models", "DEEPSEEK_API_KEY"),
    "openai": ("https://api.openai.com/v1/models", "OPENAI_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1/models", None),  # public
    "perplexity": (None, "PERPLEXITY_API_KEY"),  # no public /models endpoint
}


class Command(BaseCommand):
    help = "List live model IDs for a provider (newest first where known)."

    def add_arguments(self, parser):
        parser.add_argument("--provider", help="deepseek|openai|openrouter|perplexity")

    def handle(self, *args, **opts):
        providers = [opts["provider"]] if opts["provider"] else list(ENDPOINTS)
        for p in providers:
            self._list(p)

    def _list(self, provider):
        self.stdout.write(f"\n=== {provider} ===")
        url, key_attr = ENDPOINTS.get(provider, (None, None))
        if url is None:
            self.stdout.write("  (no public /models endpoint — see provider docs)")
            return
        headers = {"User-Agent": "bedtime-rebuild"}
        if key_attr:
            key = getattr(settings, key_attr, "")
            if not key:
                self.stdout.write(f"  ({key_attr} not set — skipping)")
                return
            headers["Authorization"] = f"Bearer {key}"
        try:
            req = urllib.request.Request(url, headers=headers)
            data = json.loads(urllib.request.urlopen(req, timeout=30).read())
            models = data.get("data", [])
            models.sort(key=lambda m: m.get("created", 0), reverse=True)
            for m in models:
                self.stdout.write(f"  {m['id']}")
        except Exception as e:
            self.stdout.write(f"  error: {e}")
