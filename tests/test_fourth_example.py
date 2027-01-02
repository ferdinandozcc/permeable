"""The fourth example, Quenmoor, in examples/quenmoor: a map of what an agent may do and which team approves it.

It needed no change to the schema or to the walk. A piece of work is one thing an agent may do, the team that does it
is the team that runs the agent, and the team that decides is the team that approves that kind of action. Nothing of
the repository that runs agents is installed or read here.
"""
import json
import re

from permeable import __main__ as cli
from permeable import model, schema, walk

ROOT = model.ROOT / "examples" / "quenmoor"
Q = model.load(ROOT)
M = model.load(model.MAP)
NOBODY = ["Agent changes a forecast figure", "Agent emails a note to a client", "Agent reads customer records"]
README = (model.ROOT / "README.md").read_text(encoding="utf-8")


def test_the_fourth_example_is_read_whole_and_is_fictional_and_says_so():
    assert not Q.problems and not Q.fatal and len(Q.notes) == 24
    assert Q.about["fictional"] is True and "fictional company" in Q.about["text"] and Q.about["company"] == "Quenmoor"
    for name in Q.of("link"):
        assert Q.get(name, "url").startswith("https://quenmoor.example/"), name
    for path in ROOT.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://(?!quenmoor\.example/)", text), path
        assert "@" not in text, path
    assert "> Quenmoor is a fictional company." in README and "examples/quenmoor" in README


def test_every_piece_of_work_is_an_action_of_an_agent_run_by_one_team_that_says_which_agent_it_runs():
    work = Q.of("work")
    assert len(work) == 8 and all(name.startswith("Agent ") for name in work)
    runs = {name for name in Q.of("team") if Q.get(name, "ai_tools")}
    for name in work:
        by = Q.links(name, "done_by")
        assert len(by) == 1 and by[0] in runs, f"{name}: the team that does it is the one team that runs the agent"
    assert len(runs) == 5 and sorted(set(Q.of("team")) - runs) == ["Data Protection"]
    assert "ai_tools" in Q.get("Data Protection", "does_not_apply"), "it runs no agent, and the note says so"


def test_three_of_the_eight_actions_name_nobody_who_approves_them_and_one_is_approved_by_another_team():
    assert Q.about["asks_who_decides"] is True
    asked = sorted(o.node for o in walk.opens(Q) if o.keys == ("decided_by",) and Q.kind(o.node) == "work")
    assert asked == NOBODY
    other = {name: (Q.links(name, "done_by"), Q.one(name, "decided_by")) for name in Q.of("work")
             if Q.one(name, "decided_by") and Q.one(name, "decided_by") not in Q.links(name, "done_by")}
    assert other == {"Agent sends a refund": (["Customer Support"], "Finance")}
    block = README.split("<!-- found-quenmoor:start -->")[1].split("<!-- found-quenmoor:end -->")[0]
    assert "| Nobody decides | 3 |" in block and "Of the 8 pieces of work, 3 name nobody who decides" in block
    assert "Finance for Agent sends a refund" in block


def test_a_missing_approver_is_never_a_rule_that_no_approval_is_needed_and_the_map_says_the_gaps_were_set():
    """The walk cannot tell an action that needs no approval from one whose approver is missing. So this example lists
    only actions that need one, and says so where a reader starts, in the map and in the README."""
    first = (ROOT / "About this map.md").read_text(encoding="utf-8")
    for text in (first, README):
        assert "a missing name is a missing answer and never a rule" in text
        assert "The gaps were set on purpose to show what the walk finds" in text
    assert "Three of the eight actions name nobody who approves them" in first and "is not one" in first
    assert "They belong in the code that runs the agent" in README and "no real team has walked this map" in README
    assert "no team has confirmed anything, so it shows who is named and not who agreed" in README
    assert "two agents in one team" in README and "two agents in one team" in first
    for name in NOBODY:
        assert "nobody who approves" in Q.notes[name].body, name


