"""A session asks, writes what was typed and nothing else, reads it back, and takes the team's word."""
import pytest
import small

from permeable import model, session, walk, write
from permeable.notes import Link

ON = "2026-10-05"                       # the day the small map describes
BARE = small.without("Selling", "confirmed_by", "confirmed_on")
DISPUTE = "disputed_by: Team A lead\ndisputed_on: 2026-10-03\ndispute: We sell by visit, not by call.\n"
WRITTEN = "Where is this work written down?"
WHY = "Contact must be a role, and channel the place to reach it, not a person's address."


def hold(root, lines, team="Team A", on=None):
    """A session where a person types these lines, then nothing."""
    said, feed = [], iter(lines)
    rec = session.run(root, team, on, lambda prompt: next(feed, ""), said.append)
    assert next(feed, None) is None, "a typed line was never read"
    return rec, "\n".join(said)


def texts(root):
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8") for p in sorted(root.rglob("*.md"))
            if "Sessions" not in p.parts}


def start(tmp_path, **changes):
    small.load(tmp_path, **changes)
    return tmp_path, texts(tmp_path)


def props(root, name):
    return model.load(root).notes[name].props


def test_a_whole_map_is_asked_nothing_and_nothing_is_written(tmp_path):
    root, before = start(tmp_path)
    rec, said = hold(root, [])
    assert texts(root) == before and "Every note about Team A is confirmed." in said
    assert (rec.answered, rec.left, rec.confirmed, rec.put) == ([], [], [], [])
    assert rec.path == f"Sessions/{ON} Team A.md" and (root / rec.path).is_file()


def test_an_answer_is_written_read_back_and_confirmed_by_the_team(tmp_path):
    root, before = start(tmp_path, Selling=small.without("Selling", "written_in"))
    rec, said = hold(root, ["guide", "Team A lead"])
    after = texts(root)
    assert {name for name in after if after[name] != before[name]} == {"Selling.md"}
    m = model.load(root)
    assert m.problems == [] and walk.opens(m) == [] and m.standing("Selling") == "confirmed"
    assert m.get("Selling", "written_in") == Link("Guide")                      # the name as the map has it
    assert m.get("Selling", "confirmed_on") == ON and m.get("Selling", "asked_on") == ON
    assert "changed_on" not in m.notes["Selling"].props                         # the confirmation covers the change
    assert rec.answered == [("Selling", WRITTEN, "guide")] and rec.confirmed == [("Selling", "Team A lead")]
    assert f"Selling  (Work)\n  {WRITTEN}" in said and f"{WRITTEN} Guide" in said


def test_a_change_the_team_does_not_confirm_undoes_the_old_confirmation(tmp_path):
    root, _ = start(tmp_path, Selling=small.without("Selling", "written_in"))
    rec, _ = hold(root, ["Guide", ""])
    m = model.load(root)
    assert m.standing("Selling") == "changed" and m.get("Selling", "changed_on") == ON
    assert m.get("Selling", "confirmed_by") == "Team A lead" and m.get("Selling", "confirmed_on") == "2026-10-01"
    assert rec.put == ["Selling"] and rec.confirmed == []


def test_nothing_typed_writes_no_answer(tmp_path):
    root, before = start(tmp_path, Selling=small.without("Selling", "written_in", "costs"))
    rec, _ = hold(root, [])
    assert texts(root) == before                                                # confirmed before, untouched, so not read back
    assert rec.left == [("Selling", WRITTEN)]                                    # what it costs is asked once and opens nothing
    root, before = start(tmp_path / "bare", Selling=BARE)
    rec, _ = hold(root, [])
    after = texts(root)
    assert after["Selling.md"] == before["Selling.md"].replace("---\nA note", f"asked_on: {ON}\n---\nA note")
    assert {name for name in after if after[name] != before[name]} == {"Selling.md"} and rec.put == ["Selling"]
    assert "confirmed_by" not in after["Selling.md"]


