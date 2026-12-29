"""Two questions under the eight, and one optional line: how long work takes to show, who can change a number, what it costs."""
import json
import re

import pytest
import small

from permeable import brief, calc, findings, model, page, walk

TEAM_B = small.NOTES["Team A"].replace("Team A lead", "Team B lead").replace("#team-a", "#team-b")
SLOW = small.swap("Selling", "shows_after_days: 7", "shows_after_days: 90")
TWO_WORKS = {"Selling_2": SLOW, "Sold": small.swap("Sold", '  - "[[Selling]]"\n', '  - "[[Selling]]"\n  - "[[Selling 2]]"\n')}
NOT_ADDED = " The map does not add these up, and one piece of work can wait on another."


def data(m) -> dict:
    return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', page.render(m), re.DOTALL).group(1))


@pytest.mark.parametrize(("days", "said"), [(0, "less than a day"), (0.4, "less than a day"), (1, "1 day"), (2, "2 days"), (13, "13 days"),
                                            (13.6, "about 2 weeks"), (14, "about 2 weeks"), (45, "about 6 weeks"), (59, "about 8 weeks"),
                                            (60, "about 2 months"), (84, "about 3 months"), (90, "about 3 months"),
                                            (180, "about 6 months"), (400, "about 13 months")])
def test_days_are_said_as_a_person_would(days, said):
    assert calc.span(days) == said


@pytest.mark.parametrize("days", [-1, -0.5, float("inf"), float("nan")])
def test_a_time_that_is_no_number_of_days_is_not_put_into_words(days):
    with pytest.raises(ValueError, match="a number of days from 0 up"):
        calc.span(days)


def test_what_the_work_behind_a_number_says_is_repeated_and_never_added_up(tmp_path):
    one = small.load(tmp_path / "a")
    assert walk.lag(one, "Sell-through") == "The one piece of work behind it that gave a time says it shows after 7 days."
    two = small.load(tmp_path / "b", **TWO_WORKS)
    assert two.problems == [] and walk.lag(two, "Sell-through") == (
        "Of the work behind it, the quickest piece says it shows after 7 days and the slowest after about 3 months." + NOT_ADDED)
    alike = small.load(tmp_path / "alike", **{**TWO_WORKS, "Selling_2": small.NOTES["Selling"]})
    assert walk.lag(alike, "Sell-through") == "Each piece of work behind it that gave a time says it shows after 7 days."
    close = small.load(tmp_path / "close", **{**TWO_WORKS, "Selling_2": small.swap("Selling", "shows_after_days: 7", "shows_after_days: 100"),
                                             "Selling": SLOW})
    assert "the quickest piece says it shows after about 3 months and the slowest after about 3 months" in walk.lag(close, "Sell-through")
    unsaid = small.load(tmp_path / "c", **{**TWO_WORKS, "Selling_2": small.without("Selling", "shows_after_days")})
    assert walk.lag(unsaid, "Sell-through") == ("The one piece of work behind it that gave a time says it shows after 7 days. "
                                                "1 piece of work has not said.")
    three = {**TWO_WORKS, "Selling_3": small.without("Selling", "shows_after_days"), "Selling_2": small.without("Selling", "shows_after_days"),
             "Sold": small.swap("Sold", '  - "[[Selling]]"\n', '  - "[[Selling]]"\n  - "[[Selling 2]]"\n  - "[[Selling 3]]"\n')}
    assert walk.lag(small.load(tmp_path / "g", **three), "Sell-through").endswith("7 days. 2 pieces of work have not said.")
    nobody = small.load(tmp_path / "d", Selling=small.without("Selling", "shows_after_days"))
    assert walk.lag(nobody, "Sell-through") == "Nobody has said how long the work behind it takes to show."
    no_work = small.load(tmp_path / "f", Sold=small.without("Sold", "moved_by") + "does_not_apply: [moved_by]\n")
    assert walk.lag(no_work, "Sell-through") == "" and "work behind it" not in walk.text(no_work, "Sell-through")
    assert "The one piece of work behind it that gave a time says it shows after 7 days." in walk.text(one, "Sell-through")
    assert ["What the work behind it says", walk.lag(one, "Sell-through")] in data(one)["nodes"]["Sell-through"]["panel"]["facts"]
    assert walk.lag(one, "Sell-through") in brief.brief(one, "Sell-through")


