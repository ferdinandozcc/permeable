"""Reading notes and checking them against the schema."""
import pytest

from permeable import calc, notes
from tests import small


def test_the_small_map_has_nothing_wrong_with_it(tmp_path):
    m = small.load(tmp_path)
    assert m.problems == []
    assert len(m.notes) == 11 and m.kpis == ["Sell-through"]
    assert m.links("Share", "inputs") == ["Sold", "Made"]            # in the order written


def test_a_note_is_read_as_obsidian_writes_it():
    note = notes.parse('---\ntype: work\ndone_by:\n  - "[[Team A]]"\nrag: amber\nskills: [a, b]\nempty:\nnone: []\n'
                       'n: 2.5\nunit: "%"\n---\nFirst line.\n\nSecond paragraph.\n', "Selling")
    assert note.props == {"type": "work", "done_by": [notes.Link("Team A")], "rag": "amber", "skills": ["a", "b"],
                          "none": [], "n": 2.5, "unit": "%"}             # a key with nothing after it is not an answer
    assert note.first == "First line." and note.errors == []


def test_a_link_without_quotes_is_refused():
    note = notes.parse("---\ntype: figure\nkept_in: [[Ledger]]\n---\n", "Sold")
    assert "needs quotes" in note.bad["kept_in"] and note.errors == []


@pytest.mark.parametrize("name, props, said", [
    ("Sold", small.NOTES["Sold"] + "colour: blue\n", "colour is not a property of a figure"),
    ("Sold", small.swap("Sold", "[[Ledger]]", "[[Nowhere]]"), "which is not a note in this map"),
    ("Sold", small.swap("Sold", "kept_in: \"[[Ledger]]\"", "kept_in: \"[[Team A]]\""), "which is a team and must be a data"),
    ("Sold", small.swap("Sold", "value: 30", "value: thirty"), "value must be a number"),
    ("Sold", small.swap("Sold", "as_of: 2026-09-30", "as_of: 30/09/2026"), "as_of must be a date"),
    ("Selling", small.swap("Selling", "rag: green", "rag: blue"), "rag must be one of green, amber, red"),
    ("Selling", small.without("Selling", "confirmed_on"), "confirmed_by and confirmed_on go together"),
    ("Made", small.swap("Made", "does_not_apply: [moved_by]", "does_not_apply: [colour]"), "which is not a question asked"),
    ("Share", small.swap("Share", "sold / made * 100", "sold / total * 100"), "which names does not list"),
    ("Share", small.swap("Share", "names: [sold, made]", "names: [sold, made, spare]"), "which the expression never uses"),
    ("Share", small.swap("Share", "sold / made * 100", "__import__('os').system('x')"), "only + - * / and names"),
    ("Report", small.swap("Report", "https://", "http://"), "url must start with https://"),
    ("Report", small.without("Report", "kind"), "a link needs kind"),
])
def test_what_is_wrong_with_a_note_is_said(tmp_path, name, props, said):
    m = small.load(tmp_path, **{name.replace(" ", "_"): props})
    assert any(said in problem for problem in m.problems), m.problems


@pytest.mark.parametrize("line", ["assignee: Ana", "email: ana@testco.example", "performance: low", "Rating: 3"])
def test_a_property_about_one_person_is_refused(tmp_path, line):
    m = small.load(tmp_path, Team_A=small.NOTES["Team A"] + line + "\n")
    assert any("never a person" in problem for problem in m.problems)


def test_a_contact_is_a_role_and_not_an_address(tmp_path):
    m = small.load(tmp_path, Team_A=small.swap("Team A", "contact: Team A lead", "contact: ana@testco.example"))
    assert any("not a person's address" in problem for problem in m.problems)


def test_two_notes_cannot_share_a_name_and_a_map_needs_its_about_note(tmp_path):
    root = small.write(tmp_path / "a", small.NOTES)
    (root / "deep").mkdir()
    (root / "deep" / "Sold.md").write_text("---\ntype: figure\n---\n", encoding="utf-8")
    assert any("another note is already called Sold" in p for p in small.model.load(root).problems)
    m = small.load(tmp_path / "b", About=None)
    assert any("exactly one note with type: map" in p for p in m.problems)


def test_only_plain_arithmetic_is_run():
    assert calc.evaluate("(a + b - c) / a * 100", {"a": 200, "b": 10, "c": 20}) == 95.0
    assert calc.names_in("-a * 2 + b") == {"a", "b"}
    for bad in ("a.b", "f(a)", "a ** 2", "a if b else c", "[a]", "'a'", "a; b", "True"):
        with pytest.raises(ValueError):
            calc.names_in(bad)


def test_how_a_value_is_written():
    assert calc.show(98.6, "%") == "98.6 %" and calc.show(1240000, "EUR") == "1,240,000 EUR"
    assert calc.show(2.3996, "%") == "2.4 %" and calc.show(43, "accounts") == "43 accounts" and calc.show(1.5) == "1.5"
    assert calc.agrees(2.3996, 2.4) and not calc.agrees(74.6, 78.0)
    assert calc.way(97.0, 104.0, 98.6) == 23 and calc.way(2.6, 2.0, 2.4) == 33 and calc.way(5, 5, 5) is None
