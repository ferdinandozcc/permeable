"""The page: one self-contained HTML file with every walk, every finding and every brief, built from the map.

The page works nothing out. Each number and sentence on it is put there by this module from the map.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

from . import brief, calc, findings, schema, walk
from .model import ROOT, Model

TEMPLATE = Path(__file__).with_name("page.html")
FONT = ROOT / "tools" / "fonts" / "schibsted-grotesk.woff2"
REACH = {"api": "a program can read it through an API", "sql": "a program can read it with SQL",
         "export": "it leaves the system as an export", "file": "it is a file"}


def _meta(m: Model, name: str) -> str:
    """The one short line under a name on a card."""
    kind = m.kind(name)
    if kind == "kpi":
        return f"{m.shown(name)} aim {calc.show(m.get(name, 'target'), m.unit(name))}" if m.shown(name) else "no value"
    if kind == "work":
        return ", ".join(m.links(name, "done_by")) or "nobody named"
    if kind == "data":
        return m.get(name, "updated", "not known")
    if kind == "team":
        return m.get(name, "channel") or "no contact"
    return walk.line(m, name)[0]


def _answer(m: Model, name: str, key: str) -> list[dict]:
    """What a note says for one property, as things the page can show."""
    kind, value = m.kind(name), m.get(name, key)
    if key in schema.LINKS[kind]:
        return [{"id": target, "text": target} for target in m.links(name, key)]
    if isinstance(value, list):
        return [{"text": ", ".join(str(v) for v in value) if value else "None"}]
    if key == "shows_after_days" and value is not None:
        return [{"text": calc.span(value).capitalize() + "."}]
    return [{"text": str(value)}] if value is not None else []


def _facts(m: Model, name: str) -> list[list[str]]:
    kind, unit = m.kind(name), m.unit(name)

    def get(key: str):
        return m.get(name, key)

    rows: list[list[str]] = []
    if kind == "kpi":
        rows.append(["Published", f"{m.shown(name)}, on {get('as_of')}" if m.shown(name) else "Nothing published"])
        rows.append(["Target", calc.show(get("target"), unit)])
        if get("baseline") is not None:
            rows.append(["Started from", calc.show(get("baseline"), unit)])
            done = calc.way(get("baseline"), get("target"), get("reported")) if get("reported") is not None else None
            if done is not None:
                rows.append(["Of the way there", f"{done} %"])
        rows.append(["Better when it goes", get("better")])
        if walk.lag(m, name):
            rows.append(["What the work behind it says", walk.lag(m, name)])
    if kind == "calculation":
        rows.append(["Worked out as", get("expression")])
        if m.pairs(name):
            rows.append(["Where", findings._and([f"{n} is {figure}" for n, figure in m.pairs(name)])])
        gives = m.gives(name)
        rows.append(["Gives", calc.show(gives, walk._unit_of(m, name)) if gives is not None else "Cannot be worked out"])
    if kind == "figure":
        rows.append(["Recorded", f"{m.shown(name)}, on {get('as_of')}" if m.shown(name) else "No value recorded"])
    if kind == "data":
        for label, key in (("System", "system"), ("Where", "location")):
            if get(key):
                rows.append([label, get(key)])
        if get("reach"):
            rows.append(["How a program reads it", REACH[get("reach")]])
    if kind == "team" and get("reports_to"):
        rows.append(["Reports to", get("reports_to")])
    if kind == "link":
        rows.append(["Kind", get("kind")])
    if kind == "work" and get("costs"):
        rows.append(["What it costs, in the team's words", get("costs")])
    rows += [[f"{key}, written and left out", why[0].upper() + why[1:] + "."]
             for (note, key), why in sorted(m.unread.items()) if note == name]
    return [row for row in rows if row[1] is not None]


def _panel(m: Model, name: str, found: list[findings.Finding], asked: list[walk.Open], on: list[str]) -> dict:
    kind, note = m.kind(name), m.notes[name]
    answers = []
    done = set()
    for ask in schema.asks(kind, m.about):
        if ask.inputs_only and not m.is_input(name) and not set(ask.keys) & set(m.get(name, "does_not_apply", [])):
            continue                       # not asked here: if the note answers it anyway, it shows with the other links
        done |= set(ask.keys)
        if set(ask.keys) <= set(m.get(name, "does_not_apply", [])):
            answers.append({"q": ask.question, "items": [{"text": "Does not apply here."}]})
            continue
        is_open = any(q.keys == ask.keys for q in asked)
        if ask.keys == ("rag", "status"):
            rag, status = m.get(name, "rag"), m.get(name, "status")
            how = ", which the team disputes" if m.standing(name) == "disputed" else (
                ", as written before the team confirmed it" if m.proposed(name) else "")
            said = f"{rag.capitalize()}{how}." if rag else ""
            items = [{"text": " ".join(part for part in (said, status or "") if part)}]
        elif ask.keys == ("contact", "channel"):
            items = [{"text": ", ".join(str(m.get(name, k)) for k in ask.keys if m.get(name, k))}]
        else:
            items = _answer(m, name, ask.keys[0])
        why = next((q.unread for q in asked if q.keys == ask.keys and q.unread), "")
        answers.append({"q": ask.question, "items": [] if is_open else items, "open": is_open,
                        "ask": (walk.whom(m, name).text + (". An answer was written and could not be read" if why else ""))
                        if is_open else ""})
    for key in schema.LINKS[kind]:
        if key not in done and m.links(name, key):
            answers.append({"q": f"What it {schema.READS[key]}", "items": _answer(m, name, key)})
    state = None
    if kind in ("work", "team", "data") and (m.get(name, "rag") or m.get(name, "status")):
        when = f" Written on {m.get(name, 'as_of')}." if m.get(name, "as_of") else ""
        state = f"{m.get(name, 'status', '')}{when}".strip()
    confirmed = m.said(name) if kind not in ("link", "objective") or m.standing(name) == "disputed" else ""
    panel = {
        "text": note.first, "state": state, "confirmed": confirmed, "facts": _facts(m, name), "answers": answers,
        "above": [{"id": parent, "text": f"{parent} {schema.READS[key]} it"} for key, parent in m.up[name]],
        "found": [f.text for f in found if f.kind != "open"], "rests": on,
        "moved": findings.moved(m, name) if kind == "figure" else None,
        "url": m.get(name, "url") if kind == "link" else None,
        "path": note.path, "brief": brief.brief(m, name),
    }
    if kind == "work":
        check = findings.start(m, name)
        panel["start"] = _start(check)
    return panel


SESSION = "A session, typed by a script"      # the fold the last step of the example's guide opens


def _who(person: walk.Whom) -> str:
    """Who to ask, short enough to sit beside the question mark on the card of a question nobody has answered."""
    return person.who or "Nobody to ask yet"


def _start(check: findings.Start) -> dict:
    """One piece of work's start check for the page: whether a talk can begin, and the three lists as sentences."""
    def said(lines: tuple[str, ...]) -> list[str]:
        return [line[0].upper() + line[1:] + "." for line in lines]
    return {"clear": check.clear, "stops": said(check.stops), "agenda": said(check.agenda), "before": said(check.before)}


