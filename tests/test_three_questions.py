"""Three more questions: how long work takes to show, what it costs, and who can change a number."""
import json
import re

import pytest
import small

from permeable import brief, calc, findings, model, page, walk

TEAM_B = small.NOTES["Team A"].replace("Team A lead", "Team B lead").replace("#team-a", "#team-b")
SLOW = small.swap("Selling", "shows_after_days: 7", "shows_after_days: 90")
TWO_WORKS = {"Selling_2": SLOW, "Sold": small.swap("Sold", '  - "[[Selling]]"\n', '  - "[[Selling]]"\n  - "[[Selling 2]]"\n')}


def data(m) -> dict:
    return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', page.render(m), re.DOTALL).group(1))


@pytest.mark.parametrize(("days", "said"), [(0, "the same day"), (0.5, "the same day"), (1, "1 day"), (2, "2 days"), (13, "13 days"),
                                            (14, "about 2 weeks"), (45, "about 6 weeks"), (83, "about 12 weeks"),
                                            (84, "about 3 months"), (180, "about 6 months"), (365, "about 12 months")])
def test_days_are_said_as_a_person_would(days, said):
    assert calc.span(days) == said


def test_how_soon_a_number_can_move_comes_from_what_each_piece_of_work_says(tmp_path):
    one = small.load(tmp_path / "a")
    assert walk.lag(one, "Sell-through") == "The work behind it shows after 7 days."
    two = small.load(tmp_path / "b", **TWO_WORKS)
    assert two.problems == [] and walk.lag(two, "Sell-through") == "The work behind it shows after between 7 days and about 3 months."
    unsaid = small.load(tmp_path / "c", **{**TWO_WORKS, "Selling_2": small.without("Selling", "shows_after_days")})
    assert walk.lag(unsaid, "Sell-through") == "The work behind it shows after 7 days. 1 piece of work has not said."
    three = {**TWO_WORKS, "Selling_3": small.without("Selling", "shows_after_days"), "Selling_2": small.without("Selling", "shows_after_days"),
             "Sold": small.swap("Sold", '  - "[[Selling]]"\n', '  - "[[Selling]]"\n  - "[[Selling 2]]"\n  - "[[Selling 3]]"\n')}
    assert walk.lag(small.load(tmp_path / "g", **three), "Sell-through") == (
        "The work behind it shows after 7 days. 2 pieces of work have not said.")
    nobody = small.load(tmp_path / "d", Selling=small.without("Selling", "shows_after_days"))
    assert walk.lag(nobody, "Sell-through") == "Nobody has said how long the work behind it takes to show."
    closed = small.load(tmp_path / "e", Selling=small.without("Selling", "shows_after_days") + "does_not_apply: [shows_after_days]\n")
    assert walk.opens(closed) == [] and walk.lag(closed, "Sell-through") == "Nobody has said how long the work behind it takes to show."
    no_work = small.load(tmp_path / "f", Sold=small.without("Sold", "moved_by") + "does_not_apply: [moved_by]\n")
    assert walk.lag(no_work, "Sell-through") == ""
    assert "The work behind it shows after 7 days." in walk.text(one, "Sell-through")
    assert "The work behind it" not in walk.text(no_work, "Sell-through")
    assert ["How soon it can move", "The work behind it shows after 7 days."] in data(one)["nodes"]["Sell-through"]["panel"]["facts"]
    assert "The work behind it shows after 7 days." in brief.brief(one, "Sell-through")


def test_a_piece_of_work_says_how_long_and_what_it_costs(tmp_path):
    m = small.load(tmp_path / "a")
    said = brief.brief(m, "Selling")
    assert "A change here shows in the number after 7 days." in said and "What it costs the team. A call a day." in said
    panel = json.dumps(data(m)["nodes"]["Selling"]["panel"])
    assert '"7 days."' in panel and "A call a day." in panel
    bare = small.load(tmp_path / "b", Selling=small.without("Selling", "shows_after_days", "costs"))
    assert "A change here shows" not in brief.brief(bare, "Selling") and "What it costs" not in brief.brief(bare, "Selling")
    assert [q.keys for q in walk.opens(bare)] == [("shows_after_days",), ("costs",)]


