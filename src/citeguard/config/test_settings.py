from citeguard.config.settings import *  # noqa: F403
from citeguard.config.settings import DATABASES as _PROD_DATABASES

DATABASES = {"default": _PROD_DATABASES["admin"]}