def test_nobody_owns_the_customer_records_two_actions_depend_on_and_the_data_protection_team_decides_nothing():
    needs = sorted(name for name in Q.of("work") if "Customer records" in Q.links(name, "depends_on"))
    assert needs == ["Agent opens a ticket that holds customer data", "Agent reads customer records"]
    assert [o.question for o in walk.opens(Q) if o.node == "Customer records" and o.keys == ("owned_by",)] == ["Who owns this data?"]
    assert not [name for name in Q.notes if "Data Protection" in [*Q.links(name, "decided_by"), *Q.links(name, "owned_by"), *Q.links(name, "done_by")]]


def test_no_team_has_confirmed_anything_or_said_what_state_its_work_is_in_and_no_figure_has_a_value():
    for name, note in Q.notes.items():
        assert not {"confirmed_by", "confirmed_on", "disputed_by", "drafted_from", "rag", "status", "value", "reported", "baseline"} & set(note.props), name
        assert Q.standing(name) == "unconfirmed", name
    for path in ROOT.rglob("*.md"):
        assert "confirmed_" not in path.read_text(encoding="utf-8"), path


def test_it_needed_no_new_kind_of_note_and_no_new_question():
    """The example is a use of the map as it was. If it ever needs a key the schema lacks, this fails before anything is added quietly."""
    for name, note in Q.notes.items():
        assert set(note.props) <= schema.keys(Q.kind(name)), name
    assert set(schema.WORDS) == {"objective", "kpi", "calculation", "figure", "work", "data", "team", "link"}
    assert [ask.question for _, ask in schema.ASKS_IF["work"]] == ["Who decides about this work?"]


def test_the_readme_points_to_it_before_the_first_example_and_counts_what_the_map_holds():
    lead = README.split("## Who it is for")[0]
    assert "One use that fits today is deciding what an agent may do." in lead and "it enforces nothing" in lead and "(#a-fourth-example-on-what-an-agent-may-do-and-who-approves-it)" in lead
    assert "## A fourth example, on what an agent may do and who approves it" in README
    assert "Eight actions of five agents" in lead and len(Q.of("work")) == 8 and len({t for n in Q.of("team") for t in Q.get(n, "ai_tools") or []}) == 5
    top = README.split("A number is permeable when")[0]
    assert "Quenmoor" not in top and "agent" not in top.lower(), "what a reader sees first is what it was"


def test_its_page_is_built_and_every_page_offers_it():
    html = cli.built(M)[cli.DOCS / "quenmoor" / "index.html"]
    data = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.DOTALL).group(1))
    assert data["meta"]["company"] == "Quenmoor" and data["meta"]["fictional"] is True and data["meta"]["notes"] == 24
    assert [(e["company"], e["here"]) for e in data["meta"]["examples"]] == [("Ombrel", False), ("Peldry", False), ("Quenmoor", True), ("Tavrine", False)]
    assert '<meta property="og:url" content="https://ferdinandozcc.github.io/permeable/quenmoor/">' in html
    assert (cli.DOCS / "quenmoor" / "index.html").read_text(encoding="utf-8") == html


def test_the_number_counts_what_a_person_had_to_put_right_and_says_what_that_is_for_an_action_that_cannot_be_taken_back():
    """Three of the actions cannot be reversed: a sent email, a paid refund, a read record. The figure they move has to mean something for them."""
    assert sorted(Q.links("Agent actions put right by a person", "moved_by")) == sorted(Q.of("work"))
    said = Q.notes["Put right over done"].body
    assert all(text in said for text in ("Where it cannot", "an email already sent", "a refund already paid", "a record already read"))
    assert "cannot be recalled" in Q.notes["Agent emails a note to a client"].body and "hard to take back" in Q.notes["Agent sends a refund"].body
    assert "approves a refund" in Q.notes["Finance"].body
