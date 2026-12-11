"""The pure core must not import infrastructure modules or use unsafe builtins.

This file is a static guardrail over source text, not a runtime sandbox. It
catches accidental coupling in the pure core package (Django, network, DB,
filesystem side effects) and cross-layer imports into features/infra. It
cannot stop deliberate obfuscation; the architecture review and code review
remain the real controls.
"""

import ast
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parents[2] / "src" / "citeguard" / "core"

FORBIDDEN_IMPORT_PREFIXES = frozenset(
    {
        "django",
        "psycopg",
        "httpx",
        "asyncio",
        "socket",
        "subprocess",
        "citeguard.features",
        "citeguard.infra",
    }
)
FORBIDDEN_CALLS = frozenset({"open", "eval", "exec", "__import__"})


def imported_modules(source: str, filename: str) -> set[str]:
    tree = ast.parse(source, filename=filename)
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imported.add(node.module)
    return imported


def is_forbidden_module(module: str) -> bool:
    return any(
        module == prefix or module.startswith(f"{prefix}.") for prefix in FORBIDDEN_IMPORT_PREFIXES
    )


def forbidden_builtin_calls(source: str, filename: str) -> list[str]:
    tree = ast.parse(source, filename=filename)
    violations: list[str] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in FORBIDDEN_CALLS
        ):
            violations.append(f"{node.func.id}:{node.lineno}")
    return sorted(violations)


def test_core_package_exists() -> None:
    assert CORE_DIR.is_dir(), f"missing pure core package: {CORE_DIR}"


def test_core_modules_do_not_import_infrastructure() -> None:
    paths = sorted(CORE_DIR.glob("*.py"))
    assert paths, f"no Python modules found in {CORE_DIR}"

    violations: dict[str, list[str]] = {}
    for path in paths:
        forbidden = sorted(
            module
            for module in imported_modules(path.read_text(encoding="utf-8"), str(path))
            if is_forbidden_module(module)
        )
        if forbidden:
            violations[path.name] = forbidden

    assert violations == {}


def test_core_modules_do_not_call_forbidden_builtins() -> None:
    paths = sorted(CORE_DIR.glob("*.py"))
    assert paths, f"no Python modules found in {CORE_DIR}"

    violations: dict[str, list[str]] = {}
    for path in paths:
        calls = forbidden_builtin_calls(path.read_text(encoding="utf-8"), str(path))
        if calls:
            violations[path.name] = calls

    assert violations == {}
