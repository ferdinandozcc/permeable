"""What the second review found: a written answer that cannot be read must be loud, and must never read as better than it is."""
import pytest
import small

from permeable import __main__ as cli
from permeable import brief, calc, findings, model, notes, page, walk

TEAM = small.NOTES["Team A"]


def opens(m):
    return [(q.node, q.keys) for q in walk.opens(m)]


def left_out(m):
    return [f.text for f in findings.unread(m)]


# ---- the reader ------------------------------------------------------------------------------------------------------

def test_a_list_with_one_line_that_cannot_be_read_is_not_an_answer(tmp_path):
    m = small.load(tmp_path, Team_A=TEAM.replace("skills: [selling]", 'skills:\n  - selling\n  - [[counting]]\n  - closing'))
    assert "skills" not in m.notes["Team A"].props and "needs quotes" in m.unread[("Team A", "skills")]
    assert opens(m) == [("Team A", ("skills",))] and walk.opens(m)[0].unread


def test_a_property_written_twice_is_not_read_as_either(tmp_path):
    m = small.load(tmp_path, Team_A=TEAM + "confirmed_on: 2026-09-01\n")
    assert "written twice" in m.unread[("Team A", "confirmed_on")]
    assert not m.confirmed("Team A") and "confirmed_by" not in m.notes["Team A"].props      # half a confirmation is none


@pytest.mark.parametrize("line", ["confirmed_on: soon", "confirmed_on: 2026-00-00", "confirmed_on: 2026-99-99", "confirmed_on: 7",
                                  'confirmed_on: "[[Team A]]"', "confirmed_by: [a, b]", "confirmed_by: 7"])
def test_a_confirmation_with_one_line_unreadable_is_no_confirmation(tmp_path, line):
    key = line.split(":")[0]
    old = next(row for row in TEAM.splitlines() if row.startswith(key + ":"))
    m = small.load(tmp_path, Team_A=TEAM.replace(old, line))
    assert m.problems and not m.confirmed("Team A")
    assert not {"confirmed_by", "confirmed_on"} & set(m.notes["Team A"].props)
    assert [f.node for f in findings.unconfirmed(m)] == ["Team A"]


def test_a_mark_before_the_first_line_or_an_empty_line_does_not_lose_the_note(tmp_path):
    for count, lead in enumerate(("\ufeff", "\n\n", "\ufeff\n")):
        root = small.write(tmp_path / str(count), small.NOTES)
        path = root / "Ledger.md"
        path.write_text(lead + path.read_text(encoding="utf-8"), encoding="utf-8")
        m = model.load(root)
        assert m.problems == [] and m.dropped == {} and m.kind("Ledger") == "data"


def test_a_file_that_is_not_text_stops_nothing_and_is_named(tmp_path, capsys):
    root = small.write(tmp_path, small.NOTES)
    (root / "Broken.md").write_bytes(b"---\ntype: team\r\n\xff\xfe")
    m = model.load(root)
    assert m.dropped == {"Broken": "Broken.md"} and "cannot be read as text" in m.problems[0]
    assert left_out(m) == ["Broken.md is left out whole, because its file cannot be read as text."]
    assert cli.main(["--map", str(root), "walk"]) == 0 and "Whole notes left out: 1." in capsys.readouterr().err


@pytest.mark.parametrize("kind", ["[data]", "7", "true", '"[[Ledger]]"', "Data"])
def test_a_type_that_is_not_one_word_the_map_knows_drops_the_note_and_stops_nothing(tmp_path, kind):
    m = small.load(tmp_path, Ledger=small.swap("Ledger", "type: data", f"type: {kind}"))
    assert "Ledger" in m.dropped and "Ledger" not in m.notes
    assert any("a note that could not be read (its type is not one a map has)" in q.unread for q in walk.opens(m))
    assert walk.text(m, "Sell-through") and page.render(m)


def test_two_notes_with_one_name_are_both_left_out(tmp_path):
    root = small.write(tmp_path, small.NOTES)
    (root / "deep").mkdir()
    (root / "deep" / "Team A.md").write_text(TEAM.replace("Team A lead", "Other lead"), encoding="utf-8")
    m = model.load(root)
    assert "Team A" not in m.notes and m.gone["Team A"] == "2 notes are called Team A"
    assert any("another note is already called Team A (Team A.md), so neither is read" in p for p in m.problems)
    assert all("a note that could not be read (2 notes are called Team A)" in why for (_, key), why in m.unread.items()
               if key in ("owned_by", "done_by", "used_by"))
    assert "Other lead" not in page.render(m) and "Team A lead in" not in walk.text(m, "Sell-through")


def test_an_empty_entry_in_a_list_is_not_read():
    note = notes.parse("---\ntype: calculation\nnames: [sold, , made]\n---\n")
    assert "empty entry" in note.bad["names"]


# ---- what one note says against itself -------------------------------------------------------------------------------

