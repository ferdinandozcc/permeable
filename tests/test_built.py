"""What the code builds and keeps in the repository: the page, the canvases and the tables in the README."""
import json
import re

from permeable import canvas, demo, findings, model, page
from permeable.__main__ import built, main

M = model.load()
HTML = page.render(M, demo.build(M))            # built here, so these tests judge the code and not the copy in docs/
DATA = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', HTML, re.DOTALL).group(1))


def test_the_committed_files_are_what_the_code_builds():
    for path, text in built(M).items():
        same = path.read_text(encoding="utf-8") == text      # compared here, so a stale page does not print a huge diff
        assert same, f"{path.name} is stale, run python -m permeable build"
    assert sorted(p.stem for p in (model.MAP / "Canvases").glob("*.canvas")) == sorted(M.kpis)
    assert main(["build", "--check"]) == 0


def test_building_twice_gives_the_same_page():
    same = HTML == page.render(model.load(), demo.build(model.load()))       # the scripted session and the copies included
    assert same


def test_the_page_stands_alone():
    assert "<script src" not in HTML and "<link " not in HTML and "@import" not in HTML and "<iframe" not in HTML
    assert not re.search(r"url\((?!data:|#)", HTML)                   # only the font inside the page, and its own gradients
    outside = re.sub(r'<script id="data".*?</script>', "", HTML, flags=re.DOTALL)
    hosts = set(re.findall(r"https?://([\w.-]+)", outside))
    assert hosts == {"ferdinandozcc.github.io", "www.w3.org"}          # the link preview, and the name of the SVG format
    for tag in ('property="og:title"', 'property="og:description"', 'property="og:image"', 'name="twitter:card"'):
        assert tag in HTML, tag
    assert "/*DATA*/" not in HTML and "/*FONT*/" not in HTML and "{{" not in HTML


def test_the_page_says_the_company_is_fictional_and_that_no_model_wrote_it():
    assert DATA["meta"]["fictional"] is True and DATA["meta"]["company"] == "Ombrel"
    assert "is a fictional company" in HTML and "No model writes or ranks anything here." in HTML
    assert "Demo with fictional data. Ferdinando ZCC" in HTML


def test_the_page_holds_every_note_every_walk_and_every_finding():
    assert set(DATA["nodes"]) == set(M.notes) and set(DATA["walks"]) == set(M.kpis)
    for kpi, walk in DATA["walks"].items():
        cards = {c["id"] for c in walk["cells"]} | {c["id"] for c in walk["stubs"]}
        assert all(c["n"] in DATA["nodes"] for c in walk["cells"]), kpi
        assert all(a in cards and b in cards for a, b, _ in walk["edges"]), kpi
        assert all(0 <= c["x"] and c["x"] + DATA["meta"]["card"][0] <= walk["w"] for c in walk["cells"] + walk["stubs"]), kpi
        assert len(walk["bands"]) == 7 and walk["bands"][-1]["y"] + walk["bands"][-1]["h"] == walk["h"]
    gaps = {c["id"] for c in DATA["walks"]["Net revenue retention"]["stubs"]}
    assert gaps == {"?Downgrade requests?measured_by", "?Enterprise renewals?measured_by", "?Van stock sheet?owned_by"}
    assert {k["kind"]: len(k["items"]) for k in DATA["found"]} == findings.counts(M)
    assert sum(len(g["items"]) for g in DATA["steps"]) == findings.counts(M)["open"]
    assert [s["work"] for s in DATA["starts"]] == [s.work for s in findings.starts(M)]
    assert all(node["panel"]["brief"].startswith("# Brief for ") for node in DATA["nodes"].values())
    assert ({name for name, node in DATA["nodes"].items() if not node["ok"]}
            == {f.node for f in findings.unconfirmed(M)} | {f.node for f in findings.disputed(M)})
    assert {name for name, node in DATA["nodes"].items() if node["open"]} == {f.node for f in findings.open_questions(M)}


def test_each_canvas_follows_the_format():
    for kpi in M.kpis:
        drawn = json.loads(canvas.text(M, kpi))
        assert set(drawn) == {"nodes", "edges"}
        ids = [n["id"] for n in drawn["nodes"]] + [e["id"] for e in drawn["edges"]]
        assert len(ids) == len(set(ids)), kpi
        for node in drawn["nodes"]:
            assert node["type"] in ("text", "file") and all(isinstance(node[k], int) for k in ("x", "y", "width", "height"))
            assert node.get("color", "1") in ("1", "2", "3", "4", "5", "6")
            if node["type"] == "file":
                assert (model.MAP / node["file"]).is_file(), node["file"]
            else:
                assert node["text"].strip()
        nodes = {n["id"] for n in drawn["nodes"]}
        for edge in drawn["edges"]:
            assert edge["fromNode"] in nodes and edge["toNode"] in nodes
            assert edge["fromSide"] in ("top", "right", "bottom", "left") and edge["toSide"] in ("top", "right", "bottom", "left")
        files = [n["file"] for n in drawn["nodes"] if n["type"] == "file"]
        assert f"KPIs/{kpi}.md" in files                               # the number itself is on its canvas
        assert sum(1 for n in drawn["nodes"] if n.get("color") == canvas.GAP_COLOUR) == len(
            [c for c in DATA["walks"][kpi]["stubs"]])                 # every gap in the picture is a card on the canvas
