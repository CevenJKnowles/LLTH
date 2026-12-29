"""Memories: what is written, how files are named, what is refused."""

from datetime import date

import pytest

from llth.memory import INDEX, MemoryRefused, draft, save, start_block
from llth.storage import Storage

TODAY = date(2026, 12, 30)


@pytest.fixture
def storage(tmp_path):
    return Storage(tmp_path)


def remember(storage, fact):
    memory = draft(storage, fact, TODAY)
    save(storage, memory)
    return memory.path


def read(storage, path):
    return (storage.root / path).read_text(encoding="utf-8")


def test_a_memory_is_a_file_and_a_line_in_the_index(storage):
    path = remember(storage, '  The landlord\'s name is  "Müller": flat 3 ')
    assert path == "LLTH/memory/the-landlords-name-is-müller.md"
    fact = 'The landlord\'s name is "Müller": flat 3'
    assert read(storage, path) == (
        '---\nname: "the-landlords-name-is-müller"\n'
        'description: "The landlord\'s name is \\"Müller\\": flat 3"\n'
        f'created: "2026-12-30"\n---\n\n{fact}\n'
    )
    assert read(storage, INDEX) == (
        f"- [the-landlords-name-is-müller](the-landlords-name-is-müller.md): {fact}\n"
    )


def test_drafting_writes_nothing(storage):
    draft(storage, "a fact", TODAY)
    assert not list(storage.root.iterdir())


def test_a_taken_name_gets_a_number_and_nothing_is_overwritten(storage):
    first = remember(storage, "one two three four five six")
    second = remember(storage, "one two three four five seven")
    third = remember(storage, "one two three four five eight")
    assert [first, second, third] == [
        f"LLTH/memory/one-two-three-four-five{n}.md" for n in ("", "-2", "-3")
    ]
    assert "six" in read(storage, first)
    assert read(storage, INDEX).count("\n") == 3


@pytest.mark.parametrize(
    "fact, name",
    [
        ("index", "index-2"),
        ("../../etc/passwd", "etc-passwd"),
        ("?!", "memory"),
        ("x" * 100, "x" * 60),
    ],
)
def test_a_name_stays_a_safe_file_name(storage, fact, name):
    assert remember(storage, fact) == f"LLTH/memory/{name}.md"


def test_the_same_fact_is_refused_but_a_part_of_it_is_not(storage):
    remember(storage, "Tea without milk")
    with pytest.raises(MemoryRefused, match="Already remembered: .*tea-without"):
        draft(storage, " Tea  without milk ", TODAY)
    assert remember(storage, "Tea").endswith("/tea.md")


@pytest.mark.parametrize("fact", ["", "   \n "])
def test_an_empty_fact_is_refused(storage, fact):
    with pytest.raises(MemoryRefused, match="nothing"):
        draft(storage, fact, TODAY)


def test_an_index_edited_by_hand_keeps_its_lines_apart(storage):
    index = storage.root / INDEX
    index.parent.mkdir(parents=True)
    index.write_text("my own line", encoding="utf-8")
    remember(storage, "a fact")
    assert read(storage, INDEX) == "my own line\n- [a-fact](a-fact.md): a fact\n"


def write(storage, path, text, encoding="utf-8"):
    target = storage.root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding=encoding)


def test_with_nothing_saved_the_start_block_is_empty(storage):
    assert start_block(storage).text == ""
    write(storage, "user/preferences/about-me.md", "  \n")
    write(storage, "user/preferences/style.md", "---\nname: x\n---\n")
    assert start_block(storage).text == ""


def test_the_start_block_has_each_file_under_its_heading_in_order(storage):
    write(storage, "LLTH/handoffs/HANDOFF.md", "---\ntitle: t\n---\n\nNext: x")
    remember(storage, "a fact")
    write(storage, "user/preferences/defaults.md", "Euros.\n\n---\n\nKilometres.")
    write(storage, "user/preferences/about-me.md", "I am a designer.", "utf-8-sig")
    block = start_block(storage)
    assert block.text == (
        "## About the user\n\nI am a designer.\n\n"
        "## The user's defaults\n\nEuros.\n\n---\n\nKilometres.\n\n"
        "## Memories\n\n- [a-fact](a-fact.md): a fact\n\n"
        "## Handoff from earlier work\n\nNext: x"
    )
    assert block.largest == "user/preferences/defaults.md"
