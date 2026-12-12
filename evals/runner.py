"""Command-line wrapper for the CiteGuard evaluation runner."""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "citeguard.config.settings")

import django

django.setup()

from citeguard.evals.runner import run_dataset  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the CiteGuard evaluation benchmark.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path("evals/dataset/benchmark_questions.json"),
    )
    parser.add_argument("--provider", choices=("fake", "openai"), default="fake")
    parser.add_argument("--output-dir", type=Path, default=Path("evals/reports"))
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    try:
        report = asyncio.run(
            run_dataset(
                args.dataset,
                output_dir=args.output_dir,
                limit=args.limit,
                provider=args.provider,
            )
        )
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from None

    print(json.dumps(report.metrics, indent=2, sort_keys=True))
    print(f"json: {report.json_path}")
    print(f"markdown: {report.markdown_path}")
    if not report.passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