def test_a_dash_says_it_does_not_apply_and_a_note_cannot_do_without_some_answers(tmp_path):
    root, _ = start(tmp_path / "a", Selling=small.without("Selling", "written_in"))
    rec, _ = hold(root, ["-", "Team A lead"])
    m = model.load(root)
    assert m.get("Selling", "does_not_apply") == ["written_in"] and walk.opens(m) == [] and m.problems == []
    assert rec.closed == [("Selling", WRITTEN)] and rec.answered == []
    root, _ = start(tmp_path / "b", Sell__through=small.without("Sell-through", "target"))
    rec, said = hold(root, ["-", "90", "Team A lead"])
    assert "The map cannot do without this one." in said and props(root, "Sell-through")["target"] == 90
    assert rec.answered == [("Sell-through", "What is its target?", "90")] and model.load(root).problems == []


def test_a_name_the_map_does_not_have_is_added_only_on_a_yes_and_then_asked_about(tmp_path):
    root, before = start(tmp_path / "a", Selling=small.without("Selling", "written_in"))
    rec, said = hold(root, ["Playbook", "no", "Playbook", "maybe"])
    assert texts(root) == before and rec.added == [] and rec.left == [("Selling", WRITTEN)] and "Left open." in said
    root, _ = start(tmp_path / "b", Selling=small.without("Selling", "written_in"))
    rec, said = hold(root, ["Playbook", "yes", "document", "https://testco.example/playbook", "Team A lead"])
    m = model.load(root)
    assert "Playbook is not in the map. Add it as a new link? yes or no" not in said          # that line is asked, not said
    assert rec.added == [("link", "Playbook")] and (root / "Links" / "Playbook.md").is_file()
    assert m.problems == [] and walk.opens(m) == [] and m.get("Playbook", "url") == "https://testco.example/playbook"
    assert [a[:2] for a in rec.answered] == [("Selling", WRITTEN), ("Playbook", "What kind of link is it?"),
                                             ("Playbook", "What is its address?")]


def test_a_new_note_that_could_be_two_kinds_is_asked_which(tmp_path):
    root, _ = start(tmp_path, Selling=small.without("Selling", "measured_by"))
    asked = []

    def ask(prompt):
        asked.append(prompt)
        return {1: "Visits", 2: "figure"}.get(len(asked), "")

    rec = session.run(root, "Team A", None, ask, lambda line: None)
    assert "Visits is not in the map. Add it as a figure or a number, or nothing to go back? > " in asked[1]
    assert rec.added == [("figure", "Visits")] and model.load(root).kind("Visits") == "figure"
    assert model.load(root).get("Selling", "measured_by") == [Link("Visits")]


def test_a_note_of_the_wrong_kind_is_not_taken(tmp_path):
    root, before = start(tmp_path, Selling=small.without("Selling", "written_in"))
    rec, said = hold(root, ["Ledger", "team a"])
    assert texts(root) == before and rec.left == [("Selling", WRITTEN)]
    assert "Ledger is a data in this map, and this takes a link." in said
    assert "Team A is a team in this map, and this takes a link." in said


def test_an_answer_the_map_cannot_read_is_taken_out_again(tmp_path):
    root, before = start(tmp_path / "a", Team_A=small.without("Team A", "contact", "channel"))
    rec, said = hold(root, ["lead@testco.example", "boss@testco.example"])
    assert said.count("The map could not read that. " + WHY) == 2 and "Left open." in said
    assert texts(root) == before                                                # put back as it was, to the letter
    assert rec.left == [("Team A", "Who is the contact and where do you reach them?")]
    root, _ = start(tmp_path / "b", Team_A=small.without("Team A", "contact", "channel"))
    rec, _ = hold(root, ["lead@testco.example", "Team A lead", "#team-a", "Team A lead"])
    assert props(root, "Team A")["contact"] == "Team A lead" and props(root, "Team A")["channel"] == "#team-a"
    assert model.load(root).problems == [] and model.load(root).standing("Team A") == "confirmed"


