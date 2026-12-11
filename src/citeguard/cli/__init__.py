"""Typer CLI package; configures Django before the app imports models."""

import os

import django
from django.conf import settings

if not settings.configured:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "citeguard.config.settings")
    django.setup()
