"""Minimal, clean settings for the bedtime story engine (rebuild).

Phase 1 (ideation) only needs Django + SQLite + one app + the model API keys.
The tangled SaaS settings (allauth/Stripe/Celery/Supabase) live on master;
this rebuild starts from a clean, runnable slice.
"""
from pathlib import Path
import os

from decouple import Config, RepositoryEnv

BASE_DIR = Path(__file__).resolve().parent.parent


def _config():
    """Load .env from the project root (bedtime2/.env), else the VPS /opt/data/.env."""
    for p in (BASE_DIR / ".env", BASE_DIR.parent / ".env"):
        if p.exists():
            return Config(RepositoryEnv(str(p)))
    return None


_CFG = _config()


def env(name, default="", cast=None):
    if _CFG is not None:
        if cast is not None:
            return _CFG(name, default=default, cast=cast)
        return _CFG(name, default=default)
    val = os.environ.get(name, default)
    return cast(val) if cast is not None and val is not None else val


SECRET_KEY = env("SECRET_KEY", default="dev-insecure-secret-key")
DEBUG = env("DEBUG", default=True, cast=bool)
ALLOWED_HOSTS = env("ALLOWED_HOSTS", default="localhost,127.0.0.1,testserver").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "story",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "_settings.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "_settings.wsgi.application"
ASGI_APPLICATION = "_settings.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Model API keys (all optional; the LLM client reads from here) ---
DEEPSEEK_API_KEY = env("DEEPSEEK_API_KEY")
OPENAI_API_KEY = env("OPENAI_API_KEY")
PERPLEXITY_API_KEY = env("PERPLEXITY_API_KEY")
OPENROUTER_API_KEY = env("OPENROUTER_API_KEY")
GEMINI_API_KEY = env("GEMINI_API_KEY")
GOOGLE_API_KEY = env("GOOGLE_API_KEY", default=GEMINI_API_KEY)

# --- LLM defaults (overridable per-run or per-env; for pressure-testing models) ---
LLM_PROVIDER = env("LLM_PROVIDER", default="deepseek")
LLM_MODEL = env("LLM_MODEL", default="")            # empty -> provider default
LLM_TEMPERATURE = env("LLM_TEMPERATURE", default=0.9, cast=float)
LLM_MAX_TOKENS = env("LLM_MAX_TOKENS", default=8000, cast=int)

# --- Logging ---
# Console logging so DEBUG/INFO shows in the terminal (PyCharm run console).
# Set LOG_LEVEL=DEBUG for verbose; default DEBUG in dev, INFO otherwise.
LOG_LEVEL = env("LOG_LEVEL", default="DEBUG" if DEBUG else "INFO").upper()

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "console": {
            "format": "{asctime} [{levelname:7s}] {name}: {message}",
            "style": "{",
            "datefmt": "%H:%M:%S",
        },
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "console"},
    },
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "story": {"handlers": ["console"], "level": LOG_LEVEL, "propagate": False},
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