def test_a_note_added_for_an_answer_that_fails_is_taken_away_again(tmp_path, monkeypatch):
    root, before = start(tmp_path, Selling=small.without("Selling", "written_in"))

    def fails(path, changes):
        raise ValueError("the disk is full")

    monkeypatch.setattr(write, "set_keys", fails)
    rec, said = hold(root, ["Playbook", "yes", "stop"])
    assert "The map could not read that. The disk is full." in said and rec.added == [] and rec.left == [("Selling", WRITTEN)]
    assert texts(root) == before and not (root / "Links" / "Playbook.md").exists()


@pytest.mark.parametrize(("node", "key", "typed", "value"), [
    ("Sold", "value", "1,240,000", 1240000), ("Sold", "value", "98.6", 98.6), ("Sold", "value", "-3", -3),
    ("Sold", "as_of", "2026-09-30", "2026-09-30"), ("Selling", "rag", "RED", "red"), ("Team A", "skills", "none", []),
    ("Team A", "skills", "selling, counting", ["selling", "counting"]), ("Selling", "status", "On plan.", "On plan."),
    ("Selling", "done_by", "team a", [Link("Team A")]), ("Sold", "kept_in", "LEDGER", Link("Ledger")),
])
def test_what_is_typed_becomes_the_value_the_map_takes(tmp_path, node, key, typed, value):
    m = small.load(tmp_path)
    assert session.parse(m, node, key, typed, lambda prompt: "") == (value, [])


@pytest.mark.parametrize(("node", "key", "typed"), [
    ("Sold", "value", "about 30"), ("Sold", "value", "1,24"), ("Sold", "as_of", "30/09/2026"), ("Sold", "as_of", "2026-13-40"),
    ("Selling", "rag", "purple"), ("Selling", "done_by", "Ledger"), ("Selling", "done_by", ","), ("Sold", "kept_in", "a/b"),
    ("Selling", "done_by", "Team B"),                                                    # new, and nobody says yes
])
def test_what_cannot_be_taken_as_typed_is_asked_again(tmp_path, node, key, typed):
    with pytest.raises(session.Unclear):
        session.parse(small.load(tmp_path), node, key, typed, lambda prompt: "")


def test_a_name_a_note_cannot_have_is_not_added_even_on_a_yes(tmp_path):
    root, before = start(tmp_path, Selling=small.without("Selling", "written_in"))
    with pytest.raises(session.Unclear, match="A note's name cannot hold /"):
        session.parse(model.load(root), "Selling", "written_in", "a/b", lambda prompt: "yes")
    rec, said = hold(root, ["Play/book", "What?"])
    assert texts(root) == before and rec.added == [] and "A note's name cannot hold /." in said and "cannot hold ?." in said


def test_a_note_that_was_only_named_is_asked_what_it_is(tmp_path):
    root, _ = start(tmp_path / "a", Selling=small.without("Selling", "measured_by"))
    rec, said = hold(root, ["Visits", "figure", "Visits made in the week.", "Ledger", "Team A", "12", "visits", "2026-10-02", "Team A lead", "same"])
    m = model.load(root)
    assert "In a sentence, what is Visits?" in said and m.notes["Visits"].first == "Visits made in the week."
    assert m.problems == [] and m.get("Visits", "value") == 12 and m.standing("Visits") == "confirmed"
    assert ("Visits", "In a sentence, what is Visits?", "Visits made in the week.") in rec.answered
    _, said = hold(root, [])
    assert "In a sentence" not in said                                          # said once, not asked again
    root, _ = start(tmp_path / "b", Selling=small.without("Selling", "measured_by"))
    _, said = hold(root, ["Visits", "figure", ""])
    assert model.load(root).notes["Visits"].first.startswith("Named in a session on 2026-10-05.")
    _, said = hold(root, ["-"])                                             # a dash is no description either
    assert "In a sentence, what is Visits?" in said and model.load(root).notes["Visits"].first.startswith("Named in a session")


