"""What the fifth review found in the writer and the session: nothing typed is lost or changed, and nothing half done is left."""
from pathlib import Path

import pytest
import small

from permeable import model, notes, session, write
from permeable.notes import Link

NOTE = "---\ntype: work\nstatus: ok\n  # a comment someone left\nrag: amber\n---\nFirst paragraph.\n\nSecond paragraph stays.\n"
WRITTEN = "Where is this work written down?"


def hold(root, lines, team="Team A", on=None):
    said, feed = [], iter(lines)
    rec = session.run(root, team, on, lambda prompt: next(feed, ""), said.append)
    assert next(feed, None) is None, "a typed line was never read"
    return rec, "\n".join(said)


def texts(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file() and "Sessions" not in p.parts}


# ---- the writer ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", [
    'He said "we\'re on plan" and we\'re not.', "Calls #1 channel", "- waiting", "? unsure", "*starred", "&and", "%percent", "|pipe",
    ">more", "@handle", "`tick`", "{braces}", "key: value", "ends with a colon:", "it''s doubled", '"quoted" whole', '- he said "we\'re late"', 'note: it\'\'s "x" and it\'s y', "'single' whole",
    ["[a]b", 'say "hi"', "it's", "a, b", "x: y"], "back\\slash", "ünïcödé and 数字",
])
def test_no_character_of_what_was_typed_is_lost_or_changed(tmp_path, value):
    path = tmp_path / "n.md"
    path.write_text(NOTE, encoding="utf-8")
    write.set_keys(path, {"answer": value})
    note = notes.parse(path.read_text(encoding="utf-8"))
    assert note.errors == [] and note.bad == {} and note.props["answer"] == value
    line = next(row for row in path.read_text(encoding="utf-8").splitlines() if row.startswith("answer:"))
    risky = not isinstance(value, list) and (value[0] in write.SIGNS or ": " in value or " #" in value or value.endswith(":"))
    assert not risky or line[len("answer: ")] in "\"'"                        # what YAML would read as something else goes in quotes


def test_the_way_lines_end_and_the_rest_of_the_note_stay_as_they_were(tmp_path):
    path = tmp_path / "n.md"
    path.write_bytes(NOTE.replace("\n", "\r\n").encode("utf-8"))
    write.set_keys(path, {"status": "late", "costs": "A call a day."})
    raw = path.read_bytes().decode("utf-8")
    assert raw.count("\r\n") == raw.count("\n") == NOTE.count("\n") + 1 and "status: late\r\n  # a comment someone left\r\n" in raw
    write.set_text(path, "A better first paragraph.")
    raw = path.read_bytes().decode("utf-8")
    assert raw.endswith("---\r\nA better first paragraph.\r\n\r\nSecond paragraph stays.\r\n") and raw.count("\r\n") == raw.count("\n")


def test_a_note_the_writer_cannot_be_sure_of_is_not_written_into(tmp_path):
    for count, (text, why) in enumerate((("---\ntype: work\nrag: amber\n", "no properties"), ("Just text.\n", "no properties"),
                                         ("---\ntype: work\nrag: amber\nrag: red\n---\n", "rag written twice"))):
        path = tmp_path / f"{count}.md"
        path.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError, match=why):
            write.set_keys(path, {"rag": "green"})
        assert path.read_text(encoding="utf-8") == text
    with pytest.raises(ValueError, match="cannot hold"):
        write.stub(tmp_path, "team", "../outside", "2026-10-05")


def test_a_write_that_fails_half_way_leaves_the_note_whole(tmp_path, monkeypatch):
    path = tmp_path / "n.md"
    path.write_text(NOTE, encoding="utf-8")

    def full(self, target):
        raise OSError("the disk is full")

    monkeypatch.setattr(Path, "replace", full)
    with pytest.raises(OSError, match="the disk is full"):
        write.set_keys(path, {"rag": "green"})
    assert path.read_text(encoding="utf-8") == NOTE and [p.name for p in tmp_path.iterdir()] == ["n.md"]


# ---- the session -----------------------------------------------------------------------------------------------------

def test_when_the_second_new_note_fails_the_first_is_taken_away_too(tmp_path, monkeypatch):
    small.load(tmp_path, Selling=small.without("Selling", "done_by"))
    before, real, made = texts(tmp_path), write.stub, []

    def second_fails(root, kind, name, day, text=write.STUB):
        if made:
            raise ValueError(f"{name} is already there")
        made.append(name)
        return real(root, kind, name, day, text)

    monkeypatch.setattr(write, "stub", second_fails)
    rec, said = hold(tmp_path, ["Team B, Team C", "yes", "yes", ""])
    assert "The map could not read that. Team C is already there." in said and rec.added == []
    assert made == ["Team B"] and texts(tmp_path) == before               # the first was made, and it is gone again


def test_a_description_that_cannot_be_finished_is_taken_back(tmp_path, monkeypatch):
    small.load(tmp_path)
    path = tmp_path / "Selling.md"
    path.write_text(path.read_text(encoding="utf-8").replace("A note for the tests.", write.STUB.format(day="2026-10-01")), encoding="utf-8")
    before, real = texts(tmp_path), write.set_keys
    monkeypatch.setattr(write, "set_keys", lambda p, changes: (_ for _ in ()).throw(OSError("no room")) if "changed_on" in changes else real(p, changes))
    rec, said = hold(tmp_path, ["Selling to shops."])
    assert "Nothing was written. No room." in said and texts(tmp_path) == before and rec.answered == []
    monkeypatch.undo()
    rec, said = hold(tmp_path, ["Named by the team as its main work."])
    assert "That is how an undescribed note starts, so it is not taken as a description." in said and texts(tmp_path) == before
    rec, _ = hold(tmp_path, ["Selling to shops.", "Team A lead"])
    m = model.load(tmp_path)
    assert m.notes["Selling"].first == "Selling to shops." and m.standing("Selling") == "confirmed" and rec.confirmed == [("Selling", "Team A lead")]


