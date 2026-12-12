"""Seed the demo dashboard with corpus documents and research runs."""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand

from citeguard.evals.runner import run_dataset
from citeguard.features.research.models import ResearchRun


class Command(BaseCommand):
    help = "Ingest the corpus and generate demo research runs with the fake provider."

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("--limit", type=int, default=15)
        parser.add_argument("--reset", action="store_true")

    def handle(self, *args: object, **options: Any) -> None:
        if options.get("reset"):
            ResearchRun._default_manager.all().delete()
            self.stdout.write("cleared previous research runs")

        dataset: Path = settings.BASE_DIR / "evals" / "dataset" / "benchmark_questions.json"
        limit = int(options.get("limit") or 15)
        report = asyncio.run(
            run_dataset(
                dataset,
                limit=limit,
                provider="fake",
                output_dir=settings.BASE_DIR / "evals" / "reports",
            )
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"seeded {report.case_count} research runs; "
                f"integrity={report.metrics['citation_integrity']:.2f} "
                f"abstention={report.metrics['abstention_accuracy']:.2f}"
            )
        )
