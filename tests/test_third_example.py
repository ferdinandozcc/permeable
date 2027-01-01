"""The third example, Tavrine, in examples/tavrine: a map that asks who decides about each piece of work.

It is the company whose delivery portfolio another repository computes. Nothing of that repository is installed or read
here. What the two share is the names: an initiative there is a piece of work here, known as its identifier.
"""
import json
import re

from permeable import __main__ as cli
from permeable import findings, model, owners, walk

ROOT = model.ROOT / "examples" / "tavrine"
T = model.load(ROOT)
M = model.load(model.MAP)
WORK = {"Pricing rules engine upgrade": "I1", "Claims straight-through processing": "I2", "Document intake automation for underwriting": "I3",
        "Portfolio data platform": "I4", "Billing performance and scale": "I5", "Release automation and test coverage": "I6"}


def test_the_third_example_is_read_whole_and_is_fictional_and_says_so():
    assert not T.problems and not T.fatal and len(T.notes) == 26
    assert T.about["fictional"] is True and "fictional company" in T.about["text"] and T.about["company"] == "Tavrine"
    for name in T.of("link"):
        assert T.get(name, "url").startswith("https://tavrine.example/"), name
    for path in ROOT.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://(?!tavrine\.example/)", text), path
        assert "@" not in text, path
    readme = (model.ROOT / "README.md").read_text(encoding="utf-8")
    assert "> Tavrine is a fictional company." in readme and "examples/tavrine" in readme


def test_no_team_has_confirmed_anything_or_said_what_state_its_work_is_in_and_no_figure_has_a_value():
    """One person wrote it from records and asked nobody, so it carries no team's word: no confirmation, and no green,
    amber or red. The figures are computed every week somewhere else, so a value here would be a copy that goes stale.
    The one decider it names is exported as proposed, which is the word for what one person wrote down."""
    for name, note in T.notes.items():
        assert not {"confirmed_by", "confirmed_on", "disputed_by", "rag", "status", "value", "reported", "baseline"} & set(note.props), name
        assert T.standing(name) == "unconfirmed", name
    for path in ROOT.rglob("*.md"):
        assert "confirmed_" not in path.read_text(encoding="utf-8"), path


def test_it_asks_who_decides_and_five_of_six_pieces_of_work_name_nobody():
    assert T.about["asks_who_decides"] is True
    asked = sorted(o.node for o in walk.opens(T) if o.keys == ("decided_by",) and T.kind(o.node) == "work")
    assert asked == sorted(set(WORK) - {"Billing performance and scale"})
    assert T.one("Billing performance and scale", "decided_by") == "Portfolio forum"
    assert T.links("Billing performance and scale", "done_by") == ["Billing"], "the body that decides is not the team that does the work"
    assert [o.question for o in walk.opens(T) if o.node == "Delivery tracker" and o.keys == ("owned_by",)] == ["Who owns this data?"]
    first = (ROOT / "About this map.md").read_text(encoding="utf-8")
    assert all(text in first for text in ("Five of the six pieces of work name nobody who decides", "portfolio forum", "who owns the data")), "its first note says what to look for"


def test_each_piece_of_work_is_known_as_the_identifier_the_other_repository_uses():
    assert {name: T.get(name, "known_as")[0] for name in T.of("work")} == WORK
    assert "Document intake" in T.get("Document intake automation for underwriting", "known_as")
    assert sorted(T.of("team")) == ["AI Platform", "Billing", "Claims", "Data Platform", "PMO", "Policy", "Portfolio forum"]


def test_its_export_names_one_decider_proposed_and_owner_of_no_work():
    doc = owners.export(T, "tavrine")
    assert (doc["schema"], doc["company"], doc["fictional"], doc["as_of"]) == (1, "Tavrine", True, "2026-12-15")
    work = {t["name"]: t for t in doc["things"] if t["kind"] == "work"}
    assert set(work) == set(WORK) and all(WORK[name] in t["also"] for name, t in work.items())
    assert all(t["owned_by"] is None for t in work.values()), "the map does not say who owns a piece of work"
    assert {name: (t["decided_by"], t["state"], t["confirmed_on"]) for name, t in work.items() if t["decided_by"]} == {
        "Billing performance and scale": ("Portfolio forum", "proposed", None)}
    assert not any(t["state"] == "confirmed" for t in doc["things"])
    assert owners.text(doc) == owners.text(owners.export(model.load(ROOT), "tavrine"))


