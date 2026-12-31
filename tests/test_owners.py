"""Who decides about a piece of work, asked only where a map says so, and the document another program reads."""
import json

import pytest
import small

from permeable import __main__ as cli
from permeable import findings, model, owners, schema, walk

ASKS = "asks_who_decides: true\n"
DECIDED = small.NOTES["Selling"] + 'decided_by: "[[Team A]]"\n'


def _opens(m):
    return [(o.node, o.question) for o in walk.opens(m)]


def test_a_piece_of_work_may_say_who_decides_and_nobody_is_asked_unless_the_map_says_so(tmp_path):
    plain = small.load(tmp_path / "a")
    assert plain.problems == [] and _opens(plain) == [], "the small map has every question answered, and this one is not asked"
    said = small.load(tmp_path / "b", Selling=DECIDED)
    assert said.problems == [] and said.one("Selling", "decided_by") == "Team A" and _opens(said) == []
    asked = small.load(tmp_path / "c", About=small.NOTES["About"] + ASKS)
    assert asked.problems == [] and _opens(asked) == [("Selling", "Who decides about this work?")]
    off = small.load(tmp_path / "c2", About=small.NOTES["About"] + "asks_who_decides: false\n")
    assert off.problems == [] and _opens(off) == [], "set to false it is the same as not written"
    answered = small.load(tmp_path / "d", About=small.NOTES["About"] + ASKS, Selling=DECIDED)
    assert _opens(answered) == []
    aside = small.load(tmp_path / "e", About=small.NOTES["About"] + ASKS, Selling=small.NOTES["Selling"] + "does_not_apply: [decided_by]\n")
    assert aside.problems == [] and _opens(aside) == [] and ("Selling", "Who decides about this work?") in aside.set_aside()


def test_the_three_maps_of_this_repository_are_asked_nothing_new():
    for root in (model.MAP, model.ROOT / "examples" / "peldry", model.ROOT / "evals" / "world"):
        m = model.load(root)
        assert "asks_who_decides" not in m.about and not any(o.keys == ("decided_by",) and m.kind(o.node) == "work" for o in walk.opens(m))
        assert all(schema.asks(kind, m.about) == schema.ASKS[kind] for kind in schema.ASKS)


@pytest.mark.parametrize("line, why", [
    ("asks_who_decides: perhaps\n", "asks_who_decides must be true or false"),
    ("asks_who_decide: true\n", "is not a property of the map note"),
])
def test_the_flag_is_true_or_false_and_a_misspelt_one_is_said(tmp_path, line, why):
    m = small.load(tmp_path, About=small.NOTES["About"] + line)
    assert any(why in problem for problem in m.problems) and _opens(m) == []


@pytest.mark.parametrize("line, why", [
    ('decided_by: "[[Ledger]]"\n', "decided_by"),               # a decider is a team
    ('decided_by: "[[Nobody]]"\n', "decided_by"),               # and a note that is there
    ("known_as: I5\n", "known_as"),                              # other names are a list
    ("owned_by: \"[[Team A]]\"\n", "owned_by"),                  # a piece of work still has no owner
])
def test_what_a_piece_of_work_may_not_say(tmp_path, line, why):
    m = small.load(tmp_path, Selling=small.NOTES["Selling"] + line)
    assert any(why in problem for problem in m.problems), m.problems


def _doc(tmp_path, **changes):
    return owners.export(small.load(tmp_path, **changes), "small")


