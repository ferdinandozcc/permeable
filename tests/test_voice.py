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
    (small.NOTES["Selling"] + "changed_on: 2026-10-01\n", "changed"),         # the same day: the change stands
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
    assert found[0].text == "Selling. Disputed by the Team A lead on 2026-10-03. They say this. We sell by visit, not by call."
    assert findings.counts(m)["disputed"] == 1 and findings.counts(m)["unconfirmed"] == 0
    said = brief.brief(m, "Selling")
    assert "Disputed by the Team A lead on 2026-10-03. They say this. We sell by visit, not by call." in said
    assert "Confirmed by" not in said.split("## What the map")[0]
    assert data(m)["nodes"]["Selling"]["panel"]["confirmed"].startswith("Disputed by the Team A lead")
    start = next(s for s in findings.starts(m) if s.work == "Selling")
    assert start.clear and start.agenda == ("the team disputes this description",)      # a dispute is where the talk begins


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
    assert "Green, as written before the team confirmed it. On plan." in json.dumps(data(m)["nodes"]["Selling"]["panel"])
    assert "before the team confirmed" not in json.dumps(data(whole)["nodes"]["Selling"]["panel"])
    stateless = small.load(tmp_path / "c", Selling=small.without("Selling", "rag", "status", "confirmed_by", "confirmed_on"))
    assert not stateless.proposed("Selling") and stateless.state("Selling") is None       # no state, so nothing is proposed
    assert not m.proposed("Sold")                                                          # a figure has no state


def test_a_red_nobody_confirmed_is_not_reported_as_a_fact(tmp_path):
    red = small.swap("Ledger", "rag: green", "rag: red")
    said = findings.every(small.load(tmp_path / "a", Ledger=red, **SECOND))
    assert [f.text for f in said if f.kind == "bottleneck"] == ["2 of 2 numbers rest on Ledger, and it is red."]
    bare = red.replace(small.OK, "")
    said = findings.every(small.load(tmp_path / "b", Ledger=bare, **SECOND))
    assert [f.text for f in said if f.kind == "bottleneck"] == []            # it makes no possible bottleneck at all
    assert [f.text for f in said if f.kind == "proposed"] == [
        "2 of 2 numbers rest on Ledger. The map says it is red. Nobody on its team has confirmed that."]
    argued = bare + DISPUTE
    said = findings.every(small.load(tmp_path / "c", Ledger=argued, **SECOND))
    assert [f.text for f in said if f.kind == "bottleneck"] == ["2 of 2 numbers rest on Ledger, and it is red (disputed by the team)."]


@pytest.mark.parametrize(("lines", "problem", "shown"), [
    ("disputed_by: Team A lead\n", "go together", "Disputed by the Team A lead. Part of the dispute could not be read or was not written"),
    ("disputed_by: Team A lead\ndisputed_on: 2026-10-03\n", "go together", "Disputed by the Team A lead on 2026-10-03. Part of"),
    ("dispute: We sell by visit.\n", "go together", "Disputed. Part of the dispute could not be read or was not written"),
    (DISPUTE.replace("2026-10-03", "2026-10-3"), "disputed_on must be a date", "Disputed by the Team A lead. Part of"),
    (DISPUTE.replace("2026-10-03", "2026-10-09"), "disputed_on is 2026-10-09, after the day the map describes", "on 2026-10-09. They say this."),
    (DISPUTE.replace("dispute: We sell by visit, not by call.", "dispute: [not, text]"), "dispute must be text", "Part of the dispute"),
    (DISPUTE.replace("disputed_by: Team A lead", "disputed_by: lead@testco.example"), "must not hold an address", "Disputed on 2026-10-03."),
])
def test_an_objection_is_never_erased_by_a_mistake_in_how_it_was_written(tmp_path, lines, problem, shown):
    for count, selling in enumerate((BARE + lines, small.NOTES["Selling"] + lines)):       # never confirmed, and confirmed before
        m = small.load(tmp_path / str(count), Selling=selling)
        assert any(problem in p for p in m.problems), m.problems
        assert m.standing("Selling") == "disputed" and not m.confirmed("Selling")
        assert shown in m.said("Selling") and [f.node for f in findings.disputed(m)] == ["Selling"]
        assert "testco.example" not in m.said("Selling")


def test_a_change_with_a_day_that_cannot_be_read_or_is_still_to_come_undoes_the_confirmation(tmp_path):
    for count, line in enumerate(("changed_on: last week", "changed_on: 2026-10-09", "changed_on: 2026-13-01")):
        m = small.load(tmp_path / str(count), Selling=small.NOTES["Selling"] + line + "\n")
        assert m.problems and m.standing("Selling") == "changed" and "The team has not confirmed the change." in m.said("Selling")
    asked = small.load(tmp_path / "asked", Selling=small.NOTES["Selling"] + "asked_on: 2026-10-09\n")
    assert asked.standing("Selling") == "confirmed" and "asked_on" not in asked.notes["Selling"].props      # this one only words a sentence