def test_work_that_says_the_question_does_not_apply_is_not_counted_as_silent(tmp_path):
    aside = small.without("Selling", "shows_after_days") + "does_not_apply: [shows_after_days]\n"
    only = small.load(tmp_path / "a", Selling=aside)
    assert walk.opens(only) == [] and walk.lag(only, "Sell-through") == ""
    both = small.load(tmp_path / "b", **{**TWO_WORKS, "Selling_2": aside})
    assert walk.lag(both, "Sell-through") == "The one piece of work behind it that gave a time says it shows after 7 days."


def test_work_a_piece_of_work_waits_on_is_behind_the_number_too(tmp_path):
    waits = small.NOTES["Selling"].replace(small.OK, "") + 'depends_on:\n  - "[[Selling 2]]"\n' + small.OK
    m = small.load(tmp_path, Selling=waits, Selling_2=small.swap("Selling", "shows_after_days: 7", "shows_after_days: 200"))
    assert m.problems == [] and "Selling 2" in walk.behind(m, "Sell-through")
    assert "the slowest after about 7 months" in walk.lag(m, "Sell-through") and NOT_ADDED in walk.lag(m, "Sell-through")


def test_a_measure_of_the_work_does_not_bring_another_numbers_work_behind_this_one(tmp_path):
    # Selling moves Sold, which is behind Sell-through. Selling is measured by a second number, Second, which has its own
    # work, Other selling. That work is behind Second and not behind Sell-through.
    other = small.swap("Selling", "shows_after_days: 7", "shows_after_days: 300")
    m = small.load(tmp_path,
                   Second=small.NOTES["Sell-through"].replace("[[Share]]", "[[Share 2]]"),
                   Share_2=small.swap("Share", "[[Sold]]", "[[Sold 2]]"),
                   Sold_2=small.swap("Sold", "[[Selling]]", "[[Other selling]]"),
                   Other_selling=other,
                   Selling=small.swap("Selling", '  - "[[Calls]]"', '  - "[[Calls]]"\n  - "[[Second]]"'))
    assert m.problems == []
    assert "Other selling" in walk.reach(m, "Sell-through") and "Other selling" not in walk.behind(m, "Sell-through")
    assert walk.lag(m, "Sell-through") == "The one piece of work behind it that gave a time says it shows after 7 days."
    assert "Sell-through" not in walk.rests(m)["Other selling"] and walk.rests(m)["Other selling"] == ["Second"]
    assert "Second" in walk.behind(m, "Sell-through")                       # the measure itself is on the walk, as far as that
    assert walk.rests(m)["Team A"] == ["Sell-through", "Second"]            # and so is every team beside what is behind a number


def test_a_piece_of_work_says_how_long_and_may_say_what_it_costs(tmp_path):
    m = small.load(tmp_path / "a")
    said = brief.brief(m, "Selling")
    assert "The team says a change here takes 7 days to show in the figures it moves." in said
    assert "What it costs, in the team's words, compared with nothing. A call a day." in said
    panel = json.dumps(data(m)["nodes"]["Selling"]["panel"])
    assert '"7 days."' in panel and '["What it costs, in the team\'s words", "A call a day."]' in panel
    bare = small.load(tmp_path / "b", Selling=small.without("Selling", "shows_after_days", "costs"))
    assert "takes" not in brief.brief(bare, "Selling").split("## The numbers")[0] and "What it costs" not in brief.brief(bare, "Selling")
    assert [q.keys for q in walk.opens(bare)] == [("shows_after_days",)]          # what it costs is no question of the walk
    assert bare.problems == []


@pytest.mark.parametrize(("line", "problem"), [("shows_after_days: -3", "must be a whole number of days, 0 or more"),
                                              ("shows_after_days: 7.5", "must be a whole number of days, 0 or more"),
                                              ("shows_after_days: soon", "shows_after_days must be a number"),
                                              ("shows_after_days: .nan", "shows_after_days must be a number"),
                                              ("shows_after_days: 1e999", "shows_after_days must be a number")])