def test_an_answer_that_could_not_be_read_is_not_closed_by_saying_it_does_not_apply(tmp_path):
    m = small.load(tmp_path / "a", Team_A=TEAM.replace("contact: Team A lead", "contact: ana@testco.example") + "does_not_apply: [contact]\n")
    assert ("Team A", ("contact", "channel")) in opens(m)
    assert ("Team A", "Who is the contact and where do you reach them?") not in m.set_aside()
    unquoted = small.load(tmp_path / "b", Team_A=TEAM.replace("contact: Team A lead", "contact: [[Ana]]") + "does_not_apply: [contact]\n")
    assert ("Team A", ("contact", "channel")) in opens(unquoted) and "needs quotes" in unquoted.unread[("Team A", "contact")]


@pytest.mark.parametrize(("line", "said"), [("does_not_apply: [nonsense]", "which is not a question asked of a data"),
                                            ("does_not_apply: [7]", "which is not a question asked of a data"),
                                            ("does_not_apply: [owned_by]", "owned_by is answered and also listed")])
def test_a_list_of_what_does_not_apply_is_read_whole_or_not_at_all(tmp_path, line, said):
    m = small.load(tmp_path, Ledger=small.NOTES["Ledger"] + line + "\n")
    assert said in m.unread[("Ledger", "does_not_apply")] and not any(name == "Ledger" for name, _ in m.set_aside())


@pytest.mark.parametrize(("key", "line"), [("channel", "channel: ana@testco.example"), ("reports_to", "reports_to: boss@testco.example"),
                                           ("status", "status: Ask ana@testco.example."), ("skills", "skills: [selling, '@ana']")])
def test_an_address_is_refused_wherever_it_is_written(tmp_path, key, line):
    old = next(row for row in TEAM.splitlines() if row.startswith(key + ":"))
    m = small.load(tmp_path, Team_A=TEAM.replace(old, line))
    assert "must not hold an address" in m.unread[("Team A", key)]
    shown = page.render(m) + brief.brief(m, "Team A") + walk.text(m, "Sell-through")
    assert not any(part in shown for part in ("ana@", "boss@", "@ana"))


def test_an_address_in_the_text_of_a_note_is_left_out_of_everything_shown(tmp_path):
    root = small.write(tmp_path, small.NOTES)
    path = root / "Selling.md"
    path.write_text(path.read_text(encoding="utf-8").replace("A note for the tests.", "Ask ana.perez@testco.example about it."), encoding="utf-8")
    m = model.load(root)
    assert any("the text holds an address" in p for p in m.problems) and m.notes["Selling"].first == "Ask [address left out] about it."
    assert "ana.perez" not in page.render(m) + brief.brief(m, "Selling")


def test_a_list_does_not_take_true_or_false_and_a_link_is_not_named_twice(tmp_path):
    m = small.load(tmp_path / "a", Team_A=TEAM.replace("skills: [selling]", "skills: [true]"))
    assert "must be a list of words or numbers" in m.unread[("Team A", "skills")]
    twice = small.NOTES["Share"].replace('  - "[[Made]]"', '  - "[[Sold]]"')
    m = small.load(tmp_path / "b", Share=twice)
    assert "inputs names the same note twice" in m.unread[("Share", "inputs")] and m.gives("Share") is None


def test_names_that_do_not_pair_with_what_goes_in_are_not_used(tmp_path):
    m = small.load(tmp_path, Share=small.swap("Share", "names: [sold, made]", "names: [sold, made, extra]").replace("sold / made", "sold / made + extra"))
    assert {key for name, key in m.unread if name == "Share"} == {"names", "expression"}
    assert m.pairs("Share") == [] and m.gives("Share") is None and m.links("Share", "inputs") == ["Sold", "Made"]


def test_a_result_that_is_not_a_number_is_no_result(tmp_path):
    assert calc.evaluate("a * 1e400", {"a": 1.0}) == float("inf")
    m = small.load(tmp_path, Share=small.swap("Share", "expression: sold / made * 100", "expression: sold / made * 1e400"))
    assert m.problems == [] and m.gives("Share") is None and "inf" not in walk.text(m, "Sell-through")


def test_objectives_on_the_map_note_must_be_a_list_of_objectives(tmp_path):
    m = small.load(tmp_path, About=small.NOTES["About"] + "objectives: hello\n")
    assert [p for p in m.problems if "objectives must list objectives" in p] and not m.fatal


# ---- loud wherever someone reads -------------------------------------------------------------------------------------

