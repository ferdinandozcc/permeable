"""Writing one answer into a note changes that answer and nothing else."""
import pytest

from permeable import notes, write
from permeable.notes import Link

NOTE = ('---\ntype: work\ndone_by:\n  - "[[A]]"\nwritten_in:\nrag: amber\nstatus: Late, two seats open.\n'
        'confirmed_by: A lead\nconfirmed_on: 2026-10-01\n---\nThe body stays.\n\n---\nA rule in the body is not the end of the properties.\n')


@pytest.mark.parametrize("value", [
    "Late: two seats, open", "42", "4.5", "true", "[x]", "#team-a", 'say "hi"', "it's", "a  b", "- a dash first",
    7, 2.5, 0, True, False, [], ["a", "b, c", "it's", "9", "true"], Link("Guide"), [Link("A"), Link("B and C")],
])
def test_what_is_written_is_what_is_read_back(tmp_path, value):
    path = tmp_path / "n.md"
    path.write_text(NOTE, encoding="utf-8")
    write.set_keys(path, {"answer": value})
    note = notes.parse(path.read_text(encoding="utf-8"))
    assert note.errors == [] and note.props["answer"] == (" ".join(value.split()) if isinstance(value, str) else value)
    assert type(note.props["answer"]) is type(value)


def test_no_other_line_changes(tmp_path):
    path = tmp_path / "n.md"
    path.write_text(NOTE, encoding="utf-8")
    write.set_keys(path, {"written_in": Link("Guide"), "costs": "A call a day.", "changed_on": "2026-10-03"})
    assert path.read_text(encoding="utf-8") == NOTE.replace("written_in:\n", 'written_in: "[[Guide]]"\n').replace(
        "confirmed_by: A lead\n", "costs: A call a day.\nchanged_on: 2026-10-03\nconfirmed_by: A lead\n")
    write.set_keys(path, {"done_by": [Link("A"), Link("B")], "disputed_by": "A lead", "asked_on": "2026-10-02"})
    text = path.read_text(encoding="utf-8")
    assert 'done_by:\n  - "[[A]]"\n  - "[[B]]"\nwritten_in: "[[Guide]]"\n' in text                # a list is replaced whole
    tail = text.split("---")[1].strip().splitlines()[-5:]
    assert [row.split(":")[0] for row in tail] == ["asked_on", "changed_on", "confirmed_by", "confirmed_on", "disputed_by"]
    assert text.endswith("\nThe body stays.\n\n---\nA rule in the body is not the end of the properties.\n")


def test_taking_a_property_out(tmp_path):
    path = tmp_path / "n.md"
    path.write_text(NOTE, encoding="utf-8")
    write.set_keys(path, {"done_by": None, "rag": None, "never_there": None, "written_in": None})
    assert path.read_text(encoding="utf-8") == NOTE.replace('done_by:\n  - "[[A]]"\n', "").replace("rag: amber\n", "")
    assert "written_in:\n" in path.read_text(encoding="utf-8")        # an empty line of a template stays for the next person


def test_a_note_without_properties_is_not_written_into(tmp_path):
    path = tmp_path / "n.md"
    path.write_text("Just text.\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no properties"):
        write.set_keys(path, {"rag": "red"})
    assert path.read_text(encoding="utf-8") == "Just text.\n"


@pytest.mark.parametrize(("name", "ok"), [("Churn sheet", True), ("NRR (finance)", True), ("", False), ("  ", False), ("a/b", False),
                                         ("a[b]", False), ("what?", False), (".hidden", False), ("a|b", False), ("a#b", False)])
def test_what_can_be_the_name_of_a_note(name, ok):
    assert (write.allowed(name) is None) is ok


def test_a_new_note_starts_from_the_maps_own_template_with_nothing_answered(tmp_path):
    (tmp_path / "Templates").mkdir()
    (tmp_path / "Templates" / "Team.md").write_text("---\ntype: team\ncontact:\nchannel:\n---\nHow to fill in a team.\n", encoding="utf-8")
    path = write.stub(tmp_path, "team", "Support", "2026-10-05")
    assert path == tmp_path / "Teams" / "Support.md"
    assert path.read_text(encoding="utf-8") == ("---\ntype: team\ncontact:\nchannel:\n---\n"
                                                "Named in a session on 2026-10-05. Nobody has described it yet.\n")
    assert notes.parse(path.read_text(encoding="utf-8")).props == {"type": "team"}
    bare = write.stub(tmp_path, "figure", "Sold", "2026-10-05")                      # no template for this kind
    assert bare.read_text(encoding="utf-8").startswith("---\ntype: figure\n---\n")
    with pytest.raises(ValueError, match="already there"):
        write.stub(tmp_path, "team", "Support", "2026-10-05")