def _guide(m: Model, found: list[findings.Finding], asked: list[walk.Open], demo: dict | None = None) -> list[dict]:
    """The steps under "Start here". Which number and which note they open is worked out here, from the map.

    A step is left out when the map has nothing for it to show, so no step ever points at an empty list.
    """
    if not m.kpis:
        return []
    kpi = m.kpis[0]
    passed = walk.reach(m, kpi)
    weak = [f.node for f in found if f.kind == "bottleneck" and f.node in passed]
    note = (weak or [n for n in passed if m.kind(n) == "work"] or [kpi])[0]
    kinds = [kind for kind in ("undecided", "two_ways", "no_match", "bottleneck") if any(f.kind == kind for f in found)]
    steps = [{"t": "Walk back from one number", "walk": kpi, "look": "#stage"},
             {"t": "Open a note on the way down", "note": note, "from": kpi, "look": "#drawer"}]
    if asked:
        steps.append({"t": "See the questions nobody has answered", "list": True, "first": True, "look": "#l-steps"})
    if kinds:
        steps.append({"t": "See what the walk found", "list": True, "unfold": findings.kinds(m)[kinds[0]][0], "look": "#l-found"})
    if m.of("work"):
        steps.append({"t": "See where a first conversation could start", "list": True, "look": "#l-starts"})
    if demo and demo.get("session"):     # the example ends on a session. The whole map stays one button away, above the picture
        return [*steps, {"t": "See a session, typed by a script", "list": True, "unfold": SESSION, "look": "#l-session"}]
    return [*steps, {"t": "See the whole map", "map": True, "look": "#stage"}]


