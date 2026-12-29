"""The walk back from a number: what it asks, whom it asks, and how it is laid out."""
import pytest

from permeable import schema, walk
from tests import small


def test_the_walk_asks_eight_questions_and_every_ask_belongs_to_one():
    assert sorted(schema.QUESTIONS) == [1, 2, 3, 4, 5, 6, 7, 8]          # the README and the page both say eight
    assert len(schema.BANDS) == 7
    steps = {ask.step for asks in schema.ASKS.values() for ask in asks}
    assert steps == set(schema.QUESTIONS)                                # no question without a note that can answer it
    for kind, asks in schema.ASKS.items():
        for ask in asks:
            assert set(ask.keys) <= schema.keys(kind), (kind, ask.keys)


def test_a_whole_map_leaves_no_question_open(tmp_path):
    m = small.load(tmp_path)
    assert walk.opens(m) == []
    assert "Every question on this walk has an answer." in walk.text(m, "Sell-through")


@pytest.mark.parametrize("name, key, question", [
    ("Sell-through", "published_in", "Where is this value published?"),
    ("Sell-through", "counted_by", "How is it counted?"),
    ("Sell-through", "owned_by", "Who answers for this number?"),
    ("Share", "inputs", "Which figures go into this calculation?"),
    ("Share", "done_in", "Where is this calculation actually done?"),
    ("Share", "used_by", "Which team counts it this way?"),
    ("Sold", "kept_in", "Where does this data live?"),
    ("Sold", "owned_by", "Who owns this figure?"),
    ("Sold", "moved_by", "What work makes this figure bigger or smaller?"),
    ("Selling", "done_by", "Who does this work?"),
    ("Selling", "measured_by", "How is this work measured?"),
    ("Selling", "written_in", "Where is this work written down?"),
    ("Selling", "rag", "What is the situation there today?"),
    ("Ledger", "owned_by", "Who owns this data?"),
    ("Ledger", "access", "How does someone get access to it?"),
    ("Ledger", "updated", "How often is it updated?"),
    ("Team A", "channel", "Who is the contact and where do you reach them?"),
    ("Team A", "ai_tools", "Which AI tools may this team use?"),
    ("Team A", "skills", "What skills does this team have?"),
    ("Team A", "stack", "What does this team work with?"),
    ("Selling", "shows_after_days", "How long until a change in this work shows in the number?"),
    ("Selling", "costs", "What does this work cost the team that does it?"),
    ("Sell-through", "decided_by", "Who can change how this number is counted, or its target?"),
])
def test_removing_an_answer_opens_exactly_one_question(tmp_path, name, key, question):
    props = small.without(name, key)
    if name == "Share" and key == "inputs":
        props = small.without(name, key, "names").replace("sold / made * 100", "1 * 100") + "names: []\n"
    m = small.load(tmp_path, **{name.replace("-", "__").replace(" ", "_"): props})
    assert m.problems == []
    found = walk.opens(m)
    assert [(q.node, q.question) for q in found] == [(name, question)]
    assert key in found[0].keys and found[0].question in {a.question for a in schema.ASKS[m.kind(name)]}


def test_a_question_that_does_not_apply_is_not_asked(tmp_path):
    m = small.load(tmp_path)
    assert "moved_by" not in m.notes["Made"].props                      # a snapshot: no work moves it, and the note says so
    assert "moved_by" not in m.notes["Calls"].props                     # a measure of the work, not an input
    assert walk.opens(m) == []


def test_an_empty_list_answers_for_tools_and_not_for_a_link(tmp_path):
    m = small.load(tmp_path, Team_A=small.swap("Team A", "ai_tools: [chat assistant]", "ai_tools: []"))
    assert walk.opens(m) == []                                          # the team said it has none
    m = small.load(tmp_path / "b", Selling=small.without("Selling", "measured_by") + "measured_by: []\n")
    assert [q.keys for q in walk.opens(m)] == [("measured_by",)]        # no measure named is still a question


def test_who_can_answer(tmp_path):
    m = small.load(tmp_path)
    assert walk.whom(m, "Selling").text == "Ask the Team A lead in #team-a"
    m = small.load(tmp_path / "b", Sold=small.without("Sold", "owned_by"))
    assert walk.whom(m, "Sold").text == "Ask the Team A lead in #team-a"       # the team of the calculation above it
    m = small.load(tmp_path / "c", Team_A=small.without("Team A", "contact", "channel", "confirmed_by", "confirmed_on"))
    assert walk.whom(m, "Selling").text == "Ask the Chief of Tests"            # no contact, so the role it reports to
    m = small.load(tmp_path / "d", Team_A=small.without("Team A", "contact", "channel", "reports_to", "confirmed_by", "confirmed_on"))
    assert walk.whom(m, "Selling").text == "Nobody to ask yet"


def test_the_layers_of_a_walk(tmp_path):
    m = small.load(tmp_path, Selling=small.without("Selling", "measured_by"))
    ladder = walk.ladder(m, "Sell-through")
    assert [sorted(band) for band in ladder.bands[:4]] == [["Sell-through"], ["Share"], ["Made", "Sold"], ["Selling"]]
    assert ladder.bands[5] == ["Ledger"] and ladder.bands[6] == ["Team A"]
    assert list(ladder.stubs) == ["?Selling?measured_by"] and ladder.place["?Selling?measured_by"] == 4
    assert ("Sold", "Selling", "down") in ladder.edges and ("Selling", "?Selling?measured_by", "down") in ladder.edges
    assert walk.chain(ladder, "Selling") >= {"Sell-through", "Share", "Sold", "Selling", "Team A"}
    assert "Made" not in walk.chain(ladder, "Selling")
    xs = [ladder.xy[name][0] for band in ladder.bands for name in band]
    assert min(xs) >= walk.GUTTER and max(xs) + walk.CARD_W <= ladder.width


def test_which_numbers_rest_on_a_note(tmp_path):
    second = small.swap("Sell-through", "reported: 75.0", "reported: 75.0")
    m = small.load(tmp_path, Second=second, Sell_more=small.NOTES["Sell more"] + "  - \"[[Second]]\"\n")
    assert m.kpis == ["Sell-through", "Second"]
    assert walk.rests(m)["Ledger"] == ["Sell-through", "Second"] and walk.rests(m)["Guide"] == ["Sell-through", "Second"]
    assert walk.depth(m)["Share"] == 1 and walk.depth(m)["Ledger"] == 3
