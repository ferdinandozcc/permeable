"""The second example, Peldry, in examples/peldry: what its walk finds, and how the two examples' pages offer each other.

The counts below were worked out by hand from the notes before the code was run on them, and the first run gave the same
counts. Open questions: one answer was left out in each of 11 places, and the work nobody does answers none of its 5.
A coding agent writes no confirmation, so the first run had all 49 notes a team could confirm as unconfirmed, one possible
bottleneck and 11 proposed states. The owner of the repository then typed one confirmation, of the red on seller dispatch,
and the counts below are the ones worked out by hand for that: 48, 2 and 10.
"""
import json
import re
import shutil

import pytest
import small
from test_house_rules import DASH, _prose

from permeable import __main__ as cli
from permeable import brief, calc, demo, findings, model, page, schema, walk

ROOT = model.ROOT / "examples" / "peldry"
P = model.load(ROOT)
M = model.load()
ROLE = re.compile(r"\b(lead|Head of|Chief|Officer)\b")
ROUTING = "Sending each contact reason to the team that owns it"
DISPATCH = "Seller dispatch on time"
BY_HAND = {"open": 16, "unread": 0, "unconfirmed": 48, "disputed": 0, "two_ways": 1, "no_match": 0, "bottleneck": 2,
           "proposed": 10, "by_hand": 2, "stale": 1}
OPEN = {("Contacts per 100 orders", "decided_by"), ("Deflection as Customer Service counts it", "done_in"),
        ("Seller dispatch on time", "shows_after_days"), ("Listing accuracy checks", "measured_by"),
        ("Returns policy wording", "written_in"), ("Refund ledger", "access"),
        ("Contacts asking what the returns policy means", "owned_by"), ("Support Tooling", "ai_tools"),
        ("Legal and Policy", "contact"), ("Legal and Policy", "ai_tools"), ("Legal and Policy", "skills"),
        (ROUTING, "done_by"), (ROUTING, "measured_by"), (ROUTING, "written_in"), (ROUTING, "shows_after_days"), (ROUTING, "rag")}


def _page(slug: str = "peldry") -> tuple[str, dict]:
    html = cli.built(M)[cli.DOCS / slug / "index.html" if slug else cli.DOCS / "index.html"]
    return html, json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.DOTALL).group(1))


def test_the_second_example_is_read_whole_and_is_fictional_and_says_so():
    assert not P.problems and not P.fatal and len(P.notes) == 63
    assert P.about["fictional"] is True and "fictional company" in P.about["text"] and P.about["company"] == "Peldry"
    for name in P.of("link"):
        assert P.get(name, "url").startswith("https://peldry.example/"), name
    for path in ROOT.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://(?!peldry\.example/)", text), path
        assert "@" not in text, path
    readme = (model.ROOT / "README.md").read_text(encoding="utf-8")
    assert "Peldry is a fictional company." in readme


def test_the_second_example_names_roles_and_never_a_person():
    for name, note in P.notes.items():
        assert not {k.lower() for k in note.props} & set(schema.FORBIDDEN), name
        for key in ("contact", "confirmed_by", "reports_to", "disputed_by"):
            assert key not in note.props or ROLE.search(note.props[key]), f"{name}: {key} must be a role"


def test_every_note_of_the_second_example_is_on_some_walk():
    walked = {name for kpi in P.kpis for name in walk.reach(P, kpi)}
    assert set(P.notes) - walked == set(P.of("objective"))


def test_its_arithmetic_matches_a_hand_calculation():
    by_hand = {"Contact rate calculation": 11160 / 60000 * 100, "Deflection as Support Tooling counts it": 5220 / 9000 * 100,
               "Deflection as Customer Service counts it": 3780 / 9000 * 100, "Repeat contact calculation": 2511 / 11160 * 100,
               "On time delivery calculation": 49010 / 58000 * 100}
    assert set(by_hand) == set(P.of("calculation"))
    for name, value in by_hand.items():
        assert P.gives(name) == pytest.approx(value), name
    assert [round(by_hand[n], 1) for n in by_hand] == [18.6, 58.0, 42.0, 22.5, 84.5]
    for kpi in P.kpis:           # each published value is one a calculation in the map gives
        assert any(calc.agrees(P.gives(way), P.get(kpi, "reported")) for way in P.links(kpi, "counted_by")), kpi


def test_the_walk_finds_what_was_predicted_by_hand():
    assert findings.counts(P) == BY_HAND
    assert len(P.set_aside()) == 2