def test_describing_a_confirmed_note_is_a_change_the_team_has_not_confirmed(tmp_path):
    root, _ = start(tmp_path)
    path = root / "Selling.md"
    path.write_text(path.read_text(encoding="utf-8").replace("A note for the tests.", write.STUB.format(day="2026-10-01")), encoding="utf-8")
    hold(root, ["Selling to shops.", ""])
    m = model.load(root)
    assert m.notes["Selling"].first == "Selling to shops." and m.standing("Selling") == "changed" and m.problems == []


def test_a_team_disputes_a_note_in_its_own_words(tmp_path):
    root, _ = start(tmp_path / "a", Selling=BARE)
    rec, _ = hold(root, ["no", "Team A lead", "We sell by visit, not by call."])
    m = model.load(root)
    assert m.problems == [] and m.standing("Selling") == "disputed" and m.get("Selling", "disputed_on") == ON
    assert m.get("Selling", "dispute") == "We sell by visit, not by call." and "confirmed_by" not in m.notes["Selling"].props
    assert rec.disputed == [("Selling", "Team A lead", "We sell by visit, not by call.")] and rec.confirmed == []
    for count, lines in enumerate((["no", "Team A lead", ""], ["no", "", "It is wrong."], ["no", "lead@testco.example", "It is wrong."])):
        root, _ = start(tmp_path / str(count), Selling=BARE)
        rec, said = hold(root, lines)
        assert ("A dispute needs a role and the team's words, and no address in either. No dispute was written, and the note is "
                "kept as put to the team.") in said and "Nothing was written" not in said
        assert model.load(root).standing("Selling") == "asked" and rec.disputed == [] and rec.put == ["Selling"]
        assert "disputed" not in texts(root)["Selling.md"]


def test_a_confirmation_ends_a_dispute_and_the_record_keeps_what_it_said(tmp_path):
    root, _ = start(tmp_path, Selling=BARE + DISPUTE)
    rec, said = hold(root, ["Team A lead"])
    m = model.load(root)
    assert "Disputed by the Team A lead on 2026-10-03." in said
    assert m.standing("Selling") == "confirmed" and not {"disputed_by", "disputed_on", "dispute"} & set(m.notes["Selling"].props)
    assert rec.withdrawn == [("Selling", "We sell by visit, not by call.")]
    assert "## Disputes a confirmation ended (1)\n\n- Selling. We sell by visit, not by call." in (root / rec.path).read_text()


def test_a_role_is_not_an_address_and_same_repeats_the_last_role(tmp_path):
    bare_calls = small.NOTES["Calls"].replace(small.OK, "")
    root, _ = start(tmp_path / "a", Selling=BARE, Calls=bare_calls)
    rec, said = hold(root, ["lead@testco.example", "same"])
    assert said.count("That is not a role. No confirmation was written, and the note is kept as put to the team.") == 2 and rec.confirmed == [] and len(rec.put) == 2
    assert "confirmed_by" not in texts(root)["Selling.md"] + texts(root)["Calls.md"]
    root, _ = start(tmp_path / "b", Selling=BARE, Calls=bare_calls)
    rec, _ = hold(root, ["Team A lead", "same"])
    assert rec.confirmed == [("Selling", "Team A lead"), ("Calls", "Team A lead")]
    assert all(model.load(root).standing(n) == "confirmed" for n in ("Selling", "Calls"))