def test_what_a_note_cannot_do_without_is_a_question_of_the_walk(tmp_path):
    m = small.load(tmp_path / "a", Sell__through=small.swap("Sell-through", "target: 90.0", "target: about 90"))
    assert opens(m) == [("Sell-through", ("target",))] and "must be a number" in walk.opens(m)[0].unread
    said = walk.text(m, "Sell-through")
    assert "target written, could not be read" in said and "target not set" not in said
    assert "1 written answer on this walk was left out" in said
    missing = small.load(tmp_path / "b", Sell__through=small.without("Sell-through", "target"))
    assert opens(missing) == [("Sell-through", ("target",))] and not walk.opens(missing)[0].unread
    assert "target not set" in walk.text(missing, "Sell-through")
    link = small.load(tmp_path / "c", Report=small.swap("Report", "https://", "http://"))
    assert opens(link) == [("Report", ("url",))] and "url must start with https://" in walk.opens(link)[0].unread
    sums = small.load(tmp_path / "d", Share=small.swap("Share", "names: [sold, made]", "names: sold"))
    assert ("Share", ("names",)) in opens(sums) and "cannot be worked out, names written, could not be read" in walk.text(sums, "Sell-through")


@pytest.mark.parametrize(("note", "old", "new", "shown"), [
    ("Sold", "value: 30", "value: 1,000", "value written, could not be read"),
    ("Sell-through", "reported: 75.0", "reported: 75%", "reported written, could not be read"),
    ("Selling", "rag: green", "rag: fine", "rag written, could not be read"),
])
def test_the_walk_says_written_and_not_read_where_it_used_to_say_nothing_was_written(tmp_path, note, old, new, shown):
    assert old in small.NOTES[note]
    m = small.load(tmp_path, **{note.replace("-", "__"): small.NOTES[note].replace(old, new)})
    assert shown in walk.text(m, "Sell-through")
    for nothing in ("no value recorded", "no value published", "state unknown"):
        assert nothing not in walk.text(m, "Sell-through")


def test_everything_left_out_is_one_finding_each_with_its_reason(tmp_path):
    whole = small.load(tmp_path / "a")
    assert findings.unread(whole) == [] and findings.counts(whole)["unread"] == 0
    m = small.load(tmp_path / "b", Team_A=TEAM.replace("stack: [ledger]", "stack: ledger") + "shoe_size: 44\n",
                   Sold=small.swap("Sold", "as_of: 2026-09-30", "as_of: last week"))
    assert left_out(m) == ["Sold. As_of must be a date written as 2026-09-30.", "Team A. Shoe_size is not a property of a team.",
                           "Team A. Stack must be a list of words or numbers."]
    assert findings.counts(m)["unread"] == 3 and len(m.unread) == 3
    data = page.render(m)
    assert all(text.replace('"', '\\"') in data or text in data for text in left_out(m)) and '"unread":3' in data
    assert '["stack, written and left out","Stack must be a list of words or numbers."]' in data
    assert "## Written in this note and left out" in brief.brief(m, "Team A") and "Stack must be a list" in brief.brief(m, "Team A")
    assert "Elsewhere in this map 3 written answers and 0 whole notes could not be read" in brief.brief(m, "Ledger")
    assert "left out" not in brief.brief(whole, "Team A")


def test_the_terminal_names_what_was_left_out_and_next_lists_the_rest(tmp_path, capsys):
    root = small.write(tmp_path, {**small.NOTES, "Sold": small.swap("Sold", "as_of: 2026-09-30", "as_of: last week"),
                                  "Team A": TEAM.replace("stack: [ledger]", "stack: ledger")})
    assert cli.main(["--map", str(root), "next"]) == 0
    out, err = capsys.readouterr()
    assert "Written answers left out: 2. Whole notes left out: 0." in err and "  Sold: as_of must be a date" in err
    assert "Written, left out, and not a question of the walk  (1)" in out and "    Sold: as_of must be a date" in out
    assert "an answer was written and could not be read: stack must be a list" in out


def test_a_published_value_with_nothing_that_can_be_worked_out_behind_it_is_found(tmp_path):
    assert findings.no_match(small.load(tmp_path / "a")) == []
    m = small.load(tmp_path / "b", Share=small.swap("Share", "sold / made * 100", "sold / mad * 100"))
    assert [f.text for f in findings.no_match(m)] == [
        "Sell-through is published as 75.0 %. No calculation in the map can be worked out, so nothing here backs that value."]
    none = small.load(tmp_path / "c", Sell__through=small.without("Sell-through", "counted_by"))
    assert findings.no_match(none) == [] and ("Sell-through", ("counted_by",)) in opens(none)       # that one is an open question


def test_a_map_with_no_number_says_so_and_nothing_real_is_built(tmp_path, capsys, monkeypatch):
    root = small.write(tmp_path, {k: v for k, v in small.NOTES.items() if k not in ("Sell-through", "Sell more")})
    assert cli.main(["--map", str(root), "walk"]) == 0 and "no number to walk back from yet" in capsys.readouterr().out
    real = small.write(tmp_path / "real", {**small.NOTES, "About": small.NOTES["About"].replace("fictional: true", "fictional: false")})
    monkeypatch.setattr(cli.model, "MAP", real)
    monkeypatch.setattr(cli.model, "ROOT", tmp_path)
    assert cli.main(["build", "--check"]) == 1 and "does not say the company is fictional" in capsys.readouterr().err
