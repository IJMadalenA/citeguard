from urllib.parse import urlparse

from citeguard.config.env import settings as env

SECRET_KEY = "dev-only-not-for-production"
DEBUG = True
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "citeguard.features.ingestion",
]

MIDDLEWARE: list[str] = []
ROOT_URLCONF = "citeguard.config.urls"
ASGI_APPLICATION = "citeguard.config.asgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

_db = urlparse(env.database_url)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _db.path.lstrip("/"),
        "USER": _db.username,
        "PASSWORD": _db.password,
        "HOST": _db.hostname,
        "PORT": _db.port or 5432,
    }
}

EMBEDDING_DIMENSIONS = env.embedding_dimensions
MAX_CONCURRENCY = env.max_concurrency
MAX_TOKENS_PER_RUN = env.max_tokens_per_run
MAX_COST_USD = env.max_cost_usd
