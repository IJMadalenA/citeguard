"""End-to-end evaluation runner smoke test (Phase 5, Task 10)."""

from pathlib import Path

import pytest
from citeguard.evals.runner import run_dataset

DATASET = Path(__file__).resolve().parents[2] / "evals" / "dataset" / "benchmark_questions.json"


@pytest.mark.django_db(transaction=True)
async def test_runner_limit_two_writes_json_and_markdown(tmp_path: Path):
    report = await run_dataset(DATASET, output_dir=tmp_path, limit=2, provider="fake")
    assert report.case_count == 2
    assert report.metrics["citation_integrity"] == pytest.approx(1.0)
    assert report.passed is True
    assert report.json_path.is_file()
    assert report.markdown_path.is_file()