def test_a_confirmation_that_cannot_be_read_says_so(tmp_path):
    m = small.load(tmp_path, Selling=small.swap("Selling", "confirmed_on: 2026-10-01", "confirmed_on: 2026-10-09"))
    assert m.standing("Selling") == "unconfirmed"
    assert m.said("Selling") == "A confirmation was written in this note and could not be read, so the note counts as not confirmed."


def test_a_change_after_a_dispute_and_a_same_day_confirmation_are_both_said(tmp_path):
    changed = small.load(tmp_path / "a", Selling=small.NOTES["Selling"] + DISPUTE + "changed_on: 2026-10-04\n")
    assert changed.standing("Selling") == "disputed" and "The note was changed on 2026-10-04, after the dispute." in changed.said("Selling")
    before = small.load(tmp_path / "b", Selling=small.NOTES["Selling"] + DISPUTE + "changed_on: 2026-10-03\n")
    assert "after the dispute" not in before.said("Selling")
    same = small.load(tmp_path / "c", Selling=small.NOTES["Selling"] + DISPUTE.replace("10-03", "10-01"))
    assert "A confirmation carries the same day, and the dispute stands." in same.said("Selling")
    later = small.load(tmp_path / "d", Selling=small.NOTES["Selling"].replace("confirmed_on: 2026-10-01", "confirmed_on: 2026-10-05")
                       + DISPUTE + "changed_on: 2026-10-04\n")
    assert later.standing("Selling") == "confirmed"                              # disputed, changed, then confirmed: the last word is theirs


def test_a_dispute_can_say_what_it_is_about_and_only_so_much_of_it_is_shown(tmp_path):
    m = small.load(tmp_path / "a", Selling=BARE + DISPUTE + "dispute_about: [rag, status]\n")
    assert m.problems == [] and "It is about rag and status. They say this." in m.said("Selling")
    wrong = small.load(tmp_path / "b", Selling=BARE + DISPUTE + "dispute_about: [colour]\n")
    assert any("dispute_about names colour" in p for p in wrong.problems) and wrong.standing("Selling") == "disputed"
    long = small.load(tmp_path / "c", Selling=BARE + DISPUTE.replace("We sell by visit, not by call.", "word " * 120))
    assert any("longer than 400 characters" in p for p in long.problems) and long.standing("Selling") == "disputed"
    assert long.said("Selling").endswith("word [cut here]") and len(long.said("Selling")) < 500


def test_a_dispute_on_a_link_or_an_objective_is_shown_too(tmp_path):
    m = small.load(tmp_path, Sell_more=small.NOTES["Sell more"] + DISPUTE)
    assert m.problems == [] and [f.node for f in findings.disputed(m)] == ["Sell more"]
    node = data(m)["nodes"]["Sell more"]
    assert node["stands"] == "disputed" and node["panel"]["confirmed"].startswith("Disputed by the Team A lead")
    assert data(small.load(tmp_path / "whole"))["nodes"]["Sell more"]["stands"] == ""


def test_a_disputed_state_is_not_said_to_be_written_by_an_outsider(tmp_path):
    m = small.load(tmp_path, Selling=BARE + DISPUTE)
    panel = json.dumps(data(m)["nodes"]["Selling"]["panel"])
    assert "Green, which the team disputes. On plan." in panel and "before the team confirmed" not in panel
    assert "The team disputes this note, and the state with it." in brief.brief(m, "Selling")


def test_the_name_of_the_company_and_the_text_of_a_note_cannot_break_the_page(tmp_path):
    root = small.write(tmp_path, {**small.NOTES, "About": small.NOTES["About"].replace("company: Testco", 'company: "A <b>&</b> Co"'),
                                  "Selling": BARE + DISPUTE.replace("We sell by visit, not by call.", "</script><script>x</script> {{company}} \u2028")})
    path = root / "Ledger.md"
    path.write_text(path.read_text(encoding="utf-8").replace("A note for the tests.", "About {{company}} and /*FONT*/."), encoding="utf-8")
    m = model.load(root)
    html = page.render(m)
    assert "<b>&</b>" not in html.split('<script id="data"')[0] and "A &lt;b&gt;&amp;&lt;/b&gt; Co is a fictional company" in html
    got = json.dumps(data(m), ensure_ascii=False)                                # the data still parses, and holds what was written
    assert "About {{company}} and /*FONT*/." in got and "</script><script>x</script> {{company}}" in got
    assert html.count("</script>") == 2                                        # the data block and the page's own script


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
