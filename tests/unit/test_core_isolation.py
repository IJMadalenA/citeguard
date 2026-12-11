"""The pure core must not import infrastructure modules."""

import ast
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parents[2] / "src" / "citeguard" / "core"
FORBIDDEN_MODULES = frozenset({"django", "psycopg", "httpx", "asyncio"})


def imported_top_levels(source: str, filename: str) -> set[str]:
    tree = ast.parse(source, filename=filename)
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imported.add(node.module.split(".", 1)[0])
    return imported


def test_core_package_exists() -> None:
    assert CORE_DIR.is_dir(), f"missing pure core package: {CORE_DIR}"


def test_core_modules_do_not_import_infrastructure() -> None:
    paths = sorted(CORE_DIR.glob("*.py"))
    assert paths, f"no Python modules found in {CORE_DIR}"

    violations: dict[str, list[str]] = {}
    for path in paths:
        forbidden = sorted(
            imported_top_levels(path.read_text(encoding="utf-8"), str(path)) & FORBIDDEN_MODULES
        )
        if forbidden:
            violations[path.name] = forbidden

    assert violations == {}