def test_the_document_holds_what_the_map_says_and_nothing_it_does_not(tmp_path):
    doc = _doc(tmp_path, Selling=DECIDED + "known_as: [I5, Sales push, I5, selling, SELLING]\n")
    assert {k: v for k, v in doc.items() if k != "things"} == {"schema": 1, "map": "small", "company": "Testco", "fictional": True, "as_of": "2026-10-05"}
    by = {t["name"]: t for t in doc["things"]}
    assert sorted(by) == ["Ledger", "Sell-through", "Selling", "Team A"], "numbers, work, teams and data, and no figure, calculation or link"
    assert all(tuple(sorted(t)) == tuple(sorted(owners.FIELDS)) for t in doc["things"])
    assert by["Selling"] == {"id": "selling", "kind": "work", "name": "Selling", "also": ["I5", "Sales push"], "owned_by": None, "decided_by": "Team A",
                             "state": "confirmed", "confirmed_on": "2026-10-01", "confirms": "Team A"}, "the map gives work no owner, and none is made up from who does it"
    assert (by["Sell-through"]["kind"], by["Sell-through"]["owned_by"], by["Sell-through"]["decided_by"], by["Sell-through"]["state"]) == ("number", "Team A", "Team A", "confirmed")
    assert (by["Ledger"]["owned_by"], by["Ledger"]["decided_by"], by["Ledger"]["state"], by["Ledger"]["confirms"]) == ("Team A", None, None, None)
    assert by["Team A"]["owned_by"] is by["Team A"]["decided_by"] is None
    printed = owners.text(doc)
    assert "A note for the tests" not in printed and "Team A lead" not in printed and "#team-a" not in printed and "http" not in printed


def test_a_decider_is_confirmed_only_while_the_teams_confirmation_stands(tmp_path):
    def selling(root, text):
        return {t["name"]: t for t in _doc(root, Selling=text)["things"]}["Selling"]
    unsigned = small.without("Selling", "confirmed_by", "confirmed_on") + 'decided_by: "[[Team A]]"\n'
    proposed = selling(tmp_path / "a", unsigned)
    assert (proposed["state"], proposed["confirmed_on"], proposed["confirms"]) == ("proposed", None, "Team A"), "who could say is the decider, whatever the state"
    changed = selling(tmp_path / "b", DECIDED + "changed_on: 2026-10-02\n")
    assert (changed["state"], changed["confirmed_on"]) == ("proposed", None), "changed after the team confirmed it"
    nobody = selling(tmp_path / "c", small.NOTES["Selling"])
    assert (nobody["decided_by"], nobody["state"], nobody["confirmed_on"], nobody["confirms"]) == (None, None, None, None), "nobody is named, so nothing is settled or proposed"


@pytest.mark.parametrize("changes, why", [
    ({"Selling": small.NOTES["Selling"] + "known_as: [Ledger]\n"}, "would both answer to ledger"),
    ({"Selling": small.NOTES["Selling"] + "known_as: [TEAM A]\n"}, "would both answer to team a"),
    ({"Selling": small.NOTES["Selling"] + "nonsense: 1\n"}, "the map has 1 problems"),
    ({"Selling": small.NOTES["Selling"] + 'decided_by: "[[Nobody]]"\n'}, "problems"),
])
def test_a_map_that_contradicts_itself_or_has_problems_is_not_exported(tmp_path, changes, why):
    with pytest.raises(owners.Refused, match=why):
        _doc(tmp_path, **changes)


def test_the_same_map_gives_the_same_bytes_and_the_command_writes_nothing(tmp_path, capsys, monkeypatch):
    root = small.write(tmp_path / "small", dict(small.NOTES, Selling=DECIDED))
    before = sorted(p.name for p in root.iterdir())
    assert cli.main(["--map", str(root), "owners"]) == 0
    first = capsys.readouterr().out
    assert cli.main(["--map", str(root), "owners"]) == 0 and capsys.readouterr().out == first
    assert first.endswith("}\n") and "\r" not in first and json.loads(first)["map"] == "small"
    assert [t["id"] for t in json.loads(first)["things"]] == sorted(t["id"] for t in json.loads(first)["things"])
    assert sorted(p.name for p in root.iterdir()) == before
    (root / "Selling.md").write_text((root / "Selling.md").read_text(encoding="utf-8").replace("type: work", "type: work\nnonsense: 1"), encoding="utf-8")
    assert cli.main(["--map", str(root), "owners"]) == 1
    out = capsys.readouterr()
    assert out.out == "" and "Nothing exported. the map has 1 problems" in out.err


def test_the_maps_of_this_repository_export_and_name_no_decider_of_work_yet():
    for root in (model.MAP, model.ROOT / "examples" / "peldry", model.ROOT / "evals" / "world"):
        doc = owners.export(model.load(root), root.name)
        assert doc["fictional"] is True and all(t["decided_by"] is None for t in doc["things"] if t["kind"] == "work")
        assert not any(t["state"] == "confirmed" and t["confirmed_on"] is None for t in doc["things"])


