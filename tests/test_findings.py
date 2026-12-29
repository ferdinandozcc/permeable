"""Each rule that finds something fires on the fault and stays quiet without it."""
from permeable import brief, findings
from tests import small

TWO = {"Share_2": small.swap("Share", "[[Sold]]", "[[Calls]]"), "Calls": small.NOTES["Calls"] + "does_not_apply: [moved_by]\n",
       "Sell__through": small.swap("Sell-through", '  - "[[Share]]"\n', '  - "[[Share]]"\n  - "[[Share 2]]"\n')}
SECOND = {"Second": small.NOTES["Sell-through"], "Sell_more": small.NOTES["Sell more"] + "  - \"[[Second]]\"\n"}


def kinds(m):
    return [f.kind for f in findings.every(m)]


def test_a_whole_map_gives_nothing_to_find(tmp_path):
    m = small.load(tmp_path)
    assert m.gives("Share") == 75.0
    assert findings.every(m) == [] and all(c == 0 for c in findings.counts(m).values())
    assert all(s.clear for s in findings.starts(m))


def test_not_confirmed(tmp_path):
    m = small.load(tmp_path, Selling=small.without("Selling", "confirmed_by", "confirmed_on"))
    assert [(f.kind, f.node) for f in findings.every(m)] == [("unconfirmed", "Selling")]


def test_counted_more_than_one_way(tmp_path):
    m = small.load(tmp_path, **TWO)
    assert m.problems == [] and kinds(m) == ["two_ways"]
    text = findings.every(m)[0].text
    assert "counted 2 ways" in text and "Share gives 75.0 %" in text and "Share 2 gives 30.0 %" in text
    assert "They part in 1 place. One reads Sold where the other reads Calls." in text
    assert "The published value, 75.0 %, is the one Share gives." in text


def test_a_published_value_no_calculation_gives(tmp_path):
    m = small.load(tmp_path, Sell__through=small.swap("Sell-through", "reported: 75.0", "reported: 80.0"))
    assert kinds(m) == ["no_match"] and "published as 80.0 %" in findings.every(m)[0].text
    m = small.load(tmp_path / "b", Sell__through=small.swap("Sell-through", "reported: 75.0", "reported: 75.04"))
    assert kinds(m) == []                                              # the same number once written to one decimal
    m = small.load(tmp_path / "c", Sell__through=small.swap("Sell-through", "reported: 75.0", "reported: 75.4"))
    assert kinds(m) == ["no_match"]                                    # and a different one at the first decimal


def test_a_bottleneck_needs_two_numbers_and_a_reason(tmp_path):
    red = small.swap("Ledger", "rag: green", "rag: red")
    assert kinds(small.load(tmp_path / "a", Ledger=red)) == []          # one number rests on it
    assert kinds(small.load(tmp_path / "b", **SECOND)) == []            # two numbers, and it is healthy
    m = small.load(tmp_path / "c", Ledger=red, **SECOND)
    assert kinds(m) == ["bottleneck"] and findings.every(m)[0].text == "2 of 2 numbers rest on Ledger, and it is red."
    m = small.load(tmp_path / "d", Selling=small.without("Selling", "rag", "status"), **SECOND)
    assert [(f.kind, f.node) for f in findings.every(m)] == [("open", "Selling"), ("bottleneck", "Selling")]


def test_kept_by_hand(tmp_path):
    m = small.load(tmp_path, Ledger=small.swap("Ledger", "updated: nightly", "updated: by hand"))
    assert kinds(m) == ["by_hand"] and "1 of 1 numbers pass through it" in findings.every(m)[0].text
    m = small.load(tmp_path / "b", Report=small.swap("Report", "kind: document", "kind: sheet"))
    assert [(f.kind, f.node) for f in findings.every(m)] == [("by_hand", "Share")]


def test_out_of_date(tmp_path):
    m = small.load(tmp_path, Selling=small.swap("Selling", "as_of: 2026-10-01", "as_of: 2026-07-01"))
    assert kinds(m) == ["stale"] and "96 days before this map" in findings.every(m)[0].text
    m = small.load(tmp_path / "b", Selling=small.swap("Selling", "as_of: 2026-10-01", "as_of: 2026-08-21"))
    assert kinds(m) == []                                              # 45 days is the limit, not past it


def test_what_stands_in_the_way_of_building(tmp_path):
    cases = {
        "a": ({"Team_A": small.swap("Team A", "ai_tools: [chat assistant]", "ai_tools: []")}, "Team A has no approved AI tool"),
        "b": ({"Team_A": small.without("Team A", "ai_tools")}, "nobody has said which AI tools Team A may use"),
        "c": ({"Selling": small.without("Selling", "measured_by")}, "the work has no measure, so a change could not be seen"),
        "d": ({"Ledger": small.swap("Ledger", "reach: sql", "reach: export")}, "a program can read its measure only as an export from Ledger"),
        "e": ({"Selling": small.without("Selling", "written_in")}, "the work is not written down"),
        "f": ({"Selling": small.without("Selling", "confirmed_by", "confirmed_on")}, "the team has not confirmed this description"),
        "g": ({"Calls": small.without("Calls", "kept_in")}, "nobody has said where Calls is kept"),
    }
    for folder, (change, blocker) in cases.items():
        check = findings.start(small.load(tmp_path / folder, **change), "Selling")
        assert check.blockers == (blocker,) and not check.clear, folder


def test_who_a_number_depends_on(tmp_path):
    other = small.NOTES["Team A"].replace("Team A lead", "Team B lead")
    m = small.load(tmp_path, Team_B=other, Selling=small.swap("Selling", "[[Team A]]", "[[Team B]]"))
    assert findings.depends(m) == [("Sell-through", "Team A", ["Team B"])]


def test_a_brief_says_what_is_known_and_what_is_not(tmp_path):
    m = small.load(tmp_path, Ledger=small.without("Ledger", "access"))
    text = brief.brief(m, "Selling")
    assert "No model wrote this." in text and "Testco is a fictional company." in text
    assert "Contact the Team A lead in #team-a." in text
    assert "Nobody has said how to get access." in text
    assert "How does someone get access to it? This is about Ledger. Ask the Team A lead in #team-a." in text
    assert "This brief gives no access to anything." in text
    assert "- Guide, a document. https://testco.example/guide" in text
    assert "All 4 notes this brief draws on are confirmed by the team." in text
