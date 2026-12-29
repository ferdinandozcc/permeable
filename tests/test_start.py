"""Where a first conversation can start. One gate, which is a team that is named and can be reached, and two lists."""
import json
import re

import small

from permeable import brief, findings, page
from permeable.__main__ import main, summary

B = small.NOTES["Team A"].replace("Team A lead", "Team B lead").replace("#team-a", "#team-b")
RED = small.NOTES["Ledger"].replace("rag: green", "rag: red")
WAITS = small.NOTES["Selling"].replace("written_in", 'depends_on:\n  - "[[Ledger]]"\nwritten_in')
DISPUTE = "disputed_by: Team A lead\ndisputed_on: 2026-10-03\ndispute: It is fine.\n"


def data(m) -> dict:
    return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', page.render(m), re.DOTALL).group(1))


def test_only_a_team_that_is_missing_or_cannot_be_reached_stops_a_first_conversation(tmp_path):
    nobody = findings.start(small.load(tmp_path / "a", Selling=small.without("Selling", "done_by")), "Selling")
    assert nobody.stops == ("nobody is named as doing this work",) and not nobody.clear
    silent = findings.start(small.load(tmp_path / "b", Team_A=small.without("Team A", "contact")), "Selling")
    assert silent.stops == ("Team A has no contact in the map",) and not silent.clear
    everything = small.without("Selling", "measured_by", "written_in", "confirmed_by", "confirmed_on")
    loose = findings.start(small.load(tmp_path / "c", Selling=everything, Team_A=small.without("Team A", "ai_tools")), "Selling")
    assert loose.clear and loose.stops == () and len(loose.agenda) == 4        # four open answers, and the talk can still start


def test_with_two_teams_one_that_can_be_reached_is_enough(tmp_path):
    both = small.swap("Selling", '  - "[[Team A]]"\n', '  - "[[Team A]]"\n  - "[[Team B]]"\n')
    check = findings.start(small.load(tmp_path / "a", Selling=both, Team_B=B.replace("contact: Team B lead\n", "")), "Selling")
    assert check.clear and check.agenda == ("Team B has no contact in the map",)
    neither = small.load(tmp_path / "b", Selling=both, Team_B=B.replace("contact: Team B lead\n", ""),
                         Team_A=small.without("Team A", "contact"))
    assert findings.start(neither, "Selling").stops == ("Team A has no contact in the map", "Team B has no contact in the map")


def test_a_red_it_depends_on_counts_only_with_the_teams_word_behind_it(tmp_path):
    def check(folder, ledger):
        return findings.start(small.load(tmp_path / folder, Selling=WAITS, Ledger=ledger), "Selling")

    assert check("a", small.NOTES["Ledger"]).before == () and check("a2", small.NOTES["Ledger"]).agenda == ()      # green and confirmed
    assert check("b", RED).before == ("it depends on Ledger, which is red",)                                        # the team says red
    argued = check("c", RED.replace(small.OK, "") + DISPUTE)
    assert argued.before == ("it depends on Ledger, which is red (disputed by the team)",) and argued.agenda == ()
    proposed = check("d", RED.replace(small.OK, ""))
    assert proposed.before == ()                                                # a red nobody confirmed is no fact about building
    assert proposed.agenda == ("it depends on Ledger, which the map says is red and no team has confirmed",)
    unsaid = check("e", small.NOTES["Ledger"].replace(small.OK, ""))
    assert unsaid.before == () and unsaid.agenda == ()                          # and a green nobody confirmed says nothing


def test_the_order_puts_work_that_can_start_first_and_the_fullest_list_last(tmp_path):
    m = small.load(tmp_path, Selling=small.without("Selling", "written_in"), Selling_2=small.without("Selling", "done_by"),
                   Selling_3=small.NOTES["Selling"],
                   Sold=small.swap("Sold", '  - "[[Selling]]"\n', '  - "[[Selling]]"\n  - "[[Selling 2]]"\n  - "[[Selling 3]]"\n'))
    assert [(s.work, s.clear) for s in findings.starts(m)] == [("Selling 3", True), ("Selling", True), ("Selling 2", False)]


def test_the_page_the_brief_and_the_command_show_the_three_lists_apart(tmp_path, capsys):
    notes = {"Selling": WAITS.replace(small.OK, ""), "Ledger": RED, "Team_A": small.swap("Team A", "ai_tools: [chat assistant]", "ai_tools: []")}
    m = small.load(tmp_path / "a", **notes)
    shown = data(m)
    start = shown["nodes"]["Selling"]["panel"]["start"]
    assert start == {"clear": True, "stops": [], "agenda": ["The team has not confirmed this description."],
                     "before": ["Team A has no approved AI tool.", "It depends on Ledger, which is red."]}
    assert shown["starts"] == [{"work": "Selling", "kpis": 1, **start}]
    said = brief.brief(m, "Selling")
    assert "## Can a first conversation start here\n\nYes. The map names a team and a way to reach it. That is all this says." in said
    assert "For the agenda, since the conversation should settle it.\n\n- The team has not confirmed this description." in said
    assert ("Before anyone builds, since the map already shows it.\n\n- Team A has no approved AI tool.\n"
            "- It depends on Ledger, which is red.") in said
    assert main(["--map", str(tmp_path / "a"), "start"]) == 0
    out = capsys.readouterr().out
    assert "a team to talk to   Selling  (1 of 1 numbers rest on it)" in out
    assert out.index("for the agenda") < out.index("the team has not confirmed") < out.index("before anyone builds") < out.index("no approved AI tool")
    stopped = small.load(tmp_path / "b", Team_A=small.without("Team A", "contact"))
    said = brief.brief(stopped, "Selling")
    assert "Not yet. The map names nobody who can be reached.\n\n- Team A has no contact in the map." in said
    assert "For the agenda" not in said and "Before anyone builds, since" not in said       # an empty list is not announced
    assert main(["--map", str(tmp_path / "b"), "start"]) == 0
    assert "nobody to talk to   Selling" in capsys.readouterr().out


def test_the_sentence_for_the_readme_counts_the_three_groups(tmp_path):
    whole = summary(small.load(tmp_path / "a"))
    assert ("For 1 of the 1 pieces of work the map names a team and a way to reach it, and a first conversation needs no more than "
            "that. For 1 of those 1 it shows nothing to settle and nothing in the way of building. This checks the map and permits "
            "nothing.") in whole
    stopped = summary(small.load(tmp_path / "b", Team_A=small.without("Team A", "contact")))
    assert "For 0 of the 1 pieces of work" in stopped and "For the other 1, nobody can be reached yet." in stopped
