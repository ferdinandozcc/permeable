"""The third example, Tavrine, in examples/tavrine: a map that asks who decides about each piece of work.

It is the company whose delivery portfolio another repository computes. Nothing of that repository is installed or read
here. What the two share is the names: an initiative there is a piece of work here, known as its identifier.
"""
import json
import re

from permeable import __main__ as cli
from permeable import model, owners, walk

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


def test_nothing_in_it_is_confirmed_no_state_is_given_and_no_figure_has_a_value():
    """One person wrote it from records and asked nobody, so it carries no team's word. The figures are computed every week
    somewhere else, so a value here would be a copy that goes stale."""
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
    assert [(e["company"], e["href"], e["here"]) for e in data["meta"]["examples"]] == [("Ombrel", "../", False), ("Peldry", "../peldry/", False), ("Tavrine", "../tavrine/", True)]
    assert '<meta property="og:url" content="https://ferdinandozcc.github.io/permeable/tavrine/">' in html
    assert (cli.DOCS / "tavrine" / "index.html").read_text(encoding="utf-8") == html