def test_stop_leaves_the_rest_open_and_still_says_what_was_put_to_the_team(tmp_path):
    root, before = start(tmp_path / "a", Selling=small.without("Selling", "written_in", "costs"))
    rec, _ = hold(root, ["stop"])
    assert texts(root) == before and [q for _, q in rec.left] == [WRITTEN]
    root, before = start(tmp_path / "b", Selling=BARE, Calls=small.NOTES["Calls"].replace(small.OK, ""))
    rec, _ = hold(root, ["Team A lead", "stop"])                                 # one note read back, then stop
    assert rec.confirmed == [("Selling", "Team A lead")] and rec.put == [] and rec.not_reached == ["Calls"]
    assert texts(root)["Calls.md"] == before["Calls.md"]                         # never read to the team, so nothing says it was
    assert "## Not reached in the read back (1)\n\n- Calls" in (root / rec.path).read_text(encoding="utf-8")


def test_a_state_typed_today_is_dated_today_and_half_an_answer_stays_a_question(tmp_path):
    stateless = small.without("Selling", "rag", "status", "as_of")
    root, _ = start(tmp_path / "a", Selling=stateless)
    rec, said = hold(root, ["yes", "amber", "Two seats are open.", "Team A lead"], on="2026-10-07")
    got = props(root, "Selling")
    assert (got["rag"], got["status"], got["as_of"]) == ("amber", "Two seats are open.", "2026-10-07")
    assert "The state. One of green, amber, red." in said and "In one sentence, why. A sentence." in said
    assert rec.answered == [("Selling", "What is the situation there today?", "amber Two seats are open.")]
    root, _ = start(tmp_path / "b", Selling=stateless)
    rec, _ = hold(root, ["amber", "", ""])
    m = model.load(root)
    assert m.get("Selling", "rag") == "amber" and [q.keys for q in walk.opens(m)] == [("rag", "status")]
    assert rec.left == [("Selling", "What is the situation there today?")] and rec.answered == []
    rec, said = hold(root, ["Late.", "Team A lead"])                             # the next session asks only the half that is missing
    assert "The state. One of" not in said and props(root, "Selling")["status"] == "Late." and walk.opens(model.load(root)) == []


def test_values_the_walk_does_not_ask_for_are_asked_once_and_open_nothing(tmp_path):
    valueless = small.without("Sold", "value", "unit", "as_of")
    root, _ = start(tmp_path / "a", Sold=valueless)
    rec, said = hold(root, [])
    assert "What is this figure today?" in said and "What unit is it in?" in said and "On what day was that value true?" not in said
    assert rec.left == [] and walk.opens(model.load(root)) == []
    root, _ = start(tmp_path / "b", Sold=valueless)
    rec, said = hold(root, ["30", "units", "-", "2026-09-30", "Team A lead"])
    got = props(root, "Sold")
    assert (got["value"], got["unit"], got["as_of"]) == (30, "units", "2026-09-30") and "Leave it empty to come back to it." in said
    assert model.load(root).gives("Share") == 75.0 and model.load(root).problems == []


def test_the_day_of_a_session(tmp_path):
    root, before = start(tmp_path / "a", Selling=BARE)
    for team, on, lines, why in (("Team A", "2026-10-01", [], "before that day"), ("Team A", "soon", [], "a day that exists"),
                                 ("Team A", "2026-13-40", [], "a day that exists"), ("Team A", "2026-02-30", [], "a day that exists"),
                                 ("Team B", None, [], "No team in the map is called Team B. The teams are Team A."),
                                 ("Team B", None, ["no"], "No team in the map is called Team B."),
                                 ("Team A", "2026-10-09", ["no"], "Nothing was written. A session on 2026-10-09 cannot write"),
                                 ("Team A", "2026-10-09", [], "Nothing was written.")):
        with pytest.raises(session.Stop, match=why):
            hold(root, lines, team=team, on=on)
    assert texts(root) == before and not (root / "Sessions").exists()             # refused, and nothing at all was written
    asked = []
    rec = session.run(root, "Team A", "2026-10-09", lambda prompt: asked.append(prompt) or {1: "yes", 2: "Team A lead"}.get(len(asked), ""),
                      lambda line: None)
    assert asked[0].startswith("The map describes 2026-10-05 and this session is on 2026-10-09.") and "Move the day" in asked[0]
    m = model.load(root)
    assert m.about["as_of"] == "2026-10-09" and rec.moved_from == ON and m.get("Selling", "confirmed_on") == "2026-10-09"
    assert m.problems == [] and "The map described 2026-10-05 before this session" in (root / rec.path).read_text(encoding="utf-8")


