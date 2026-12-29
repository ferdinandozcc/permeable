"""A brief for one note: what someone needs to read before they talk to the team or build anything there.

It is written by code from the map. It holds links and contacts, never a key or a password, and it says what the map
does not know.
"""
from __future__ import annotations

from . import calc, findings, schema, walk
from .model import Model


def _sentence(m: Model, name: str) -> str:
    """One line about a neighbouring note."""
    kind = m.kind(name)
    if kind in ("figure", "kpi"):
        return f"{name}, {m.shown(name)}" if m.shown(name) else name
    if kind == "calculation":
        gives = m.gives(name)
        return f"{name}, which gives {calc.show(gives, walk._unit_of(m, name))}" if gives is not None else name
    if kind in schema.STATED and m.get(name, "rag"):
        return f"{name}, {m.state(name)}"
    return name


def _team(m: Model, team: str) -> str:
    contact, channel = m.get(team, "contact"), m.get(team, "channel")
    said = [f"{team}."]
    said.append(f"Contact the {contact} in {channel}." if contact else "No contact in the map.")
    for key, lead in (("skills", "Skills"), ("ai_tools", "AI tools they may use"), ("stack", "They work with")):
        value = m.get(team, key)
        if value is None:
            said.append(f"{lead} not recorded.")
        else:
            said.append(f"{lead} {', '.join(str(v) for v in value) if value else 'none'}.")
    if m.get(team, "rag"):
        said.append(f"State {m.state(team)}. {m.get(team, 'status', '')}".strip())
    return " ".join(said)


def _data(m: Model, name: str) -> str:
    said = [f"{name}."]
    if m.get(name, "system"):
        said.append(f"It is in {m.get(name, 'system')}" + (f", at {m.get(name, 'location')}." if m.get(name, "location") else "."))
    reach = {"api": "A program can read it through an API.", "sql": "A program can read it with SQL.",
             "export": "It leaves the system as an export.", "file": "It is a file."}.get(m.get(name, "reach", ""))
    if reach:
        said.append(reach)
    said.append(f"Access. {m.get(name, 'access')}" if m.get(name, "access") else "Nobody has said how to get access.")
    if m.get(name, "updated"):
        said.append(f"Updated {m.get(name, 'updated')}.")
    said.append(f"Owned by {m.one(name, 'owned_by')}." if m.one(name, "owned_by") else "Nobody owns it.")
    return " ".join(said)


def _lines(said: tuple[str, ...]) -> list[str]:
    return [f"- {line[0].upper()}{line[1:]}." for line in said]


