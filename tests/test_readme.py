"""The examples of the documentation run."""

import re
from pathlib import Path

import pytest

from assistforge import chat
from assistforge.packs import Pack
from assistforge.replies import Reply

ROOT = Path(__file__).resolve().parents[1]


def _examples(name: str) -> list[str]:
    return re.findall(r"```python\n(.*?)```", (ROOT / name).read_text(encoding="utf-8"), re.S)


def test_the_search_finds_what_the_readme_says(capsys: pytest.CaptureFixture[str]) -> None:
    exec(_examples("README.md")[0], {})  # noqa: S102 - our own documentation
    assert capsys.readouterr().out == "import#1 import: Import a workbook\n"


def test_the_question_of_the_readme_can_be_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chat.Chat, "ask", lambda *_, **__: Reply("1,250 or 9000"))
    exec(_examples("README.md")[1], {})  # noqa: S102 - our own documentation


def test_the_pack_of_the_guide_is_one() -> None:
    names: dict[str, object] = {}
    exec(_examples("docs/architecture.md")[0], names)  # noqa: S102 - our own documentation
    assert isinstance(names["PACK"], Pack)