def test_the_open_questions_are_the_answers_left_out_each_under_a_role():
    asked = walk.opens(P)
    assert {(q.node, q.keys[0]) for q in asked} == OPEN and len(asked) == len(OPEN)
    for q in asked:
        assert ROLE.search(walk.whom(P, q.node).text), q.node


def test_one_number_is_counted_two_ways_and_the_published_one_is_the_vendors():
    (found,) = [f for f in findings.every(P) if f.kind == "two_ways"]
    assert found.node == "Bot deflection rate"
    assert "58.0 %" in found.text and "42.0 %" in found.text and "They part in 1 place." in found.text
    assert "One reads Bot chats closed without an agent where the other reads Bot chats with no contact again in seven days." in found.text
    assert found.text.endswith("The published value, 58.0 %, is the one Deflection as Support Tooling counts it gives.")


def test_one_possible_bottleneck_is_work_nobody_is_named_as_doing():
    (found,) = [f for f in findings.every(P) if f.kind == "bottleneck" and f.node == ROUTING]
    assert "nobody is named as doing it" in found.text and "2 of 4 numbers" in found.text
    start = findings.start(P, ROUTING)
    assert not start.clear                      # nobody to talk to yet, so no first conversation can start there


def test_the_other_is_owned_outside_customer_service_and_its_team_says_it_is_red():
    first, second = [f for f in findings.every(P) if f.kind == "bottleneck"]
    assert (first.node, second.node) == (DISPATCH, ROUTING)               # the one every number rests on comes first
    assert "4 of 4 numbers rest on Seller dispatch on time, and it is red." in first.text
    assert P.links(DISPATCH, "done_by") == ["Seller Operations"] and P.standing(DISPATCH) == "confirmed"
    assert P.get(DISPATCH, "confirmed_by") == "Head of Seller Operations"
    assert findings.start(P, DISPATCH).clear    # a team to talk to, so a first conversation can start there


def test_a_red_no_team_confirmed_stays_a_proposal_and_one_note_only_has_a_teams_word():
    proposed = [f.node for f in findings.every(P) if f.kind == "proposed"]
    bottlenecks = [f.node for f in findings.every(P) if f.kind == "bottleneck"]
    for red in ("Contact reason coding", "Reason code sheet"):             # red, more than one number on it, nobody has confirmed it
        assert red in proposed and red not in bottlenecks and P.get(red, "rag") == "red"
    assert DISPATCH not in proposed
    word = {"confirmed_by", "confirmed_on", "disputed_by", "disputed_on", "dispute"}
    assert [name for name in P.notes if word & set(P.notes[name].props)] == [DISPATCH]
    for name in P.notes:
        if name != DISPATCH:
            assert P.standing(name) in ("unconfirmed", "asked") or P.kind(name) in ("link", "objective"), name


def test_the_work_that_creates_contacts_sits_outside_customer_service():
    moves = P.links("Contacts received", "moved_by")
    teams = {team for work in moves for team in P.links(work, "done_by")}
    assert len(moves) == 9 and "Customer Service" not in teams
    assert teams == {"Product", "Seller Operations", "Logistics", "Catalogue", "Payments", "Legal and Policy", "Support Tooling"}
    (number,) = [d for d in findings.depends(P) if d[0] == "Contacts per 100 orders"]
    assert number[1] == "Customer Service" and teams <= set(number[2])


def test_the_prose_of_the_second_example_uses_no_dashes_as_punctuation():
    texts = {path.name: path.read_text(encoding="utf-8").split("---", 2)[-1] for path in ROOT.rglob("*.md")}
    texts["findings"] = "\n".join(f.text for f in findings.every(P))
    texts["briefs"] = "\n".join(brief.brief(P, name) for name in P.notes)
    texts["limits"] = demo.other(P)["limits"]
    for where, text in texts.items():
        for line in _prose(text):
            assert not DASH.search(line), f"{where}: {line}"


