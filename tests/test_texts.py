import pytest
from hypothesis import given
from hypothesis import strategies as st

from assistforge.numbers import Origin, Source, trace_numbers
from assistforge.passages import MOST_LETTERS, from_markdown, from_pages
from assistforge.search import NOTHING, Index, check_citations, search_tool, written
from assistforge.text import folded, one_line, visible

HELP = """\
# Import a workbook

Open the window of files and choose the Excel file of the office.

```sh
# not a heading
tool import book.xlsx
```

## Undo

The last import can be undone.
"""


@pytest.fixture
def index() -> Index:
    return Index(
        [
            *from_markdown("import", HELP, title="Import a workbook", link="help/import"),
            *from_markdown("print", "# Print\n\nThe package is printed as PDF or Word."),
            *from_markdown("proyectos", "# Buscar\n\nEncuentra los proyectos por su año."),
        ]
    )


def test_nothing_is_hidden() -> None:
    assert visible("a\u200bb\x1b[2J\u202e\nc") == "ab[2J\nc"
    assert one_line(" a\n\u200b b ", 2) == "a"


@given(st.text())
def test_a_folded_text_keeps_the_place_of_each_letter(text: str) -> None:
    assert len(folded(text)) == len(text)


def test_a_document_is_cut_at_its_headings() -> None:
    first, second = from_markdown("import a", HELP, title="Import a workbook")
    assert (first.id, first.title) == ("import-a#1", "Import a workbook")
    assert "# not a heading" in first.text
    assert second.title == "Import a workbook: Undo"


def test_a_long_text_is_cut_between_paragraphs() -> None:
    paragraph = "word " * 200
    found = from_markdown("long", "\n\n".join([paragraph] * 4))
    assert [len(item.text) <= MOST_LETTERS for item in found] == [True] * 4
    assert from_markdown("none", " \n\n ") == ()


def test_a_page_is_part_of_the_citation() -> None:
    long = "\n\n".join(["word " * 200] * 2)
    found = from_pages("The code.pdf", ["", "Loads", long])
    assert [(item.id, item.page) for item in found] == [
        ("The-code.pdf#2", 2), ("The-code.pdf#3", 3), ("The-code.pdf#3.2", 3),
    ]  # fmt: skip
    assert found[0].place == "The code.pdf, p. 2"


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("import excel", "import#1"),
        ("How do I import my Excel?", "import#1"),
        ("can I undo it", "import#2"),
        ("¿Cómo encuentro un proyecto?", "proyectos#1"),
        ("PROYECTOS del ano", "proyectos#1"),
        ('print" OR title:*', "print#1"),
    ],
)
def test_a_whole_question_finds_its_page(index: Index, question: str, expected: str) -> None:
    assert index.search(question)[0].passage.id == expected


def test_a_word_can_be_unfinished_while_it_is_written(index: Index) -> None:
    assert index.search("wor", typing=True)
    assert not index.search("wor")
    assert not index.search(" ?! ")
    assert not index.search("zebra")
    assert len(index) == 4


@given(st.text())
def test_no_question_breaks_the_search(question: str) -> None:
    index = Index(from_markdown("a", "some text"))
    index.search(question)
    index.search(question, typing=True)


def test_two_passages_cannot_have_the_same_id() -> None:
    page = from_markdown("a", "text")
    with pytest.raises(ValueError, match="same id"):
        Index([*page, *page])


def test_a_citation_is_of_a_passage_that_was_given(index: Index) -> None:
    given_text = written(index.search("undo"))
    assert given_text.startswith("[import#2] Import a workbook: Undo\n")
    found = check_citations("See [import#2], [import#2] and [import#9] [1].", [given_text])
    assert (found.ids, found.unknown) == (("import#2",), ("import#9",))


def test_the_tool_says_when_there_is_nothing(index: Index) -> None:
    tool = search_tool(index, name="search_help", description="Search the help.")
    assert (tool.name, tool.documents) == ("search_help", True)
    assert tool.function("undo").startswith("[import#2]")
    assert tool.function("zebra") == NOTHING
    assert "Cite" in str(tool.function.__doc__)


def test_each_number_has_a_source() -> None:
    sources = [
        Source("1,200.50 and 7.0"),
        Source("the code says 85", Origin.DOCUMENT),
        Source("1,250", Origin.DOCUMENT),
        Source("for 12 people", Origin.PERSON),
    ]
    found = trace_numbers("1200.5, 12, 3, 85, 250, 99.1 and 99.1 again", sources)
    assert found.unknown == ("99.1",)
    assert found.from_documents == ("85", "250")