def data(m: Model, demo: dict | None = None, examples: list[dict] | None = None) -> dict:
    found, asked, on = findings.every(m), walk.opens(m), walk.rests(m)
    nodes = {}
    for name in sorted(m.notes):
        kind = m.kind(name)
        mine = [q for q in asked if q.node == name]
        nodes[name] = {
            "name": name, "kind": kind, "word": schema.WORDS[kind], "band": schema.HOME_BAND[kind],
            "meta": _meta(m, name), "rag": m.get(name, "rag"), "ok": m.confirmed(name) or kind in ("link", "objective"),
            "proposed": m.proposed(name), "disputed": m.standing(name) == "disputed",
            "stands": m.standing(name) if kind not in ("link", "objective") or m.standing(name) == "disputed" else "",
            "open": len(mine), "panel": _panel(m, name, [f for f in found if f.node == name], mine, on[name]),
        }
    walks = {}
    for kpi in m.kpis:
        ladder = walk.ladder(m, kpi)
        bands, y = [], 0
        for index, title in enumerate(schema.BANDS):
            tall = walk.TOP_H if index == 0 else walk.BAND_H
            bands.append({"t": title, "y": y, "h": tall})
            y += tall
        cells = [{"id": card, "n": ladder.refs.get(card, card), "x": ladder.xy[card][0], "y": ladder.xy[card][1],
                  "band": band, "ref": card in ladder.refs}
                 for card, band in ladder.place.items() if card not in ladder.stubs]
        stubs = [{"id": card, "x": ladder.xy[card][0], "y": ladder.xy[card][1], "band": ladder.place[card],
                  "q": question.question, "of": question.node, "ask": walk.whom(m, question.node).text,
                  "who": _who(walk.whom(m, question.node))}
                 for card, question in ladder.stubs.items()]
        heads = []
        for objective in m.of("objective"):
            mine = [ladder.xy[k][0] for k in m.links(objective, "key_results") if k in ladder.xy]
            if mine:
                heads.append({"t": objective, "x": min(mine), "w": max(mine) - min(mine) + walk.CARD_W})
        walks[kpi] = {"w": ladder.width, "h": ladder.height, "bands": bands, "cells": cells, "stubs": stubs,
                      "heads": sorted(heads, key=lambda h: h["x"]), "edges": [list(e) for e in ladder.edges]}
    steps = [{"who": person.text, "items": [{"node": q.node, "q": q.question} for q in questions]}
             for person, questions in walk.next_steps(m)]
    return {
        "meta": {"company": m.about["company"], "as_of": m.about["as_of"], "fictional": bool(m.about.get("fictional")),
                 "about": m.about.get("text", ""), "notes": len(m.notes), "kpis": m.kpis, "problems": len(m.problems), "purpose": m.about.get("purpose", ""),
                 "unread": len(m.unread), "dropped": len(m.dropped),
                 "card": [walk.CARD_W, walk.CARD_H], "questions": [schema.QUESTIONS[step] for step in sorted(schema.QUESTIONS)],
                 "examples": examples or []},
        "nodes": nodes, "walks": walks,
        "graph": {"nodes": sorted(m.notes), "edges": [[a, b, key] for a in sorted(m.notes) for key, b in m.down(a)]},
        "found": [{"kind": kind, "title": title, "what": what,
                   "items": [{"node": f.node, "text": f.text} for f in found if f.kind == kind]}
                  for kind, (title, what) in findings.kinds(m).items()],
        "steps": steps,
        "starts": [{"work": s.work, "kpis": len(s.kpis), **_start(s)} for s in findings.starts(m)],
        "unchecked": [line[0].upper() + line[1:] + "." for line in findings.NOT_CHECKED],
        "aside": [{"node": name, "key": key, "ok": m.confirmed(name)} for name, key in m.set_aside()],
        "guide": _guide(m, found, asked, demo),
        "demo": demo,
        "depends": [{"kpi": kpi, "owner": owner, "teams": teams} for kpi, owner, teams in findings.depends(m)],
    }


# What the page of the example says about being a demo, and what the page of a map that is not fictional says in its place.
REAL = (
    (" The company shown is fictional.", ""),
    (" Fictional company.", ""),
    ('<meta property="og:image" content="https://ferdinandozcc.github.io/permeable/preview.png">\n', ""),
    ('<meta property="og:image:width" content="1200">\n', ""),
    ('<meta property="og:image:height" content="630">\n', ""),
    ('<meta property="og:url" content="https://ferdinandozcc.github.io/permeable/">\n', ""),
    ('<meta name="twitter:card" content="summary_large_image">\n', ""),
    (("<p>{{company}} is a fictional company. A real map would be filled in by the people who do the work, and the questions "
      "nobody has answered would be the first thing to read.</p>"),
     ("<p>This page is as true as the notes it was built from. Each note says whether its team has confirmed it, and the "
      "questions nobody has answered are the first thing to read.</p>")),
    ("<footer>Demo with fictional data. Ferdinando ZCC</footer>", "<footer>Built with permeable from the map of {{company}}.</footer>"),
)


HOME = "https://ferdinandozcc.github.io/permeable/"


def render(m: Model, demo: dict | None = None, examples: list[dict] | None = None, at: str = "") -> str:
    """The whole page as text. The same map always gives the same page.

    `demo` is what the first example's page adds, from `demo.build`. The page of a map of your own is given none.
    `examples` is every example this repository publishes, each with its company, a few words on it, where its page is
    from this one, and whether it is this one. `at` is the folder this page is published in, under the site's address.
    """
    payload = json.dumps(data(m, demo, examples), ensure_ascii=False, sort_keys=True, separators=(",", ":")).replace("</", "<\\/")
    font = base64.b64encode(FONT.read_bytes()).decode("ascii")
    page = TEMPLATE.read_text(encoding="utf-8")
    if not m.about.get("fictional"):
        for old, new in REAL:
            assert old in page, old
            page = page.replace(old, new)
    if at and m.about.get("fictional"):
        url = f'<meta property="og:url" content="{HOME}">'
        assert url in page, url
        page = page.replace(url, f'<meta property="og:url" content="{HOME}{at}/">')
    company = str(m.about["company"]).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    for token, value in (("{{company}}", company), ("/*FONT*/", font), ("/*DATA*/", payload)):     # the notes go in last, untouched
        assert token in page, token
        page = page.replace(token, value)
    return page
