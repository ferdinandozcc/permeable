"""A mistake in one note stops nothing. What cannot be read is left out, and the walk asks its question again."""
import pytest
import small

from permeable import __main__ as cli
from permeable import brief, canvas, findings, page, walk
from permeable.model import load


def _runs(m) -> None:
    """Everything a person can ask of a map."""
    for kpi in m.kpis:
        walk.text(m, kpi)
        canvas.text(m, kpi)
    walk.next_steps(m)
    findings.every(m)
    findings.starts(m)
    for name in m.notes:
        brief.brief(m, name)
    page.render(m)
    cli.summary(m)


def test_an_answer_that_cannot_be_read_is_an_open_question_with_the_reason(tmp_path):
    m = small.load(tmp_path, Ledger=small.swap("Ledger", 'owned_by: "[[Team A]]"', "owned_by: Team A"))
    assert m.unread == {("Ledger", "owned_by"): 'owned_by must be a link written as "[[Note name]]"'}
    assert "owned_by" not in m.notes["Ledger"].props and len(m.problems) == 1 and not m.fatal
    asked = [q for q in walk.opens(m) if q.node == "Ledger"]
    assert [(q.keys, q.unread) for q in asked] == [(("owned_by",), m.unread[("Ledger", "owned_by")])]
    said = next(f.text for f in findings.open_questions(m))
    assert "An answer was written and could not be read. Owned_by must be a link" in said
    whole = small.load(tmp_path / "whole")
    assert whole.unread == {} and not [q for q in walk.opens(whole) if q.unread]


def test_the_rest_of_the_map_is_walked_as_before(tmp_path):
    broken = small.load(tmp_path / "a", Team_A=small.swap("Team A", "skills: [selling]", "skills: selling"))
    whole = small.load(tmp_path / "b", Team_A=small.without("Team A", "skills"))
    assert broken.problems and not whole.problems
    left_out = ("\n  1 written answer on this walk was left out because the map could not read it. "
                "`check` says why, and `found` lists it.")
    assert walk.text(broken, "Sell-through") == walk.text(whole, "Sell-through") + left_out      # walked the same, and it says so
    assert findings.counts(broken) == {**findings.counts(whole), "unread": 1}


def test_a_key_about_a_person_or_an_address_never_reaches_the_page(tmp_path):
    m = small.load(tmp_path, Team_A=small.swap("Team A", "contact: Team A lead", "contact: ana@testco.example\nemail: ana@testco.example"))
    assert {key for _, key in m.unread} == {"contact", "email"}
    assert "ana@testco.example" not in page.render(m) and "ana@" not in brief.brief(m, "Team A")
    assert "ana@testco.example" not in walk.text(m, "Sell-through")


def test_a_confirmation_that_cannot_be_read_is_no_confirmation(tmp_path):
    m = small.load(tmp_path, Ledger=small.swap("Ledger", "confirmed_on: 2026-10-01", "confirmed_on: 2026-10-09"))
    assert not m.confirmed("Ledger") and ("Ledger", "confirmed_by") in m.unread
    half = small.load(tmp_path / "b", Ledger=small.swap("Ledger", "confirmed_on: 2026-10-01\n", ""))
    assert not half.confirmed("Ledger") and small.load(tmp_path / "c").confirmed("Ledger")


def test_a_calculation_that_does_not_add_up_is_not_worked_out(tmp_path):
    m = small.load(tmp_path, Share=small.swap("Share", "names: [sold, made]", "names: [sold, built]"))
    assert m.gives("Share") is None and ("Share", "expression") in m.unread
    assert "cannot be worked out" in walk.text(m, "Sell-through")


def test_a_note_of_no_known_kind_is_left_out_and_what_pointed_at_it_is_open(tmp_path):
    m = small.load(tmp_path, Ledger=small.swap("Ledger", "type: data", "type: database"))
    assert "Ledger" not in m.notes and list(m.dropped) == ["Ledger"]
    assert {q.node for q in walk.opens(m) if q.keys == ("kept_in",)} == {"Sold", "Made", "Calls"}
    assert all("a note that could not be read" in q.unread for q in walk.opens(m) if q.keys == ("kept_in",))
    _runs(m)


def test_only_the_map_note_stops_a_walk(tmp_path, capsys):
    bad = small.write(tmp_path / "a", {**small.NOTES, "Ledger": small.swap("Ledger", "reach: sql", "reach: telepathy")})
    assert cli.main(["--map", str(bad), "walk"]) == 0
    said = capsys.readouterr()
    assert "Sell-through" in said.out and "1 problem in the notes" in said.err
    assert cli.main(["--map", str(bad), "check"]) == 1
    no_day = small.write(tmp_path / "b", {**small.NOTES, "About": small.swap("About", "as_of: 2026-10-05\n", "")})
    assert load(no_day).fatal == ["About.md: as_of is missing"]
    with pytest.raises(SystemExit):
        cli.main(["--map", str(no_day), "walk"])
    assert "cannot be read, so nothing can be walked" in capsys.readouterr().err
    assert cli.main(["--map", str(small.write(tmp_path / "c", small.NOTES)), "walk"]) == 0
    assert capsys.readouterr().err == ""


def test_every_answer_spoiled_or_removed_one_at_a_time_and_everything_still_runs(tmp_path):
    tried = 0
    for name, props in small.NOTES.items():
        if name == "About":
            continue
        lines = props.splitlines()
        for i, line in enumerate(lines):
            if line.startswith(("  - ", "type:")):
                continue
            key = line.split(":")[0]
            for j, spoiled in enumerate((f"{key}: [[[", f"{key}: 2026-99-99", f"{key}:\n  - 7\n  - \"[[Nobody]]\"", "")):
                rest = [ln for k, ln in enumerate(lines) if k != i and not (k > i and ln.startswith("  - ") and all(
                    x.startswith("  - ") for x in lines[i + 1:k + 1]))]
                text = "\n".join([*rest[:i], *([spoiled] if spoiled else []), *rest[i:]]) + "\n"
                m = small.load(tmp_path / f"{tried}-{j}", **{name.replace("-", "__").replace(" ", "_"): text})
                assert not m.fatal
                _runs(m)
                tried += 1
    assert tried > 150


def test_nothing_is_built_from_a_map_with_a_problem(tmp_path, monkeypatch, capsys):
    bad = small.write(tmp_path / "map", {**small.NOTES, "Ledger": small.swap("Ledger", "reach: sql", "reach: telepathy")})
    monkeypatch.setattr(cli.model, "MAP", bad)
    monkeypatch.setattr(cli.model, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(cli, "README", tmp_path / "README.md")
    assert cli.main(["build"]) == 1 and not (tmp_path / "docs").exists()
    assert "nothing is built from it" in capsys.readouterr().err
    monkeypatch.setattr(cli.model, "MAP", small.write(tmp_path / "good", small.NOTES))
    assert cli.main(["build"]) == 0 and (tmp_path / "docs" / "index.html").exists()
