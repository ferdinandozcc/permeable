"""What the example's page adds: a sheet, a session a script typed, a team's word and a bad answer.

All of it runs on copies that are thrown away. The script confirms nothing, and the map in the repository is not touched.
"""
import hashlib
import json
import re

import small

from permeable import demo, findings, model, page, session
from permeable.__main__ import main

M = model.load()
D = demo.build(M)


def _map() -> dict[str, str]:
    return {str(path.relative_to(model.MAP)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(model.MAP.rglob("*")) if path.is_file()}


def test_building_the_demo_changes_nothing_in_the_map_and_gives_the_same_thing_twice():
    before = _map()
    again = demo.build(model.load())
    assert _map() == before and not (model.MAP / "Sessions").exists()
    assert again == D
    text = json.dumps(D)
    assert "/tmp" not in text and "tmp" not in D["session"]["path"] and D["session"]["path"].startswith("Sessions/")


def test_the_scripted_session_confirms_nothing_and_changes_no_note_of_the_map():
    talk = D["session"]
    asked = [line for line in talk["lines"] if "typed" in line]
    roles = [line["typed"] for line in asked if "Confirmed by" in line["t"]]
    assert roles == [session.STOP]                                   # the only thing typed at a read back is stop
    assert not any("Who says so" in line["t"] for line in asked)     # and no dispute is typed either
    assert "## Confirmed" not in talk["record"] and "## Disputed" not in talk["record"]
    assert "## Not reached in the read back" in talk["record"] and "0 notes confirmed, 0 disputed" in talk["lines"][-1]["t"]
    assert M.standing("Enterprise renewals") == "asked" and M.get("Enterprise renewals", "rag") is None      # the map is as it was


def test_every_line_the_script_typed_is_marked_and_the_rest_is_the_sessions_own(tmp_path):
    talk = D["session"]
    typed = [line["typed"] for line in talk["lines"] if line.get("typed")]
    assert typed == ["orange", "amber", "Two large renewals slipped by a quarter.", "chat assistant", session.NO, session.STOP]
    said = [line["t"] for line in talk["lines"] if "typed" not in line]
    assert not any(answer in line for answer in ("orange", "chat assistant") for line in said)      # nothing typed hides in a plain line
    assert "  One of green, amber, red." in said                     # the session refused the word it does not have
    assert talk["answered"] == 2 and talk["left"] == 4
    assert {(row["title"], row["before"], row["after"]) for row in talk["moved"]} >= {
        ("Nobody has answered", 19, 17), ("Possible bottlenecks", 3, 2), ("A state no team has confirmed", 2, 3)}


def test_a_script_with_nothing_to_say_leaves_every_question_open():
    quiet = demo.replay(M, demo.TEAM, typed=())
    assert quiet["answered"] == 0 and quiet["moved"] == [] and [line["typed"] for line in quiet["lines"] if line.get("typed")] == [
        session.NO, session.STOP]


def test_the_sheet_is_the_one_the_command_prints(capsys):
    assert main(["sheet", "--team", demo.TEAM]) == 0
    assert D["sheet"] == {"team": "Sales", "text": capsys.readouterr().out.rstrip("\n") + "\n"}


def test_one_note_for_each_way_a_note_can_stand_with_its_team():
    cards = {card["key"]: card for card in D["stand"]}
    assert [card["key"] for card in D["stand"]] == ["proposed", "confirmed", "disputed"]
    assert cards["proposed"]["note"] == "Van stock sheet" and cards["proposed"]["ring"] and "No team is named" in cards["proposed"]["found"]
    assert cards["confirmed"]["note"] == "Technician rota sheet" and not cards["confirmed"]["ring"]
    assert cards["confirmed"]["said"].startswith("Confirmed by the ") and cards["confirmed"]["found"] == ""
    assert cards["disputed"]["note"] == "Van stock replenishment" and "They say this." in cards["disputed"]["said"]
    for card in D["stand"]:
        assert M.standing(card["note"]) == card["key"] or (card["key"] == "proposed" and not M.confirmed(card["note"]))


def test_a_bad_answer_is_said_as_written_and_not_read_and_the_rest_of_the_map_stands():
    broken = D["broken"]
    assert [(row["note"], row["was"], row["typed"]) for row in broken["rows"]] == [
        ("On-site repairs", "rag: amber", "rag: orange"), ("Expansion MRR", "value: 61000", "value: about 61000"),
        ("Churned MRR in the ledger", 'kept_in: "[[Billing ledger]]"', 'kept_in: "[[Billing leger]]"')]
    assert all(row["says"] for row in broken["rows"]) and broken["rows"][0]["asks"].startswith("What is the situation there today?")
    assert "An answer was written and could not be read" in broken["rows"][2]["asks"]
    assert {"title": "Written and could not be read", "before": 0, "after": 3} in broken["moved"]
    assert broken["notes"] == len(M.notes) and broken["dropped"] == 0 and findings.counts(M)["unread"] == 0
    assert broken["knock"] == [("Net revenue retention is published as 98.6 %. No calculation in the map can be worked out, "
                                "so nothing here backs that value.")]


def test_a_map_the_script_was_not_written_for_breaks_nothing(tmp_path):
    other = demo.build(small.load(tmp_path))
    assert "session" not in other and "sheet" not in other and other["broken"] is None and other["limits"] == demo.LIMITS
    assert [card["key"] for card in other["stand"]] == ["confirmed"]


def test_only_the_examples_page_carries_the_demo_and_a_map_of_your_own_gets_none(tmp_path):
    def data(html: str) -> dict:
        return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.DOTALL).group(1))

    shown = data(page.render(M, D))
    assert shown["demo"]["limits"] == demo.LIMITS and shown["guide"][-1]["look"] == "#l-session"
    mine = data(page.render(small.load(tmp_path)))
    assert mine["demo"] is None and mine["guide"][-1]["t"] == "See the whole map"
    assert 'id="l-session" hidden' in page.render(M, D) and 'id="limit" hidden' in page.render(M, D)       # shown only by the data


def test_a_question_nobody_answered_names_who_to_ask_on_its_card():
    stubs = [stub for walk_ in page.data(M)["walks"].values() for stub in walk_["stubs"]]
    assert stubs and all(stub["who"] for stub in stubs)
    assert {stub["who"] for stub in stubs if stub["of"] == "Enterprise renewals"} == {"Head of Sales"}
    assert {stub["who"] for stub in stubs if stub["of"] == "Van stock sheet"} == {"Chief Operating Officer"}      # the stand in


def test_the_first_screen_says_no_person_has_held_a_session_for_as_long_as_the_readme_does():
    readme = (model.ROOT / "README.md").read_text(encoding="utf-8")
    words = "No person has held a session with a real team"
    assert (words in readme) == (words in demo.LIMITS)      # the day a team holds one, both sentences change together
    assert words in demo.LIMITS and "typed by a script" in demo.LIMITS
