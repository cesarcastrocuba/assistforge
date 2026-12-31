"""The engine knows no product, and what works without AI does not load it."""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "assistforge"
FORGES = {"coreforge", "designforge", "diagramforge", "docforge", "handbookforge", "mediaforge"}
WITH_AI = {"catalog", "chat", "fields", "models", "pictures", "server"}
WITHOUT_AI = sorted({path.stem for path in PACKAGE.glob("*.py")} - WITH_AI - {"__init__"})


def _imported(path: Path) -> set[str]:
    names = set[str]()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
        elif isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
    return names


def test_it_imports_no_forge() -> None:
    for path in PACKAGE.rglob("*.py"):
        assert not {name.split(".")[0] for name in _imported(path)} & FORGES, path.name


@pytest.mark.parametrize("module", WITHOUT_AI)
def test_what_works_without_ai_needs_only_python(module: str) -> None:
    for name in _imported(PACKAGE / f"{module}.py"):
        root, _, inside = name.partition(".")
        assert root in sys.stdlib_module_names or (
            root == "assistforge" and inside in WITHOUT_AI
        ), name


def test_a_conversation_does_not_load_the_library_of_any_service() -> None:
    code = (
        "import sys, assistforge.catalog, assistforge.chat, assistforge.pictures\n"
        "assert not {'anthropic', 'openai', 'google.genai'} & set(sys.modules)"
    )
    subprocess.run([sys.executable, "-c", code], check=True)  # noqa: S603 - our own code