def test_a_wait_that_is_not_a_number_of_days_is_an_open_question_again(tmp_path, line, problem):
    m = small.load(tmp_path, Selling=small.swap("Selling", "shows_after_days: 7", line))
    assert any(problem in p for p in m.problems) and "shows_after_days" not in m.notes["Selling"].props
    assert [(q.node, q.keys) for q in walk.opens(m)] == [("Selling", ("shows_after_days",))]
    assert walk.lag(m, "Sell-through") == ("No time the work behind it takes to show could be read. "
                                           "1 piece of work wrote a time that could not be read.")


def test_who_decides_a_number_is_a_fact_on_the_walk_and_not_a_finding(tmp_path):
    same = small.load(tmp_path / "a", Team_B=TEAM_B)
    assert findings.every(same) == [] and "answered for by Team A, decided by Team A" in walk.text(same, "Sell-through")
    other = small.load(tmp_path / "b", Team_B=TEAM_B, Sell__through=small.swap("Sell-through", 'decided_by: "[[Team A]]"',
                                                                                'decided_by: "[[Team B]]"'))
    assert other.problems == [] and findings.every(other) == [] and "not_theirs" not in findings.KINDS
    assert "answered for by Team A, decided by Team B" in walk.text(other, "Sell-through")
    assert "It is decided by Team B" in brief.brief(other, "Sell-through")
    assert findings.depends(other) == [("Sell-through", "Team A", ["Team B"])]     # the team that decides is one it depends on
    unsaid = small.load(tmp_path / "c", Sell__through=small.without("Sell-through", "decided_by"))
    assert "decided by" not in walk.text(unsaid, "Sell-through") and ("Sell-through", ("decided_by",)) in [(q.node, q.keys) for q in walk.opens(unsaid)]
    wrong = small.load(tmp_path / "e", Sell__through=small.swap("Sell-through", 'decided_by: "[[Team A]]"', 'decided_by: "[[Ledger]]"'))
    assert any("decided_by points at [[Ledger]], which is a data and must be a team" in p for p in wrong.problems)
    assert ("Sell-through", ("decided_by",)) in [(q.node, q.keys) for q in walk.opens(wrong)]


def test_one_half_set_aside_does_not_close_the_other_half_of_a_question(tmp_path):
    m = small.load(tmp_path / "a", Team_A=small.without("Team A", "contact", "channel") + "does_not_apply: [channel]\n")
    assert [(q.node, q.keys) for q in walk.opens(m)] == [("Team A", ("contact", "channel"))]
    assert "Does not apply here." not in json.dumps(data(m)["nodes"]["Team A"]["panel"])
    done = small.load(tmp_path / "b", Team_A=small.without("Team A", "channel") + "does_not_apply: [channel]\n")
    assert walk.opens(done) == [] and done.problems == []
    both = small.load(tmp_path / "c", Team_A=small.without("Team A", "contact", "channel") + "does_not_apply: [contact, channel]\n")
    assert walk.opens(both) == [] and "Does not apply here." in json.dumps(data(both)["nodes"]["Team A"]["panel"])


def test_what_the_example_says_to_the_two_questions():
    m = model.load()
    new = {"shows_after_days", "decided_by"}
    # Left open on purpose when the answers were written: the note from memory, and the number that two teams count two ways.
    assert sorted((q.node, q.keys[0]) for q in walk.opens(m) if set(q.keys) & new) == [
        ("Enterprise renewals", "shows_after_days"), ("First-time fix rate", "decided_by")]
    assert m.one("Net revenue retention", "owned_by") == "Customer Success" and m.one("Net revenue retention", "decided_by") == "Finance Ops"
    assert sum(1 for name in m.of("work") if m.get(name, "costs")) == 9          # optional, and three teams gave none
    # Worked out by hand from the notes in map/Work, for the work behind each number and no other.
    quickest_slowest = {"Net revenue retention": ("1 day", "about 3 months", " 1 piece of work has not said."),
                        "Monthly logo churn": ("1 day", "about 3 months", " 1 piece of work has not said."),
                        "First-time fix rate": ("7 days", "about 6 months", ""),
                        "Repairs within 24 hours": ("1 day", "7 days", "")}
    for kpi, (quick, slow, unsaid) in quickest_slowest.items():
        assert walk.lag(m, kpi) == (f"Of the work behind it, the quickest piece says it shows after {quick} and the slowest after "
                                    f"{slow}." + NOT_ADDED + unsaid), kpi
