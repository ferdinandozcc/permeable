"""A team's voice. A state the team has not confirmed is a proposal, a team can dispute a note, and a change undoes a confirmation."""
import json
import re

import pytest
import small

from permeable import brief, findings, model, page, walk

BARE = small.without("Selling", "confirmed_by", "confirmed_on")
DISPUTE = "disputed_by: Team A lead\ndisputed_on: 2026-10-03\ndispute: We sell by visit, not by call.\n"
SECOND = {"Second": small.NOTES["Sell-through"], "Sell_more": small.NOTES["Sell more"] + "  - \"[[Second]]\"\n"}


def data(m) -> dict:
    return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', page.render(m), re.DOTALL).group(1))


@pytest.mark.parametrize(("selling", "stands"), ids=lambda v: v if len(v) < 20 else "", argvalues=[
    (small.NOTES["Selling"], "confirmed"),
    (BARE, "unconfirmed"),
    (BARE + "asked_on: 2026-10-02\n", "asked"),
    (small.NOTES["Selling"] + "changed_on: 2026-10-03\n", "changed"),
    (small.NOTES["Selling"] + "changed_on: 2026-10-01\n", "confirmed"),       # changed and confirmed on the same day
    (small.NOTES["Selling"] + "changed_on: 2026-09-20\n", "confirmed"),       # changed, then confirmed
    (BARE + DISPUTE, "disputed"),
    (small.NOTES["Selling"] + DISPUTE, "disputed"),                           # confirmed on the 1st, disputed on the 3rd
    (small.NOTES["Selling"] + DISPUTE.replace("10-03", "09-20"), "confirmed"),  # disputed, then confirmed after
    (small.NOTES["Selling"] + DISPUTE.replace("10-03", "10-01"), "disputed"),   # the same day: the dispute stands
])
def test_where_a_note_stands_with_its_team(tmp_path, selling, stands):
    m = small.load(tmp_path, Selling=selling)
    assert m.problems == [] and m.standing("Selling") == stands
    assert m.confirmed("Selling") is (stands == "confirmed")
    assert data(m)["nodes"]["Selling"]["stands"] == stands and data(m)["nodes"]["Selling"]["ok"] is (stands == "confirmed")


def test_a_dispute_is_found_in_the_teams_own_words_and_a_whole_map_has_none(tmp_path):
    assert findings.disputed(small.load(tmp_path / "a")) == []
    settled = small.load(tmp_path / "s", Selling=small.NOTES["Selling"] + DISPUTE.replace("10-03", "09-20"))
    assert findings.every(settled) == []                                       # disputed, then confirmed after: nothing to find
    m = small.load(tmp_path / "b", Selling=BARE + DISPUTE)
    found = findings.every(m)
    assert [(f.kind, f.node) for f in found] == [("disputed", "Selling")]      # disputed, and so not listed as unconfirmed too
    assert found[0].text == "The Team A lead disputed Selling on 2026-10-03. They say this. We sell by visit, not by call."
    assert findings.counts(m)["disputed"] == 1 and findings.counts(m)["unconfirmed"] == 0
    said = brief.brief(m, "Selling")
    assert "Disputed by the Team A lead on 2026-10-03. They say this. We sell by visit, not by call." in said
    assert "Confirmed by" not in said.split("## What the map")[0]
    assert data(m)["nodes"]["Selling"]["panel"]["confirmed"].startswith("Disputed by the Team A lead")
    start = next(s for s in findings.starts(m) if s.work == "Selling")
    assert not start.clear and "the team disputes this description" in start.blockers


def test_a_note_changed_after_its_confirmation_reads_as_not_confirmed(tmp_path):
    m = small.load(tmp_path, Selling=small.NOTES["Selling"] + "changed_on: 2026-10-03\n")
    found = findings.every(m)
    assert [(f.kind, f.node) for f in found] == [("unconfirmed", "Selling")]
    assert found[0].text == "Selling was changed on 2026-10-03, after the Team A lead confirmed it on 2026-10-01."
    assert "then changed on 2026-10-03. The team has not confirmed the change." in brief.brief(m, "Selling")


def test_a_note_put_to_a_team_says_when(tmp_path):
    m = small.load(tmp_path, Selling=BARE + "asked_on: 2026-10-02\n")
    assert findings.every(m)[0].text == "Selling was put to the team on 2026-10-02. Nobody has confirmed it yet."
    assert "Put to the team on 2026-10-02." in brief.brief(m, "Selling")