def test_show_reads_the_note_so_far_and_two_slips_do_not_lose_a_question(tmp_path):
    small.load(tmp_path, Selling=small.without("Selling", "written_in"))
    rec, said = hold(tmp_path, ["show", "Ledger", "Team A", "yes", "Guide", "Team A lead"])
    assert "Selling so far." in said and "Who does this work? Team A" in said
    assert "1 questions were left open. Go through them once more?" not in said            # that line is asked, not said
    assert rec.left == [] and rec.answered == [("Selling", WRITTEN, "Guide")]
    assert model.load(tmp_path).get("Selling", "written_in") == Link("Guide") and model.load(tmp_path).confirmed("Selling")


def test_half_an_answer_is_in_the_record(tmp_path):
    small.load(tmp_path, Selling=small.without("Selling", "rag", "status", "as_of"))
    rec, _ = hold(tmp_path, ["amber", "", "", ""])
    assert rec.partly == [("Selling", "What is the situation there today?", "amber")] and rec.left == [("Selling", "What is the situation there today?")]
    assert "## Answered in part (1)\n\n- Selling. What is the situation there today? amber" in (tmp_path / rec.path).read_text(encoding="utf-8")


def test_a_note_does_not_point_at_itself_or_twice_at_one_note_and_a_whole_number_stays_exact(tmp_path):
    m = small.load(tmp_path)
    for typed, why in (("selling", "cannot point at itself"), ("Ledger, ledger", "named twice")):
        with pytest.raises(session.Unclear, match=why):
            session.parse(m, "Selling", "depends_on", typed, lambda prompt: "")
    assert session.parse(m, "Sold", "value", "9007199254740993", lambda prompt: "") == (9007199254740993, [])
    assert session.parse(m, "Sold", "value", "1,240,000.5", lambda prompt: "") == (1240000.5, [])


def test_a_first_session_with_a_team_the_map_does_not_have_yet(tmp_path):
    small.load(tmp_path, Sell__through=small.without("Sell-through", "owned_by", "decided_by"), Share=small.without("Share", "used_by"))
    asked, said = [], []
    script = ["yes", "Sells to the north.", "Team B lead", "#team-b", "none", "selling", "ledger", "Chief of Tests", "Team B lead"]

    def ask(prompt):
        asked.append(prompt)
        return script[len(asked) - 1]

    rec = session.run(tmp_path, "Team B", None, ask, said.append)
    m = model.load(tmp_path)
    assert asked[0] == "No team in the map is called Team B. The teams are Team A. Add Team B as a new team? yes or no > "
    assert len(asked) == len(script) and "A session with Team B on 2026-10-05. 5 questions to start with." in said[0]
    assert rec.added == [("team", "Team B")] and m.kind("Team B") == "team" and m.notes["Team B"].first == "Sells to the north."
    assert m.get("Team B", "contact") == "Team B lead" and m.get("Team B", "reports_to") == "Chief of Tests" and m.problems == []
    assert rec.confirmed == [("Team B", "Team B lead")] and rec.left == [] and rec.path == "Sessions/2026-10-05 Team B.md"
    assert m.get("Sell-through", "owned_by") is None                              # that question goes to Team A, so Team B is not asked it
    assert not any("Sell-through" in line or "Share  (" in line for line in said)


def test_a_dispute_and_a_confirmation_say_which_session_they_were_typed_in(tmp_path):
    bare = small.without("Selling", "confirmed_by", "confirmed_on")
    small.load(tmp_path, Selling=bare)
    rec, said = hold(tmp_path, ["no", "Team A lead", 'He said "we\'re fine" and we\'re not.'])
    m = model.load(tmp_path)
    assert m.problems == [] and m.get("Selling", "dispute") == 'He said "we\'re fine" and we\'re not.'
    assert m.get("Selling", "said_in") == rec.path and m.said("Selling").endswith(f"Typed in a session, and the record is kept in {rec.path}.")
    assert "a role typed at this keyboard on this day, and the map claims no more than that" in said
    second, _ = hold(tmp_path, ["Team A lead"])
    m = model.load(tmp_path)
    assert m.standing("Selling") == "confirmed" and m.get("Selling", "said_in") == second.path == "Sessions/2026-10-05 Team A 2.md"
    assert second.withdrawn == [("Selling", 'He said "we\'re fine" and we\'re not.')]
    for count, words in enumerate(("ask ana@testco.example",)):
        small.load(tmp_path / str(count), Selling=bare)
        rec, said = hold(tmp_path / str(count), ["no", "Team A lead", words])
        assert "no address in either" in said and rec.disputed == []


def test_the_read_back_marks_what_was_written_today_and_the_start_says_what_could_not_be_read(tmp_path):
    small.load(tmp_path, Selling=small.without("Selling", "written_in"), Team_A=small.swap("Team A", "stack: [ledger]", "stack: ledger"))
    rec, said = hold(tmp_path, ["ledger", "Guide", "Team A lead", "same"])
    assert "1 written answers and 0 whole notes in this map could not be read." in said
    assert f"  New today. {WRITTEN} Guide" in said and "  New today. Who does this work?" not in said
    assert "  New today. What does this team work with? ledger" in said and "[1 more after this]" in said
    assert sorted(rec.confirmed) == [("Selling", "Team A lead"), ("Team A", "Team A lead")] and model.load(tmp_path).problems == []
