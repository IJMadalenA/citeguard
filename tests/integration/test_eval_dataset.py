"""Structural validation of the 20-case evaluation dataset (Phase 5, Task 8)."""

import json
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASET = REPO_ROOT / "evals" / "dataset" / "benchmark_questions.json"
CATEGORIES = {"lexical": 4, "compound": 4, "multihop": 4, "versioning": 4, "trap": 4}


def _cases():
    payload = json.loads(DATASET.read_text(encoding="utf-8"))
    return payload["cases"] if isinstance(payload, dict) else payload


def test_dataset_has_exactly_20_unique_cases_with_category_balance():
    cases = _cases()
    assert len(cases) == 20
    assert len({case["id"] for case in cases}) == 20
    counts = {category: 0 for category in CATEGORIES}
    for case in cases:
        counts[case["category"]] += 1
    assert counts == CATEGORIES


def test_each_case_declares_required_fields_and_valid_status():
    for case in _cases():
        assert {
            "id",
            "question",
            "category",
            "expected_doc_ids",
            "expected_status",
            "must_contain_facts",
            "must_not_contain_facts",
            "script",
        } <= case.keys()
        assert case["question"].strip()
        assert case["expected_status"] in {"answered", "partial_answer", "insufficient_evidence"}
        assert isinstance(case["expected_doc_ids"], list)
        assert isinstance(case["must_contain_facts"], list)
        assert isinstance(case["must_not_contain_facts"], list)
        script = case["script"]
        assert {"subqueries", "grades", "claims", "ballots"} <= script.keys()
        assert 1 <= len(script["subqueries"]) <= 4


def test_expected_doc_ids_exist_in_corpus():
    ids = set()
    for path in sorted((REPO_ROOT / "corpus").glob("*.md")):
        meta = yaml.safe_load(path.read_text(encoding="utf-8").split("---")[1])
        ids.add(meta["doc_id"])
    for case in _cases():
        assert set(case["expected_doc_ids"]) <= ids, case["id"]


def test_trap_cases_are_abstention_cases_without_claims():
    for case in _cases():
        if case["category"] == "trap":
            assert case["expected_status"] == "insufficient_evidence"
            assert case["script"]["claims"] == []
