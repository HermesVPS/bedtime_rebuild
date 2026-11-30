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

# Each entry: endpoint URL (None = no public endpoint), settings key attr,
# and auth style ("header" = Authorization: Bearer, "query" = ?key=).
ENDPOINTS = {
    "deepseek": {"url": "https://api.deepseek.com/models", "key_attr": "DEEPSEEK_API_KEY", "auth": "header"},
    "openai": {"url": "https://api.openai.com/v1/models", "key_attr": "OPENAI_API_KEY", "auth": "header"},
    "openrouter": {"url": "https://openrouter.ai/api/v1/models", "key_attr": None, "auth": None},
    "gemini": {"url": "https://generativelanguage.googleapis.com/v1beta/models", "key_attr": "GOOGLE_API_KEY", "auth": "query"},
    "perplexity": {"url": None, "key_attr": "PERPLEXITY_API_KEY", "auth": "header"},
}


class Command(BaseCommand):
    help = "List live model IDs for a provider (newest first where known)."

    def add_arguments(self, parser):
        parser.add_argument("--provider", help="deepseek|openai|openrouter|gemini|perplexity")

    def handle(self, *args, **opts):
        providers = [opts["provider"]] if opts["provider"] else list(ENDPOINTS)
        for p in providers:
            self._list(p)

    def _list(self, provider):
        self.stdout.write(f"\n=== {provider} ===")
        spec = ENDPOINTS.get(provider)
        if not spec or not spec["url"]:
            self.stdout.write("  (no public /models endpoint — see provider docs)")
            return
        key = ""
        if spec["key_attr"]:
            key = getattr(settings, spec["key_attr"], "")
            if not key:
                self.stdout.write(f"  ({spec['key_attr']} not set — skipping)")
                return
        try:
            if provider == "gemini":
                ids = self._gemini(spec["url"], key)
            else:
                ids = self._openai_style(spec["url"], key)
            for i in ids:
                self.stdout.write(f"  {i}")
        except Exception as e:
            self.stdout.write(f"  error: {e}")

    def _openai_style(self, url, key):
        """Response: {"data": [{"id": "...", "created": <unix>}]}."""
        headers = {"User-Agent": "bedtime-rebuild"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        data = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=headers), timeout=30).read())
        models = sorted(data.get("data", []), key=lambda m: m.get("created", 0), reverse=True)
        return [m["id"] for m in models]

    def _gemini(self, url, key):
        """Response: {"models": [{"name": "models/gemini-...", ...}]} — no date sort."""
        data = json.loads(urllib.request.urlopen(f"{url}?key={key}", timeout=30).read())
        return [m["name"].replace("models/", "") for m in data.get("models", [])]