def test_a_state_the_team_has_not_confirmed_is_shown_as_a_proposal(tmp_path):
    whole = small.load(tmp_path / "a")
    assert not whole.proposed("Selling") and whole.state("Selling") == "green"
    assert "proposal" not in brief.brief(whole, "Selling") and "proposed" not in walk.text(whole, "Sell-through")
    assert data(whole)["nodes"]["Selling"]["proposed"] is False
    m = small.load(tmp_path / "b", Selling=BARE)
    assert m.proposed("Selling") and m.state("Selling") == "green, proposed"
    assert re.search(r"Selling +green, proposed +Team A", walk.text(m, "Sell-through"))
    assert "That state is a proposal." in brief.brief(m, "Selling")
    assert data(m)["nodes"]["Selling"]["proposed"] is True and data(m)["nodes"]["Selling"]["rag"] == "green"
    assert "Green, as someone outside the team wrote it. On plan." in json.dumps(data(m)["nodes"]["Selling"]["panel"])
    assert "outside the team" not in json.dumps(data(whole)["nodes"]["Selling"]["panel"])
    stateless = small.load(tmp_path / "c", Selling=small.without("Selling", "rag", "status", "confirmed_by", "confirmed_on"))
    assert not stateless.proposed("Selling") and stateless.state("Selling") is None       # no state, so nothing is proposed
    assert not m.proposed("Sold")                                                          # a figure has no state


def test_a_red_nobody_confirmed_is_not_reported_as_a_fact(tmp_path):
    red = small.swap("Ledger", "rag: green", "rag: red")
    said = findings.every(small.load(tmp_path / "a", Ledger=red, **SECOND))
    assert [f.text for f in said if f.kind == "bottleneck"] == ["2 of 2 numbers rest on Ledger, and it is red."]
    bare = red.replace(small.OK, "")
    said = findings.every(small.load(tmp_path / "b", Ledger=bare, **SECOND))
    assert [f.text for f in said if f.kind == "bottleneck"] == [
        "2 of 2 numbers rest on Ledger, and it is red (not confirmed by the team)."]
    argued = bare + DISPUTE
    said = findings.every(small.load(tmp_path / "c", Ledger=argued, **SECOND))
    assert [f.text for f in said if f.kind == "bottleneck"] == ["2 of 2 numbers rest on Ledger, and it is red (disputed by the team)."]


def test_a_dispute_with_a_line_missing_or_a_day_to_come_is_not_a_dispute(tmp_path):
    lone = small.load(tmp_path / "a", Selling=BARE + "disputed_by: Team A lead\n")
    assert any("disputed_by, disputed_on and dispute go together" in p for p in lone.problems)
    assert lone.standing("Selling") == "unconfirmed" and "disputed_by" not in lone.notes["Selling"].props
    two = small.load(tmp_path / "two", Selling=BARE + "disputed_by: Team A lead\ndisputed_on: 2026-10-03\n")
    assert any("go together" in p for p in two.problems) and two.standing("Selling") == "unconfirmed"
    assert findings.disputed(two) == []
    late = small.load(tmp_path / "b", Selling=small.NOTES["Selling"] + DISPUTE.replace("2026-10-03", "2026-10-09"))
    assert any("disputed_on is 2026-10-09, after the day the map describes (2026-10-05)" in p for p in late.problems)
    assert late.standing("Selling") == "confirmed" and findings.disputed(late) == []
    for key in ("asked_on", "changed_on"):
        m = small.load(tmp_path / key, Selling=small.NOTES["Selling"] + f"{key}: 2026-10-09\n")
        assert any(f"{key} is 2026-10-09, after the day the map describes" in p for p in m.problems), key
        assert m.standing("Selling") == "confirmed" and key not in m.notes["Selling"].props


def test_what_a_map_is_for_is_said_on_the_page_and_in_every_brief(tmp_path):
    quiet = small.load(tmp_path / "a")
    assert data(quiet)["meta"]["purpose"] == "" and "What this map is for" not in brief.brief(quiet, "Selling")
    m = small.load(tmp_path / "b", About=small.NOTES["About"] + "purpose: Finding out, never judging.\n")
    assert m.problems == [] and data(m)["meta"]["purpose"] == "Finding out, never judging."
    assert "What this map is for. Finding out, never judging." in brief.brief(m, "Selling")
    wrong = small.load(tmp_path / "c", About=small.NOTES["About"] + "purpose: [one, two]\n")
    assert any("purpose must be text" in p for p in wrong.problems) and not wrong.fatal and "purpose" not in wrong.about


def test_the_example_has_one_dispute_and_says_what_each_note_was_told():
    m = model.load()
    # Written into the example on purpose: one dispute, one note changed after its confirmation, three put to a team.
    assert [f.node for f in findings.disputed(m)] == ["Van stock replenishment"]
    assert m.get("Van stock replenishment", "disputed_by") == "warehouse lead"
    stands = {name: m.standing(name) for name in m.notes if m.kind(name) not in ("link", "objective")}
    assert sorted(n for n, s in stands.items() if s == "changed") == ["Dispatch scheduling"]
    assert sorted(n for n, s in stands.items() if s == "asked") == ["Enterprise renewals", "Parts and Logistics"]
    assert sorted(n for n, s in stands.items() if s == "unconfirmed") == [
        "Closed-lost MRR in the CRM", "First-time fix as Support counts it", "Parts available on first visit",
        "Second machine offer", "Second machine offers sent", "Van stock sheet"]
    assert sorted(n for n in m.notes if m.proposed(n)) == ["Dispatch scheduling", "Parts and Logistics", "Second machine offer",
                                                           "Van stock replenishment", "Van stock sheet"]
    assert "It is no input to a decision about anyone's job." in m.about["purpose"]