def brief(m: Model, name: str) -> str:
    kind, note = m.kind(name), m.notes[name]
    on = walk.rests(m)[name]
    near = [name] + [target for _, target in m.down(name)]
    out = [f"# Brief for {name}", ""]
    out.append(f"Written by code from the map of {m.about['company']} as of {m.about['as_of']}. No model wrote this."
               + (f" {m.about['company']} is a fictional company." if m.about.get("fictional") else ""))
    if m.about.get("purpose"):
        out.append(f"What this map is for. {m.about['purpose']}")

    out += ["", "## What it is", "", f"{schema.WORDS[kind]}. {note.first}".strip()]
    if m.get(name, "rag") or m.get(name, "status"):
        when = f" Written on {m.get(name, 'as_of')}." if m.get(name, "as_of") else ""
        out.append(f"State {m.get(name, 'rag', 'unknown')}. {m.get(name, 'status', '')}{when}".replace("  ", " ").strip())
        if m.proposed(name):
            out.append("The team disputes this note, and the state with it." if m.standing(name) == "disputed" else
                       "That state is a proposal. It was written before the team confirmed the note.")
    if kind == "kpi" and walk.lag(m, name):
        out.append(walk.lag(m, name))
    if kind == "work":
        if m.get(name, "shows_after_days") is not None:
            out.append(f"The team says a change here takes {calc.span(m.get(name, 'shows_after_days'))} to show in the "
                       "figures it moves.")
        if m.get(name, "costs"):
            out.append(f"What it costs, in the team's words, compared with nothing. {m.get(name, 'costs')}")
    if kind not in ("link", "objective"):
        out.append(m.said(name))
    lost = [why for (note_name, _), why in sorted(m.unread.items()) if note_name == name]
    if lost:
        out += ["", "## Written in this note and left out", "",
                "The map could not read these, so nothing here is built on them.", ""]
        out += [f"- {why[0].upper()}{why[1:]}." for why in lost]
    elif m.unread or m.dropped:
        out.append(f"Elsewhere in this map {len(m.unread)} written answers and {len(m.dropped)} whole notes could not be read "
                   "and are left out.")

    if on:
        out += ["", "## The numbers that rest on it", ""]
        for kpi in on:
            target = calc.show(m.get(kpi, "target"), m.unit(kpi))
            out.append(f"- {kpi}, published as {m.shown(kpi)} against a target of {target}")

    joins = []
    for key in schema.LINKS[kind]:
        targets = m.links(name, key)
        if targets:
            joins.append(f"- It {schema.READS[key]} {findings._and([_sentence(m, t) for t in targets])}.")
    for key, parent in m.up[name]:
        joins.append(f"- {parent} {schema.READS[key]} it.")
    if kind == "calculation" and m.pairs(name):
        joins.append(f"- In `{m.get(name, 'expression')}`, {findings._and([f'{n} is {figure}' for n, figure in m.pairs(name)])}.")
    if joins:
        out += ["", "## How it connects", "", *joins]

    teams = list(dict.fromkeys(t for n in near for t in [walk.own_team(m, n)] if t))
    if teams:
        out += ["", "## People and tools", "", *[f"- {_team(m, t)}" for t in teams]]

    sources = list(dict.fromkeys(
        [n for n in near if m.kind(n) == "data"]
        + [s for n in near if m.kind(n) == "figure" for s in m.links(n, "kept_in")]))
    if sources:
        out += ["", "## Where the data lives", "", *[f"- {_data(m, s)}" for s in sources]]

    links = list(dict.fromkeys(
        [n for n in near if m.kind(n) == "link"]
        + [t for n in near for key in ("done_in", "written_in", "published_in") for t in m.links(n, key)]))
    if links:
        out += ["", "## Links", "", *[f"- {link}, a {m.get(link, 'kind', 'link')}. {m.get(link, 'url', 'No address in the map.')}" for link in links]]

    around = list(dict.fromkeys(near + sources))                 # the note, what it points at, and where its figures live
    asked = [q for q in walk.opens(m) if q.node in around]
    out += ["", "## What nobody has answered", ""]
    out += [f"- {q.question} This is about {q.node}. {walk.whom(m, q.node).text}." for q in asked] or [
        "- Every question the walk asks here has an answer."]

    found = [f for f in findings.every(m) if f.node in around and f.kind != "open"]
    if found:
        out += ["", "## What the walk found here", "", *[f"- {f.text}" for f in found]]

    if kind == "work":
        check = findings.start(m, name)
        out += ["", "## Can a first conversation start here", ""]
        out += ["Yes. The map names a team and a way to reach it. That is all this says."] if check.clear else [
            "Not yet. The map names nobody who can be reached.", "", *_lines(check.stops)]
        if check.agenda:
            out += ["", "For the agenda, since the conversation should settle it.", "", *_lines(check.agenda)]
        if check.before:
            out += ["", "Before anyone builds, since the map already shows it.", "", *_lines(check.before)]

    person = walk.whom(m, name)
    out += ["", "## Before anything is built", ""]
    out.append(f"- {person.text} first. This brief gives no access to anything.")
    out.append("- A change to a system or to how a team works waits for that team to say yes.")
    out.append("- Anything built reads and never writes until the team itself puts it to work.")
    out.append("- The map describes teams, never a person. It is no input to a decision about anyone's job.")
    teams_say = [n for n in around if m.kind(n) not in ("link", "objective")]      # the notes a team can confirm
    loose = [n for n in teams_say if not m.confirmed(n)]
    out.append(f"- {len(loose)} of the {len(teams_say)} notes this brief draws on are not confirmed by the team."
               if loose else f"- All {len(teams_say)} notes this brief draws on are confirmed by the team.")
    out += ["", "No map shows these, so ask.", "", *[f"- {line[0].upper()}{line[1:]}." for line in findings.NOT_CHECKED]]
    return "\n".join(out) + "\n"
