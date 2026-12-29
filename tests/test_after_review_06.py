"""What the sixth review found that needed no decision: the read back, the sheet, and sentences that said the wrong thing."""
import pytest
import small

from permeable import __main__ as cli
from permeable import findings, model, session, walk, write

BARE = small.without("Selling", "confirmed_by", "confirmed_on")


def hold(root, lines, team="Team A", on=None):
    said, feed = [], iter(lines)
    rec = session.run(root, team, on, lambda prompt: next(feed, ""), said.append)
    assert next(feed, None) is None, "a typed line was never read"
    return rec, "\n".join(said)


def texts(root):
    return {p.name: p.read_bytes() for p in sorted(root.glob("*.md"))}


@pytest.mark.parametrize("typed, what", [(["Team A lead"], "confirmed"), (["no", "Team A lead", "We sell by visit."], "disputed"), ([""], "put")])
def test_what_the_team_said_and_could_not_be_written_stops_nothing_and_is_in_the_record(tmp_path, monkeypatch, typed, what):
    small.load(tmp_path, Selling=BARE, Calls=small.NOTES["Calls"].replace(small.OK, ""))
    before, real = texts(tmp_path), write.set_keys

    def full(path, changes):
        if path.name == "Calls.md":
            raise OSError("the disk is full")
        return real(path, changes)

    monkeypatch.setattr(write, "set_keys", full)
    rec, said = hold(tmp_path, [*typed, *typed])                               # Calls is read back first and fails, Selling goes through
    assert rec.unwritten == [("Calls", "the disk is full")] and "Nothing was written. The disk is full." in said
    assert texts(tmp_path)["Calls.md"] == before["Calls.md"] and texts(tmp_path)["Selling.md"] != before["Selling.md"]
    assert [name for name, *_ in getattr(rec, what)] == ["Selling"] if what != "put" else rec.put == ["Selling"]
    kept = (tmp_path / rec.path).read_text(encoding="utf-8")
    assert "## Read back, and what the team said could not be written (1)\n\n- Calls. the disk is full" in kept
    assert "1 could not be written" in said


def test_a_dispute_a_confirmation_would_end_is_kept_when_the_confirmation_cannot_be_written(tmp_path, monkeypatch):
    small.load(tmp_path, Selling=BARE + 'disputed_by: Team A lead\ndisputed_on: 2026-10-03\ndispute: We sell by visit.\n')
    before = texts(tmp_path)
    monkeypatch.setattr(write, "set_keys", lambda path, changes: (_ for _ in ()).throw(OSError("no room")))
    rec, _ = hold(tmp_path, ["Team A lead"])
    assert rec.confirmed == [] and rec.withdrawn == [] and texts(tmp_path) == before
    assert model.load(tmp_path).standing("Selling") == "disputed"


def test_a_refused_role_or_dispute_says_what_was_and_was_not_written(tmp_path):
    small.load(tmp_path, Selling=BARE)
    rec, said = hold(tmp_path, ["lead@testco.example"])
    assert "No confirmation was written, and the note is kept as put to the team." in said and "Nothing was written" not in said
    assert model.load(tmp_path).get("Selling", "asked_on") == "2026-10-05" and rec.put == ["Selling"]


def test_one_half_of_a_question_set_aside_does_not_say_the_whole_question_does_not_apply(tmp_path):
    half = small.load(tmp_path / "a", Team_A=small.without("Team A", "channel", "confirmed_by", "confirmed_on") + "does_not_apply: [channel]\n")
    said = dict(session.answers(half, "Team A"))["Who is the contact and where do you reach them?"]
    assert said == "Team A lead Where to reach them does not apply here."
    both = small.load(tmp_path / "b", Team_A=small.without("Team A", "contact", "channel") + "does_not_apply: [contact, channel]\n")
    assert dict(session.answers(both, "Team A"))["Who is the contact and where do you reach them?"] == "Does not apply here."
    whole = small.load(tmp_path / "c")
    assert "does not apply" not in dict(session.answers(whole, "Team A"))["Who is the contact and where do you reach them?"]


def test_a_dash_on_what_a_note_is_says_why_it_does_nothing(tmp_path):
    small.load(tmp_path)
    path = tmp_path / "Selling.md"
    path.write_text(path.read_text(encoding="utf-8").replace("A note for the tests.", write.STUB.format(day="2026-10-01")), encoding="utf-8")
    before = texts(tmp_path)
    rec, said = hold(tmp_path, ["-"])
    assert "A note cannot do without a sentence on what it is. Leave it empty to come back to it." in said
    assert texts(tmp_path) == before and rec.answered == [] and rec.closed == []


def test_the_sheet_lists_what_a_note_is_and_the_answers_the_walk_does_not_ask_for(tmp_path):
    small.load(tmp_path, Sold=small.without("Sold", "value", "unit", "as_of"))
    path = tmp_path / "Selling.md"
    path.write_text(path.read_text(encoding="utf-8").replace("A note for the tests.", write.STUB.format(day="2026-10-01")), encoding="utf-8")
    sheet = session.sheet(model.load(tmp_path), "Team A")
    assert "## Say what each of these is (1)\n\n1. Selling (work). In a sentence, what is Selling?" in sheet
    assert "## Ask if there is time (" in sheet and "1. Sold (figure). What is this figure today?" in sheet
    assert sheet.index("## Say what each") < sheet.index("## Ask (") < sheet.index("## Ask if there is time") < sheet.index("## Read back")
    plain = session.sheet(small.load(tmp_path / "whole"), "Team A")
    assert "## Say what each" not in plain and "## Ask if there is time" not in plain      # nothing to list, so no empty heading