def test_each_example_page_offers_the_other_and_marks_itself():
    _, first = _page("")
    html, second = _page()
    assert [(e["company"], e["href"], e["here"]) for e in first["meta"]["examples"]] == [("Ombrel", "./", True), ("Peldry", "peldry/", False), ("Quenmoor", "quenmoor/", False), ("Tavrine", "tavrine/", False)]
    assert [(e["company"], e["href"], e["here"]) for e in second["meta"]["examples"]] == [("Ombrel", "../", False), ("Peldry", "../peldry/", True),
                                                                                          ("Quenmoor", "../quenmoor/", False), ("Tavrine", "../tavrine/", False)]
    assert all(e["short"] for e in first["meta"]["examples"])
    assert second["meta"]["company"] == "Peldry" and second["meta"]["fictional"] is True and second["meta"]["notes"] == 63
    assert '<meta property="og:url" content="https://ferdinandozcc.github.io/permeable/peldry/">' in html


def test_the_second_page_says_what_it_has_not_done_and_shows_no_scripted_session():
    html, second = _page()
    _, first = _page("")
    assert second["demo"] == demo.other(P) and second["demo"]["stand"] == [] and second["demo"]["broken"] is None
    assert "{" not in second["demo"]["limits"]
    assert "One invented team has confirmed one note" in second["demo"]["limits"]
    assert "No person has held a session with a real team" in second["demo"]["limits"]
    assert first["demo"]["session"] and first["demo"]["limits"] == demo.LIMITS
    assert not [step for step in second["guide"] if "session" in json.dumps(step).lower()]
    assert second["guide"], "the second page has its own steps, picked from its own map"
    outside = re.sub(r'<script id="data".*?</script>', "", html, flags=re.DOTALL)
    assert set(re.findall(r"https?://([\w.-]+)", outside)) == {"ferdinandozcc.github.io", "www.w3.org"}
    assert "<script src" not in html and "<link " not in html and "/*DATA*/" not in html and "{{" not in html


def test_a_page_with_one_example_offers_no_switch():
    alone = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>',
                                 page.render(M, demo.build(M)), re.DOTALL).group(1))
    assert alone["meta"]["examples"] == []
    assert cli._offer(M, {}, "") == []


def test_the_readme_table_of_the_second_example_is_written_by_the_build(tmp_path, monkeypatch):
    whole = cli.README.read_text(encoding="utf-8")
    emptied = re.sub(r"(<!-- found-peldry:start -->\n).*?(<!-- found-peldry:end -->)", r"\1\2", whole, flags=re.DOTALL)
    assert emptied != whole and "A map of 63 notes" not in emptied
    copy = tmp_path / "README.md"
    copy.write_text(emptied, encoding="utf-8")
    monkeypatch.setattr(cli, "README", copy)
    assert cli.built(M)[copy] == whole and cli.summary(P) in whole
    copy.write_text(whole.replace("<!-- found-peldry:start -->", ""), encoding="utf-8")
    with pytest.raises(SystemExit):
        cli.built(M)


def test_the_build_writes_every_example_and_refuses_one_that_is_not_marked_fictional(tmp_path, monkeypatch, capsys):
    files = cli.built(M)
    assert cli.DOCS / "peldry" / "index.html" in files
    assert sorted(p.stem for p in (ROOT / "Canvases").glob("*.canvas")) == sorted(P.kpis)
    assert {ROOT / "Canvases" / f"{kpi}.canvas" for kpi in P.kpis} <= set(files)
    assert "A map of 63 notes about Peldry, a fictional company" in files[cli.README]
    monkeypatch.setattr(cli.model, "MAP", small.write(tmp_path / "map", small.NOTES))
    monkeypatch.setattr(cli.model, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(cli, "README", tmp_path / "README.md")
    shutil.copytree(ROOT, tmp_path / "examples" / "copy")
    (tmp_path / "examples" / "not a map").mkdir()                      # a folder with no map note is no example
    assert list(cli.examples()) == ["copy"]
    assert cli.main(["build"]) == 0 and (tmp_path / "docs" / "copy" / "index.html").is_file()
    about = tmp_path / "examples" / "copy" / "About this map.md"
    about.write_text(about.read_text(encoding="utf-8").replace("fictional: true", "fictional: false"), encoding="utf-8")
    assert cli.main(["build", "--check"]) == 1 and "examples/copy does not say the company is fictional" in capsys.readouterr().err
    about.write_text(about.read_text(encoding="utf-8").replace("fictional: false", "fictional: true"), encoding="utf-8")
    ledger = tmp_path / "examples" / "copy" / "Data" / "Refund ledger.md"
    ledger.write_text(ledger.read_text(encoding="utf-8").replace("reach: sql", "reach: telepathy"), encoding="utf-8")
    assert cli.main(["build", "--check"]) == 1 and "examples/copy has problems" in capsys.readouterr().err