def test_with_no_team_named_nothing_is_confirmed(tmp_path):
    root, before = start(tmp_path, Selling=small.without("Selling", "written_in", "confirmed_by", "confirmed_on"))
    rec, said = hold(root, ["Guide"], team=None)
    after = texts(root)
    assert "nothing is confirmed. A confirmation is a team's to give." in said and rec.confirmed == [] and rec.put == []
    assert sum(t.count("confirmed_by") for t in after.values()) == sum(t.count("confirmed_by") for t in before.values())
    assert "asked_on" not in after["Selling.md"] and props(root, "Selling")["written_in"] == Link("Guide")
    assert rec.path == f"Sessions/{ON} No team.md"


def test_each_session_is_kept_and_the_walk_does_not_read_what_is_kept(tmp_path):
    root, _ = start(tmp_path, Selling=small.without("Selling", "written_in"))
    first, _ = hold(root, ["Guide", "Team A lead"])
    second, _ = hold(root, [])
    assert (first.path, second.path) == (f"Sessions/{ON} Team A.md", f"Sessions/{ON} Team A 2.md")
    kept = (root / first.path).read_text(encoding="utf-8")
    assert kept.startswith(f"# Session with Team A on {ON}\n\nWritten by `python -m permeable session` from what was typed")
    assert f"## Answered (1)\n\n- Selling. {WRITTEN} Guide" in kept and "## Confirmed (1)\n\n- Selling, by the Team A lead" in kept
    m = model.load(root)
    assert m.problems == [] and len(m.notes) == len(small.NOTES) - 1                 # the map note is not a note of the walk


def test_the_sheet_says_what_to_ask_a_team_and_what_to_read_back(tmp_path):
    whole = session.sheet(small.load(tmp_path / "a"), "team a")
    assert whole.startswith("# Session sheet for Team A\n\nWritten by code from the map of Testco as of 2026-10-05. No model wrote this.")
    assert "Testco is a fictional company." in whole and "Ask the Team A lead in #team-a." in whole
    assert "## Ask (0)\n\nNothing. Every question that goes to this team has an answer." in whole
    assert "## Read back, and ask if it is right (0)\n\nNothing. The team has confirmed every note about it." in whole
    m = small.load(tmp_path / "b", Selling=small.without("Selling", "written_in", "confirmed_by", "confirmed_on"),
                   Second=small.NOTES["Sell-through"].replace("[[Share]]", "[[Share 2]]"),
                   Share_2=small.swap("Share", "[[Sold]]", "[[Calls]]").replace("sold", "calls"))
    sheet = session.sheet(m, "Team A")
    assert f"## Ask (2)\n\n1. Calls (figure). What work makes this figure bigger or smaller?\n2. Selling (work). {WRITTEN}" in sheet
    assert "### Selling (work)\n\nA note for the tests.\n\n- What it costs, in the team's words. A call a day.\n- Who does this work? Team A\n" in sheet
    assert "- Nobody on the team has confirmed this note." in sheet and "About every number in the map." in sheet
    one = session.sheet(m, "Team A", "Second")                                   # Selling is not on the way back from this one
    assert "About Second only." in one and "## Ask (1)\n\n1. Calls (figure)." in one and "Selling" not in one
    assert "## Read back, and ask if it is right (0)" in one
    with pytest.raises(session.Stop, match="No team in the map is called Team B"):
        session.sheet(m, "Team B")
