"""The example map of Ombrel, a fictional company: it is whole, it is fictional, and its numbers are right."""
import re

import pytest

from permeable import brief, findings, model, notes, schema, walk

M = model.load()
ROLE = re.compile(r"\b(lead|Head of|Chief|Officer)\b")


def test_the_map_has_nothing_wrong_with_it():
    assert M.problems == []
    assert M.kpis == ["Net revenue retention", "Monthly logo churn", "First-time fix rate", "Repairs within 24 hours"]


def test_the_arithmetic_matches_a_hand_calculation():
    # Each value on the right was worked out by hand from the figures in the notes, not by this code.
    by_hand = {"NRR as Finance counts it": 98.6, "NRR as Customer Success counts it": 100.1, "Logo churn calculation": 2.4,
               "First-time fix as Field Service counts it": 74.6, "First-time fix as Support counts it": 85.0,
               "Repairs within 24 hours calculation": 63.0}
    assert set(by_hand) == set(M.of("calculation"))
    for name, value in by_hand.items():
        assert round(M.gives(name), 1) == value, name
    assert (1240000 + 61000 - 28500 - 49860) / 1240000 * 100 == pytest.approx(98.6)
    assert (1251300 + 61000 - 28500 - 31200) / 1251300 * 100 == pytest.approx(100.1039, abs=1e-4)


def test_what_the_walk_finds_in_the_example():
    # Counted by hand from the notes when the map was written. A change to the map changes these on purpose.
    assert findings.counts(M) == {"open": 19, "unread": 0, "unconfirmed": 9, "disputed": 1, "two_ways": 2, "no_match": 1, "bottleneck": 3,
                                  "proposed": 2, "by_hand": 4, "stale": 2}
    assert [f.node for f in findings.bottlenecks(M)] == ["Van stock replenishment", "Van stock sheet", "Enterprise renewals"]
    assert [(f.node, M.get(f.node, "rag")) for f in findings.proposed_states(M)] == [("Van stock sheet", "red"),
                                                                                    ("Dispatch scheduling", "amber")]
    sheet = next(f.text for f in findings.bottlenecks(M) if f.node == "Van stock sheet")
    assert sheet == "4 of 4 numbers rest on Van stock sheet, and nobody owns it."        # its red is nobody's word, so it is not a reason
    checks = findings.starts(M)
    assert [s.work for s in checks if not s.clear] == ["Van stock replenishment"]        # the work every number rests on
    assert [s.stops for s in checks if not s.clear] == [("Parts and Logistics has no contact in the map",)]
    assert [s.work for s in checks if s.clear and not s.agenda and not s.before] == ["SMB renewals", "Consumables add-on prompt",
                                                                                    "Onboarding new customers"]
    repairs = next(s for s in checks if s.work == "On-site repairs")
    assert repairs.before == ("Field Service has no approved AI tool",
                              "it depends on Van stock replenishment, which is red (disputed by the team)")
    van = next(s for s in checks if s.work == "Van stock replenishment")
    assert "it depends on Van stock sheet, which the map says is red and no team has confirmed" in van.agenda
    assert [f.node for f in findings.no_match(M)] == ["First-time fix rate"]
    nrr, ftf = findings.two_ways(M)
    assert "They part in 2 places." in nrr.text and nrr.text.endswith("is the one NRR as Finance counts it gives.")
    assert "They read different figures altogether." in ftf.text and "The published value" not in ftf.text


def test_the_map_is_fictional_and_says_so():
    assert M.about["fictional"] is True and "fictional company" in M.about["text"]
    for name in M.of("link"):
        assert M.get(name, "url").startswith("https://ombrel.example/"), name
    readme = (model.ROOT / "README.md").read_text(encoding="utf-8")
    assert "Ombrel is a fictional company." in readme and "is invented" in readme
    for path in model.MAP.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://(?!ombrel\.example/)", text), path


def test_the_map_names_no_person():
    for path in model.MAP.rglob("*.md"):
        assert "@" not in path.read_text(encoding="utf-8"), path
    for name, note in M.notes.items():
        assert not {k.lower() for k in note.props} & set(schema.FORBIDDEN), name
        for key in ("contact", "confirmed_by", "reports_to"):
            assert key not in note.props or ROLE.search(note.props[key]), f"{name}: {key} must be a role"


def test_every_note_is_on_some_walk():
    walked = {name for kpi in M.kpis for name in walk.reach(M, kpi)}
    assert set(M.notes) - walked == set(M.of("objective"))


def test_every_note_can_be_briefed():
    urls = {M.get(name, "url") for name in M.of("link")}
    for name in M.notes:
        text = brief.brief(M, name)
        assert text.startswith(f"# Brief for {name}\n") and "No model wrote this." in text
        assert set(re.findall(r"https?://\S+", text)) <= urls, name
        assert "This brief gives no access to anything." in text


def test_every_template_asks_what_the_walk_asks():
    for path in (model.MAP / "Templates").glob("*.md"):
        assert notes.read(path, model.MAP).errors == [], path       # an empty template still reads cleanly
    by_kind = {}
    for path in (model.MAP / "Templates").glob("*.md"):
        text = path.read_text(encoding="utf-8")
        kind = re.search(r"^type: (\w+)$", text, re.MULTILINE).group(1)
        by_kind[kind] = {line.split(":")[0] for line in text.split("---")[1].strip().splitlines()}
    assert set(by_kind) == set(schema.LINKS) | {"map"}
    for kind, keys in by_kind.items():
        if kind == "map":
            assert keys == set(schema.ABOUT) | set(schema.ABOUT_OPTIONAL)
            continue
        asked = {key for ask in schema.ASKS[kind] for key in ask.keys}
        assert asked <= keys and set(schema.LINKS[kind]) <= keys, kind
        assert keys <= schema.keys(kind), kind