def test_its_page_is_built_and_every_page_offers_it():
    html = cli.built(M)[cli.DOCS / "tavrine" / "index.html"]
    data = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.DOTALL).group(1))
    assert data["meta"]["company"] == "Tavrine" and data["meta"]["fictional"] is True and data["meta"]["notes"] == 26
    assert [(e["company"], e["href"], e["here"]) for e in data["meta"]["examples"]] == [("Ombrel", "../", False), ("Peldry", "../peldry/", False), ("Quenmoor", "../quenmoor/", False), ("Tavrine", "../tavrine/", True)]
    assert '<meta property="og:url" content="https://ferdinandozcc.github.io/permeable/tavrine/">' in html
    assert (cli.DOCS / "tavrine" / "index.html").read_text(encoding="utf-8") == html


def test_what_the_map_leaves_open_on_purpose_stays_open_until_someone_answers_it():
    """An edit that closes one of these has to be a team's answer, so the gap is held here and not only in prose."""
    assert "owned_by" not in T.notes["Delivery tracker"].props and "access" not in T.notes["Delivery tracker"].props
    assert all("owned_by" not in T.notes[name].props for name in T.of("figure")), "the records do not say who owns a figure"
    assert all("ai_tools" not in T.notes[name].props and "stack" not in T.notes[name].props for name in T.of("team"))
    assert all("decided_by" not in T.notes[name].props for name in T.of("kpi")), "nor who can change a target"
    assert T.links("Document intake automation for underwriting", "depends_on") == ["Portfolio data platform"]
    assert sorted(T.links("Points delivered in the sprint", "moved_by")) == sorted(WORK)


def test_what_it_was_written_to_find_is_the_first_thing_the_tool_says_of_it():
    assert next(iter(findings.kinds(T))) == "undecided" and findings.kinds(T)["undecided"][0] == "Nobody decides"
    found = [f for f in findings.every(T) if f.kind == "undecided"]
    assert sorted(f.node for f in found) == sorted(set(WORK) - {"Billing performance and scale"})
    assert findings.decided(T) == ("Of the 6 pieces of work, 5 name nobody who decides. 1 names a decider that is not among the teams doing the work "
                                   "(Portfolio forum for Billing performance and scale).")
    opened = {o.node for o in walk.opens(T) if o.keys == ("decided_by",) and T.kind(o.node) == "work"}
    assert {f.node for f in found} == opened, "the five found are the same five that are open questions, not five more"
    said = cli.summary(T)
    assert said.index("| Nobody decides | 5 |") < said.index("| Nobody has answered |")
    assert "- " + findings.decided(T) in said and "- 2 of 2 numbers rest on Delivery tracker, and nobody owns it." in said
    html = cli.built(M)[cli.DOCS / "tavrine" / "index.html"]
    data = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.DOTALL).group(1))
    assert data["found"][0]["title"] == "Nobody decides" and len(data["found"][0]["items"]) == 5
    assert [s["unfold"] for s in data["guide"] if s.get("unfold")] == ["Nobody decides"], "the guide on the page opens that list"


def test_the_page_says_of_itself_only_what_the_notes_show():
    """The box at the top of an example's page counts the confirmed notes of that map. The same box once said of every
    example that one team had confirmed one note, which is true of the second example and false of this one."""
    def box(slug):
        html = cli.built(M)[cli.DOCS / slug / "index.html"]
        return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.DOTALL).group(1))["demo"]["limits"]
    assert "after asking nobody. No team has confirmed anything in it, and no state here is a team's own word." in box("tavrine")
    assert "confirmed one note" not in box("tavrine")
    assert "after asking one team. One invented team has confirmed one note, and every other state here is a proposal." in box("peldry")