@pytest.mark.parametrize(("line", "problem"), [("shows_after_days: -3", "shows_after_days cannot be less than 0"),
                                              ("shows_after_days: soon", "shows_after_days must be a number")])
def test_a_wait_that_is_not_a_number_of_days_is_an_open_question_again(tmp_path, line, problem):
    m = small.load(tmp_path, Selling=small.swap("Selling", "shows_after_days: 7", line))
    assert any(problem in p for p in m.problems) and "shows_after_days" not in m.notes["Selling"].props
    assert [(q.node, q.keys) for q in walk.opens(m)] == [("Selling", ("shows_after_days",))]
    assert walk.lag(m, "Sell-through") == "Nobody has said how long the work behind it takes to show."


def test_a_number_answered_for_by_one_team_and_decided_by_another_is_found(tmp_path):
    same = small.load(tmp_path / "a", Team_B=TEAM_B)
    assert findings.not_theirs(same) == [] and findings.every(same) == []
    assert "answered for by Team A, decided by Team A" in walk.text(same, "Sell-through")
    other = small.load(tmp_path / "b", Team_B=TEAM_B, Sell__through=small.swap("Sell-through", 'decided_by: "[[Team A]]"',
                                                                                'decided_by: "[[Team B]]"'))
    assert other.problems == []
    assert [(f.kind, f.node, f.text) for f in findings.every(other)] == [
        ("not_theirs", "Sell-through", "Team A answers for Sell-through. Team B decides how it is counted and its target.")]
    assert "answered for by Team A, decided by Team B" in walk.text(other, "Sell-through")
    assert "It is decided by Team B" in brief.brief(other, "Sell-through")
    unsaid = small.load(tmp_path / "c", Sell__through=small.without("Sell-through", "decided_by"))
    assert findings.not_theirs(unsaid) == [] and "decided by" not in walk.text(unsaid, "Sell-through")
    unowned = small.load(tmp_path / "d", Team_B=TEAM_B, Sell__through=small.without("Sell-through", "owned_by").replace("Team A", "Team B"))
    assert findings.not_theirs(unowned) == []
    wrong = small.load(tmp_path / "e", Sell__through=small.swap("Sell-through", 'decided_by: "[[Team A]]"', 'decided_by: "[[Ledger]]"'))
    assert any("decided_by points at [[Ledger]], which is a data and must be a team" in p for p in wrong.problems)
    assert findings.not_theirs(wrong) == [] and ("Sell-through", ("decided_by",)) in [(q.node, q.keys) for q in walk.opens(wrong)]


def test_what_the_example_says_to_the_three_questions():
    m = model.load()
    new = {"shows_after_days", "costs", "decided_by"}
    # Left open on purpose when the answers were written: the note from memory, two notes their team never confirmed, and the
    # number that two teams count two ways.
    assert sorted((q.node, q.keys[0]) for q in walk.opens(m) if set(q.keys) & new) == [
        ("Enterprise renewals", "costs"), ("Enterprise renewals", "shows_after_days"), ("First-time fix rate", "decided_by"),
        ("Second machine offer", "costs"), ("Van stock replenishment", "costs")]
    assert [f.node for f in findings.not_theirs(m)] == ["Net revenue retention"]
    # Worked out by hand from the twelve notes in map/Work: the quickest and the slowest piece of work behind each number.
    assert walk.lag(m, "Net revenue retention") == ("The work behind it shows after between 1 day and about 6 months. "
                                                   "1 piece of work has not said.")
    assert walk.lag(m, "Monthly logo churn") == ("The work behind it shows after between 1 day and about 6 months. "
                                                "1 piece of work has not said.")
    assert walk.lag(m, "First-time fix rate") == "The work behind it shows after between 7 days and about 6 months."
    assert walk.lag(m, "Repairs within 24 hours") == "The work behind it shows after between 1 day and 7 days."