def test_it_reads_no_clock_and_calls_nothing():
    import ast
    tree = ast.parse((model.ROOT / "permeable" / "owners.py").read_text(encoding="utf-8"))
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert imported == {"__future__", "json", "re", "model"}


def test_an_identifier_is_made_from_a_name_in_any_script():
    assert owners.slug("Sell-through  (EMEA)") == "sell-through-emea" and owners.slug("Ventas Ñ 2") == "ventas-ñ-2" and owners.slug("販売") == "販売"
    assert owners.slug("---") == "", "a name of signs alone gives none, and the export refuses a thing with no identifier"


def test_the_form_is_held_by_one_small_document_kept_here_and_read_on_the_other_side(tmp_path):
    """The other repository reads this form and installs nothing of this one. So the export of the small map is kept as a
    file, and this fails when the export stops giving those bytes. The same file goes to the other repository, whose
    reader has to take it. A change to the form is then a change to this file, seen in a pull request on both sides."""
    kept = model.ROOT / "tests" / "owners.small.json"
    made = owners.text(owners.export(small.load(tmp_path, Selling=DECIDED + "known_as: [I5]\n"), "small"))
    assert kept.read_text(encoding="utf-8") == made, "run the export of the small map and keep it, and take the file to the other repository"


def test_work_with_no_decider_is_found_in_a_map_that_asks_and_only_there(tmp_path):
    """The rule fires on the fault and stays quiet without it."""
    asks = small.NOTES["About"] + ASKS
    found = [f for f in findings.every(small.load(tmp_path / "a", About=asks)) if f.kind == "undecided"]
    assert [(f.node, f.text) for f in found] == [("Selling", "Nobody is named as deciding about Selling. Team A does it, and 1 of 1 numbers rest on it.")]
    for name, changes in (("b", {}), ("c", {"About": asks, "Selling": DECIDED}),
                          ("d", {"About": asks, "Selling": small.NOTES["Selling"] + "does_not_apply: [decided_by]\n"}),
                          ("e", {"About": small.NOTES["About"] + "asks_who_decides: false\n"})):
        assert not [f for f in findings.every(small.load(tmp_path / name, **changes)) if f.kind == "undecided"], name
    nobody = small.load(tmp_path / "f", About=asks, Selling=small.without("Selling", "done_by"))
    assert "Nobody is named as doing it either" in next(f.text for f in findings.every(nobody) if f.kind == "undecided")


def test_a_map_that_does_not_ask_shows_no_row_for_it_and_one_that_asks_shows_it_first(tmp_path):
    """A row saying none would read as everything decided, when nobody was asked."""
    plain, asking = small.load(tmp_path / "a"), small.load(tmp_path / "b", About=small.NOTES["About"] + ASKS)
    assert findings.kinds(plain) == findings.KINDS and "undecided" not in findings.KINDS and findings.decided(plain) is None
    assert list(findings.kinds(asking))[:2] == ["undecided", "open"]
    assert "Nobody decides" not in cli.summary(plain) and "| Nobody decides | 1 |" in cli.summary(asking)
    assert findings.decided(asking) == "Of the one piece of work, 1 names nobody who decides."
    aside = small.load(tmp_path / "b2", About=small.NOTES["About"] + ASKS, Selling=small.NOTES["Selling"] + "does_not_apply: [decided_by]\n")
    assert findings.decided(aside) == "Of the one piece of work, none is left with nobody named who decides. For 1 the question was closed as not applying."
    assert not [f for f in findings.every(aside) if f.kind == "undecided"], "the sentence and the rule read the same thing"
    for m in (asking, aside):
        said = cli.summary(m)
        assert f"| Nobody decides | {len([f for f in findings.every(m) if f.kind == 'undecided'])} |" in said and findings.decided(m) in said
    settled = small.load(tmp_path / "c", About=small.NOTES["About"] + ASKS, Selling=DECIDED)
    assert findings.decided(settled) == "Of the one piece of work, none is left with nobody named who decides.", "decided by the team that does it is nothing to remark on"
    assert "also one of the questions nobody has answered" in " ".join(findings.kinds(asking)["undecided"][1].split())
    for root in (model.MAP, model.ROOT / "examples" / "peldry", model.ROOT / "evals" / "world"):
        assert findings.kinds(model.load(root)) == findings.KINDS