def test_counts_are_said_with_the_word_that_fits(tmp_path):
    assert (session.many(1, "note"), session.many(2, "note"), session.many(0, "note")) == ("1 note", "2 notes", "0 notes")
    assert session.many(1, "question was", "questions were") == "1 question was"
    small.load(tmp_path, Selling=small.without("Selling", "written_in", "confirmed_by", "confirmed_on"))
    _, said = hold(tmp_path, ["", "", "Team A lead"])
    assert "1 question to start with." in said and "Read this note back to Team A. Type the role" in said and "1 note confirmed" in said
    lines = []
    session.run(tmp_path, "Team A", None, lambda prompt: lines.append(prompt) or "", lambda line: None)
    assert any(p.startswith("\n1 question was left open. Go through it once more?") for p in lines)


def test_a_time_that_was_written_and_could_not_be_read_is_not_said_as_never_said(tmp_path):
    second = small.NOTES["Selling"].replace("shows_after_days: 7", "shows_after_days: 30")
    one = small.load(tmp_path / "a", Selling=small.swap("Selling", "shows_after_days: 7", "shows_after_days: soon"))
    assert walk.lag(one, "Sell-through") == ("No time the work behind it takes to show could be read. "
                                             "1 piece of work wrote a time that could not be read.")
    assert "has not said" not in walk.lag(one, "Sell-through") and "Nobody has said" not in walk.lag(one, "Sell-through")
    none = small.load(tmp_path / "b", Selling=small.without("Selling", "shows_after_days"))
    assert walk.lag(none, "Sell-through") == "Nobody has said how long the work behind it takes to show."
    assert walk.lag(small.load(tmp_path / "c"), "Sell-through").endswith("says it shows after 7 days.")
    both = small.load(tmp_path / "d", Visits=second.replace("shows_after_days: 30", "shows_after_days: soon"),
                      Sold=small.swap("Sold", '  - "[[Selling]]"', '  - "[[Selling]]"\n  - "[[Visits]]"'))
    assert walk.lag(both, "Sell-through") == ("The one piece of work behind it that gave a time says it shows after 7 days. "
                                              "1 piece of work wrote a time that could not be read.")


def test_a_source_read_as_an_export_or_a_file_is_not_called_kept_by_hand(tmp_path):
    for count, (line, said) in enumerate((("reach: export", "a program can read its measure only as an export from Ledger"),
                                          ("reach: file", "a program can read its measure only as a file from Ledger"))):
        check = findings.start(small.load(tmp_path / str(count), Ledger=small.swap("Ledger", "reach: sql", line)), "Selling")
        assert check.blockers == (said,)
    hand = findings.start(small.load(tmp_path / "h", Ledger=small.swap("Ledger", "updated: nightly", "updated: by hand")), "Selling")
    assert hand.blockers == ("its measure is kept by hand in Ledger",)


def test_one_team_is_said_as_one_team(tmp_path):
    two = small.NOTES["Selling"].replace("A note", "A note")
    m = small.load(tmp_path, Visits=two, Sold=small.swap("Sold", '  - "[[Selling]]"', '  - "[[Selling]]"\n  - "[[Visits]]"'))
    assert findings.moved(m, "Sold") == "2 pieces of work across 1 team move this figure."


def test_a_short_name_does_not_bring_up_every_note_that_holds_its_letters(tmp_path):
    m = small.load(tmp_path)
    asked = []
    with pytest.raises(session.Unclear):
        session.parse(m, "Selling", "written_in", "Gu", lambda prompt: asked.append(prompt) or "")
    assert "The map has" not in asked[0]                                         # Guide holds the letters and is not offered
    asked.clear()
    with pytest.raises(session.Unclear):
        session.parse(m, "Selling", "written_in", "Guides", lambda prompt: asked.append(prompt) or "")
    assert "The map has Guide." in asked[0]


def test_the_page_of_a_map_of_your_own_makes_the_folder_it_writes_to_and_names_a_canvas_it_left(tmp_path, capsys):
    root = tmp_path / "acme"
    assert cli.main(["new", str(root), "--company", "Acme", "--as-of", "2027-01-11", "--number", "Monthly churn"]) == 0
    (root / "Canvases").mkdir(exist_ok=True)
    (root / "Canvases" / "An old number.canvas").write_text("{}", encoding="utf-8")
    capsys.readouterr()
    out = tmp_path / "pages" / "deep" / "acme.html"
    assert cli.main(["--map", str(root), "page", "--out", str(out)]) == 0 and out.is_file()
    said = capsys.readouterr().out
    assert "Left as they were, since no number is named after them now: An old number.canvas." in said
    assert (root / "Canvases" / "An old number.canvas").is_file() and (root / "Canvases" / "Monthly churn.canvas").is_file()
    assert cli.main(["--map", str(root), "page", "--out", str(out)]) == 0
    (root / "Canvases" / "An old number.canvas").unlink()
    capsys.readouterr()
    assert cli.main(["--map", str(root), "page", "--out", str(out)]) == 0 and "Left as they were" not in capsys.readouterr().out
