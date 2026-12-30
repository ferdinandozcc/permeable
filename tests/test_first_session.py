"""What a session with a real person leaves in this repository: a day and counts, and a page on how to hold the first one."""
import json

import pytest

from permeable import __main__ as cli
from permeable import model, real, schema, session

REC = session.Record(team="Field Service", on="2027-01-12",
                     answered=[("First-time fix rate", "Where is this value published?", "the ops deck"), ("Parts", "Who owns this data?", "Marta's team")],
                     left=[("Parts", "How often is it updated?")], partly=[("Dispatch", "What is the situation there today?", "amber")],
                     closed=[("Orders", "What work makes this figure bigger or smaller?")], added=[("team", "Field Service")],
                     confirmed=[("Dispatch", "Field Service lead")], disputed=[("Parts", "Field Service lead", "We count stock on Mondays.")],
                     put=["Rota"], not_reached=["Vans", "Depot"])
LINE = {"on": "2027-01-12", "answered": 2, "answered_in_part": 1, "left_open": 1, "closed": 1, "notes_added": 1, "confirmed": 1,
        "disputed": 1, "read_back_and_left": 1, "not_reached": 2, "drafts_shown": 0, "drafts_accepted": 0, "drafts_refused": 0,
        "drafts_taken_back": 0}


def test_a_record_gives_a_day_and_counts_and_none_of_its_words():
    text = session.record(REC)
    assert "Marta's team" in text and "We count stock on Mondays." in text         # the record itself keeps what was said
    line = real.tally(text)
    assert line == LINE and real.asked(line) == 5
    printed = json.dumps(line)
    for said in ("Field Service", "Marta", "Parts", "Dispatch", "ops deck", "Mondays", "lead"):
        assert said not in printed, said
    assert all(isinstance(value, int) for key, value in line.items() if key != "on")
    assert real.tally("# Notes from a meeting\n\n## Answered (3)\n") is None      # not a record of a session, so nothing is taken


def test_counts_reads_every_record_of_a_map_oldest_first(tmp_path, capsys):
    folder = tmp_path / "map" / "Sessions"
    folder.mkdir(parents=True)
    later = session.Record(team=None, on="2027-02-02", left=[("A", "b")])
    (folder / "a session with everyone.md").write_text(session.record(later), encoding="utf-8")
    (folder / "b session with Field Service.md").write_text(session.record(REC), encoding="utf-8")   # the alphabet is not the order of the days
    (folder / "shopping.md").write_text("# Milk\n", encoding="utf-8")
    lines = real.counts(tmp_path / "map")
    assert [line["on"] for line in lines] == ["2027-01-12", "2027-02-02"] and lines[0] == LINE and lines[1]["left_open"] == 1
    assert cli.main(["--map", str(tmp_path / "map"), "counts"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert [json.loads(row) for row in out] == lines and "Field Service" not in "".join(out)
    assert cli.main(["counts"]) == 2                                              # the example in this repository is no real session
    assert cli.main(["--map", str(tmp_path / "empty"), "counts"]) == 1


def test_a_line_that_holds_anything_but_a_day_and_whole_numbers_is_refused(tmp_path):
    assert real.problems([LINE]) == [] and real.problems([]) == []
    for bad in ({**LINE, "company": "Acme"}, {**LINE, "team": "Field Service"}, {k: v for k, v in LINE.items() if k != "disputed"},
                {**LINE, "answered": "two"}, {**LINE, "answered": 2.5}, {**LINE, "confirmed": True}, {**LINE, "left_open": -1},
                {**LINE, "on": "12 January"}, {**LINE, "on": "2027-02-30"}, {**LINE, "on": 20270112}, "2027-01-12", [1, 2]):
        assert real.problems([LINE, bad]), bad
    assert real.problems({"on": "2027-01-12"}) == ["sessions.json must be a list of lines"]
    book = tmp_path / "sessions.json"
    book.write_text(json.dumps([{**LINE, "note": "went well with Marta"}]), encoding="utf-8")
    with pytest.raises(SystemExit):
        real.read(book)
    book.write_text(json.dumps([{**LINE, "on": "2027-03-01"}, LINE]), encoding="utf-8")
    assert [line["on"] for line in real.read(book)] == ["2027-01-12", "2027-03-01"]
    assert real.read(tmp_path / "none.json") == []


def test_the_section_is_empty_and_says_so_until_a_line_exists():
    assert real.section([]) == real.EMPTY and "No session has been held with a real person yet" in real.EMPTY
    text = real.section([LINE])
    assert "| 2027-01-12 | 5 | 3 | 1 | 1 | 1 |" in text and "Counts only." in text and real.EMPTY not in text


def test_today_the_repository_claims_no_session_with_a_real_person():
    assert json.loads((model.ROOT / "sessions.json").read_text(encoding="utf-8")) == []
    readme = (model.ROOT / "README.md").read_text(encoding="utf-8")
    assert f"<!-- sessions:start -->\n{real.EMPTY}\n<!-- sessions:end -->" in readme
    assert "No session has been held with a real team as this is written." in (model.ROOT / "FIRST_SESSION.md").read_text(encoding="utf-8")


def test_the_readme_section_is_written_by_the_build_from_the_file(tmp_path, monkeypatch):
    monkeypatch.setattr(cli.model, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "README", tmp_path / "README.md")
    whole = (model.MAP.parent / "README.md").read_text(encoding="utf-8")
    (tmp_path / "README.md").write_text(whole, encoding="utf-8")
    (tmp_path / "sessions.json").write_text(json.dumps([LINE]), encoding="utf-8")
    files = cli.built(model.load())
    assert "| 2027-01-12 | 5 | 3 | 1 | 1 | 1 |" in files[tmp_path / "README.md"] and real.EMPTY not in files[tmp_path / "README.md"]
    assert files[tmp_path / "FIRST_SESSION.md"] == real.guide()
    (tmp_path / "sessions.json").write_text(json.dumps([{**LINE, "who": "Marta"}]), encoding="utf-8")
    with pytest.raises(SystemExit):
        cli.built(model.load())


def test_the_page_for_a_first_session_asks_what_the_code_asks():
    page = real.guide()
    for kind, _ in real.LAYERS:
        for ask in schema.ASKS[kind]:
            assert f"- {ask.question}" in page, ask.question
        for key in schema.REQUIRED.get(kind, ()):
            assert f"- {schema.NEEDS[key]}" in page
    assert {kind for kind, _ in real.LAYERS} == set(schema.ASKS) - {"objective", "link"}
    for command in ("new", "session", "walk", "next", "counts"):
        assert f"python -m permeable --map ../first-map {command}" in page or f"python -m permeable {command} " in page, command


def test_what_the_page_says_can_stop_a_session_is_true_of_the_code(tmp_path, capsys):
    root = tmp_path / "first-map"
    assert cli.main(["new", str(root), "--company", "The company", "--as-of", "2027-01-12", "--number", "The number"]) == 0
    m = model.load(root)
    assert len(m.problems) == 3 and not m.of("team")                              # the warning a new map opens with, and no team yet
    assert "says 3 things in the notes could not be read" in real.guide()
    capsys.readouterr()
    assert cli.main(["--map", str(root), "sheet", "--team", "Any team"]) != 0     # so no sheet can be printed beforehand
    assert "none yet" in capsys.readouterr().err
    assert "`sheet` needs a team that is already in the map, and a new map has none" in real.guide()
    assert not hasattr(session, "back") and not hasattr(session, "undo") and "There is no way back" in real.guide()
