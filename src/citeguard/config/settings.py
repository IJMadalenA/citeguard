import secrets
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlparse

from citeguard.config.env import settings as env

BASE_DIR = Path(__file__).resolve().parents[3]
EVAL_REPORT_PATH = BASE_DIR / "evals" / "reports" / "report.json"

SECRET_KEY = env.django_secret_key or secrets.token_urlsafe(50)
DEBUG = env.debug
ALLOWED_HOSTS = [host.strip() for host in env.allowed_hosts.split(",") if host.strip()]
API_AUTH_TOKEN = env.api_auth_token.get_secret_value()
LLM_PROVIDER = env.llm_provider
RATE_LIMIT_RESEARCH_PER_MINUTE = env.rate_limit_research_per_minute
RATE_LIMIT_INGEST_PER_MINUTE = env.rate_limit_ingest_per_minute
CORPUS_ROOT = Path(env.corpus_root).resolve()
MAX_RETRIEVAL_ROUNDS = 3

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.postgres",
    "citeguard.features.ingestion",
    "citeguard.features.research",
]

MIDDLEWARE: list[str] = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "citeguard.config.urls"
ASGI_APPLICATION = "citeguard.config.asgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


def database_config(database_url: str) -> dict[str, object]:
    """Build a Django database config, decoding percent-encoded credentials and name."""
    db = urlparse(database_url)
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(db.path.lstrip("/")),
        "USER": unquote(db.username or ""),
        "PASSWORD": unquote(db.password or ""),
        "HOST": db.hostname,
        "PORT": db.port or 5432,
        "OPTIONS": dict(parse_qsl(db.query)),
    }


DATABASES = {
    "default": database_config(env.database_url),
    "admin": database_config(env.database_admin_url or env.database_url),
}

EMBEDDING_DIMENSIONS = env.embedding_dimensions
MAX_CONCURRENCY = env.max_concurrency
MAX_TOKENS_PER_RUN = env.max_tokens_per_run
MAX_COST_USD = env.max_cost_usd
