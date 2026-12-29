"""A session with a team. Ask what nobody has answered, write what they say, read it back, and take their word.

A person runs this at a terminal with the team in the room. The code asks and writes. It answers nothing itself:
an answer left empty stays an open question, and a confirmation or a dispute is typed by a person in the team's name.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import model, page, schema, walk, write
from .model import Model
from .notes import Link

NUMBER = re.compile(r"^-?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?$")
# What a note of this kind cannot do without, asked like any other question.
NEEDS = {"kind": "What kind of link is it?", "url": "What is its address?", "unit": "What unit is this number in?",
         "target": "What is its target?", "better": "Is it better when it goes up or when it goes down?",
         "names": "Give a short name to each thing that goes in, in the same order.",
         "expression": "How is it worked out? Write it with those short names."}
# What the walk does not ask and the page still shows. Asked once in a session, and never an open question.
MORE = {"reported": "What value was last published?", "baseline": "What value did it start from?",
        "value": "What is this figure today?", "unit": "What unit is it in?", "as_of": "On what day was that value true?",
        "system": "Which system is this data in?", "location": "Where in that system?",
        "reach": "How could a program read it?", "reports_to": "Which role does this team report to?"}
DATED = {"kpi": "reported", "figure": "value"}                   # the day is asked only once there is a value
FIRST = {"calculation": ("inputs", "names", "expression")}       # a calculation is asked what goes in before how
ASIDE = {"rag": "The state", "status": "In one sentence, why", "contact": "The role to contact, never a person's name",
         "channel": "Where to reach them"}
HINTS = {"url": "An address that starts with https://.", "unit": "A word or a sign, like % or EUR.",
         "names": "Short names with commas between, like sold, made.", "expression": "Like sold / made * 100.",
         "contact": "A role.", "channel": "A channel or a shared address of the team, never one person's.",
         "shows_after_days": "A number of days."}
TEXT = ("text",)                 # not a property: the sentence under the properties that says what the note is
STOP, NOT_HERE, NO, SAME, YES = "stop", "-", "no", "same", "yes"


class Stop(Exception):
    """The session cannot be held. Nothing was written."""


class Enough(Exception):
    """The person typed stop. What is left stays open."""


class Unclear(Exception):
    """An answer the code cannot take as typed. The person is told why and asked again."""


@dataclass(frozen=True)
class Item:
    node: str
    keys: tuple[str, ...]
    question: str
    needed: bool = False
    extra: bool = False          # not a question of the walk: leaving it empty opens nothing


@dataclass
class Record:
    """What happened in one session, for the note that is kept of it."""
    team: str | None
    on: str
    moved_from: str | None = None
    answered: list[tuple[str, str, str]] = field(default_factory=list)     # note, question, what was typed
    left: list[tuple[str, str]] = field(default_factory=list)
    closed: list[tuple[str, str]] = field(default_factory=list)
    added: list[tuple[str, str]] = field(default_factory=list)             # kind, note
    confirmed: list[tuple[str, str]] = field(default_factory=list)         # note, role
    disputed: list[tuple[str, str, str]] = field(default_factory=list)     # note, role, the team's words
    withdrawn: list[tuple[str, str]] = field(default_factory=list)         # note, the dispute a confirmation ended
    put: list[str] = field(default_factory=list)                           # read back and neither confirmed nor disputed
    path: str = ""


# ---- what to ask -----------------------------------------------------------------------------------------------------

def belongs(m: Model, name: str, team: str | None) -> bool:
    """Whether a question about this note goes to this team. With no team named, every note does."""
    return team is None or walk.whom(m, name).team == team


def items(m: Model, team: str | None) -> list[Item]:
    """Everything to ask, nearest a number first. For each note, what it is comes before where it leads."""
    found = []
    for name in m.notes:
        kind = m.kind(name)
        if belongs(m, name, team):
            found += [Item(name, (key,), NEEDS[key], needed=True) for key in schema.REQUIRED.get(kind, ())
                      if key not in m.notes[name].props]
    found += [Item(q.node, q.keys, q.question) for q in walk.opens(m) if belongs(m, q.node, team)]
    for name in m.notes:
        kind, props = m.kind(name), m.notes[name].props
        asked = {key for ask in schema.ASKS[kind] for key in ask.keys} | set(schema.REQUIRED.get(kind, ()))
        if belongs(m, name, team):
            found += [Item(name, (key,), MORE[key], extra=True) for key in schema.FIELDS[kind]
                      if key in MORE and key not in asked and key not in props
                      and (key != "as_of" or DATED.get(kind) in props)]
    found += [Item(name, TEXT, f"In a sentence, what is {name}?", extra=True) for name in m.notes
              if m.kind(name) != "link" and belongs(m, name, team) and m.notes[name].first.startswith(write.NAMED)]
    far = walk.depth(m)

    def order(item: Item) -> tuple:
        first = FIRST.get(m.kind(item.node), ())
        if item.keys == TEXT:
            return far.get(item.node, 99), item.node, -1
        place = first.index(item.keys[0]) if item.keys[0] in first else len(first) + (0 if item.needed else 1 if item.extra else 2)
        return far.get(item.node, 99), item.node, place

    return sorted(found, key=order)


def _spec(kind: str, key: str) -> object:
    return schema.LINKS[kind][key] if key in schema.LINKS[kind] else schema.FIELDS[kind][key]


def hint(kind: str, key: str) -> str:
    """How to type an answer to this, in a few words."""
    spec = _spec(kind, key)
    if key in HINTS:
        return HINTS[key]
    if key in schema.LINKS[kind]:
        kinds, many = spec
        words = " or a ".join(schema.WORDS[k].lower() for k in kinds)
        return (f"The name of a {words}" + (", or several with commas between them" if many else "")
                + ". A name the map does not have can be added.")
    if isinstance(spec, tuple):
        return f"One of {', '.join(spec)}."
    return {"number": "A number.", "date": "A day, written as 2026-09-30.",
            "list": "A list with commas between. The word none says there are none.", "text": "A sentence."}[spec]


def parse(m: Model, node: str, key: str, text: str, ask) -> tuple[object, list[tuple[str, str]]]:
    """What was typed, as the value to write and the notes to add first. Raises Unclear with the reason."""
    kind = m.kind(node)
    spec = _spec(kind, key)
    if key not in schema.LINKS[kind]:
        if isinstance(spec, tuple):
            if text.lower() not in spec:
                raise Unclear(f"One of {', '.join(spec)}.")
            return text.lower(), []
        if spec == "number":
            if not NUMBER.match(text):
                raise Unclear("That is not a number. Write it like 1240000 or 98.6.")
            value = float(text.replace(",", ""))
            return (int(value) if value.is_integer() else value), []
        if spec == "date":
            try:
                ok = bool(model.DATE.match(text)) and bool(model.day(text))
            except ValueError:
                ok = False
            if not ok:
                raise Unclear("That is not a day. Write it as 2026-09-30.")
            return text, []
        if spec == "list":
            return ([] if text.lower() == "none" else [part.strip() for part in text.split(",") if part.strip()]), []
        return text, []
    kinds, many = spec
    names = [part.strip() for part in text.split(",") if part.strip()] if many else [text]
    by_lower = {name.lower(): name for name in m.notes}
    links, new = [], []
    for name in names:
        have = by_lower.get(name.lower())
        if have:
            if m.kind(have) not in kinds:
                raise Unclear(f"{have} is a {schema.WORDS[m.kind(have)].lower()} in this map, and this takes a "
                              f"{' or a '.join(schema.WORDS[k].lower() for k in kinds)}.")
            links.append(Link(have))
            continue
        if write.allowed(name):
            raise Unclear(f"{write.allowed(name).capitalize()}.")
        if name.lower() == node.lower() or name.lower() in {n.lower() for _, n in new}:
            raise Unclear(f"{name} is named twice.")
        words = {schema.WORDS[k].lower(): k for k in kinds}
        near = sorted(n for n in m.notes if m.kind(n) in kinds and (name.lower() in n.lower() or n.lower() in name.lower()))
        close = f" The map has {', '.join(near[:4])}." if near else ""
        if len(kinds) > 1:
            said = ask(f"    {name} is not in the map.{close} Add it as a {' or a '.join(words)}, or nothing to go back? > ")
        else:
            said = ask(f"    {name} is not in the map.{close} Add it as a new {next(iter(words))}? {YES} or {NO} > ")
        said = " ".join(said.split()).lower()
        if said == YES and len(kinds) == 1:
            said = next(iter(words))
        if said not in words:
            raise Unclear(f"{name} was not added. Type the name again.")
        which = words[said]
        new.append((which, name))
        links.append(Link(name))
    if not links:
        raise Unclear("No name was given.")
    return (links if many else links[0]), new


def answers(m: Model, name: str) -> list[tuple[str, str]]:
    """What a note says to each question asked of it, for reading back to its team."""
    said = [(f"{label}.", str(value)) for label, value in page._facts(m, name) if value is not None]
    for ask in schema.ASKS[m.kind(name)]:
        parts = [item["text"] for key in ask.keys for item in page._answer(m, name, key)]
        if set(ask.keys) & set(m.get(name, "does_not_apply", [])):
            parts = ["Does not apply here."]
        if parts:
            said.append((ask.question, " ".join(str(p) for p in parts) if len(ask.keys) > 1 else ", ".join(str(p) for p in parts)))
    return said


# ---- the session -----------------------------------------------------------------------------------------------------

def _team(m: Model, team: str | None) -> str | None:
    if team is None:
        return None
    found = {name.lower(): name for name in m.of("team")}.get(team.lower())
    if not found:
        raise Stop(f"No team in the map is called {team}. The teams are {', '.join(m.of('team')) or 'none yet'}.")
    return found


def _write(root: Path, m: Model, item: Item, key: str, value: object, new: list[tuple[str, str]], on: str) -> tuple[Model, str]:
    """Write one answer and read the map again. If the map cannot read it, put everything back and say why."""
    path = root / m.notes[item.node].path
    before, made = path.read_text(encoding="utf-8"), []
    try:
        made = [write.stub(root, kind, name, on) for kind, name in new]
        dated = {"as_of": on} if key in ("rag", "status") and "as_of" in schema.FIELDS[m.kind(item.node)] else {}
        write.set_keys(path, {key: value, **dated, "changed_on": on})       # a state typed today is the state as of today
        again = model.load(root)
        why = again.unread.get((item.node, key), "")
        if not why and key not in again.notes[item.node].props:
            why = "it was left out when the note was read again"
    except (ValueError, OSError) as problem:
        again, why = m, str(problem)
    if why:
        path.write_text(before, encoding="utf-8")
        for stub in made:
            stub.unlink(missing_ok=True)
        return model.load(root), why
    return again, ""


def _one(root: Path, m: Model, item: Item, on: str, ask, say, rec: Record) -> Model:
    kind = m.kind(item.node)
    say(f"\n{item.node}  ({schema.WORDS[kind]})\n  {item.question}")
    if item.keys == TEXT:
        text = " ".join(ask("  > ").split())
        if text.lower() == STOP:
            raise Enough
        if text and text != NOT_HERE and not text.startswith(write.NAMED):
            path = root / m.notes[item.node].path
            write.set_text(path, text)
            write.set_keys(path, {"changed_on": on})
            rec.answered.append((item.node, item.question, text))
        return model.load(root)
    typed = []
    for key in item.keys:
        if key in m.notes[item.node].props:
            continue                                            # half of a two-part answer is already there
        label = f"  {ASIDE[key]}. " if len(item.keys) > 1 else "  "
        say(f"{label}{hint(kind, key)}")
        got = empty = False
        for _ in range(2):
            text = " ".join(ask("  > ").split())
            if text.lower() == STOP:
                raise Enough
            if not text:
                empty = True
                break
            if text == NOT_HERE:
                if item.needed or item.extra:
                    say("  Leave it empty to come back to it." if item.extra
                        else "  The map cannot do without this one. Leave it empty to come back to it.")
                    continue
                skipped = [*m.get(item.node, "does_not_apply", []), *item.keys]
                write.set_keys(root / m.notes[item.node].path, {"does_not_apply": skipped, "changed_on": on})
                rec.closed.append((item.node, item.question))
                return model.load(root)
            try:
                value, new = parse(m, item.node, key, text, ask)
            except Unclear as why:
                say(f"  {why}")
                continue
            m, why = _write(root, m, item, key, value, new, on)
            if why:
                say(f"  The map could not read that. {why[:1].upper() + why[1:]}.")
                continue
            rec.added += new
            typed.append(text)
            got = True
            break
        if not got:
            if not empty:
                say("  Left open.")
            break
    done = all(key in m.notes[item.node].props for key in item.keys)
    if done:
        rec.answered.append((item.node, item.question, " ".join(typed)))
    elif not item.extra:
        rec.left.append((item.node, item.question))
    return m


def _read_back(root: Path, m: Model, team: str, on: str, ask, say, rec: Record) -> None:
    far = walk.depth(m)
    mine = sorted((n for n in m.notes if m.kind(n) not in ("link", "objective") and belongs(m, n, team)
                   and m.standing(n) != "confirmed"), key=lambda n: (far.get(n, 99), n))
    if not mine:
        say(f"\nEvery note about {team} is confirmed.")
        return
    say(f"\nRead each of these {len(mine)} notes back to {team}. For each one, type the role that confirms it, "
        f"{NO} if the team says it is wrong, or nothing to leave it. A role, never a person's name.")
    role = ""
    for count, name in enumerate(mine):
        say(f"\n{name}  ({schema.WORDS[m.kind(name)]})\n  {m.notes[name].first}")
        for question, text in answers(m, name):
            say(f"  {question} {text}")
        say(f"  {m.said(name)}")
        text = " ".join(ask("  Confirmed by > ").split())
        path = root / m.notes[name].path
        if text.lower() == STOP:
            rec.put += mine[count:]
            for rest in mine[count:]:
                write.set_keys(root / m.notes[rest].path, {"asked_on": on})
            return
        if text.lower() == SAME and role:
            text = role
        if text.lower() == NO:
            who = " ".join(ask("  Who says so? A role > ").split())
            words = " ".join(ask("  In the team's words, what is wrong? > ").split())
            if who and words and "@" not in who:
                write.set_keys(path, {"asked_on": on, "disputed_by": who, "disputed_on": on, "dispute": words})
                rec.disputed.append((name, who, words))
                continue
            say("  A dispute needs a role and the team's words. Nothing was written.")
            text = ""
        if not text or "@" in text or text.lower() == SAME:
            if text:
                say("  That is not a role. Nothing was written.")
            write.set_keys(path, {"asked_on": on})
            rec.put.append(name)
            continue
        role = text
        if m.get(name, "dispute"):
            rec.withdrawn.append((name, str(m.get(name, "dispute"))))
        write.set_keys(path, {"asked_on": on, "changed_on": None, "confirmed_by": role, "confirmed_on": on,
                              "disputed_by": None, "disputed_on": None, "dispute": None})
        rec.confirmed.append((name, role))


def run(root: Path, team: str | None, on: str | None, ask, say) -> Record:
    """Hold a session on one map. `ask` takes a prompt and gives back the line a person typed. `say` shows them a line."""
    root = Path(root)
    m = model.load(root)
    if m.fatal:
        raise Stop("The map note cannot be read, so no session can be held. " + " ".join(m.fatal))
    team = _team(m, team)
    as_of = m.about["as_of"]
    on = on or as_of
    if not model.DATE.match(on):
        raise Stop("The day of the session is written as 2026-09-30.")
    if on < as_of:
        raise Stop(f"The map describes {as_of}. A session cannot be held on {on}, before that day.")
    rec = Record(team, on)
    if on > as_of:
        write.set_keys(root / m.about["path"], {"as_of": on})
        rec.moved_from = as_of
        say(f"The map described {as_of}. It now describes {on}, the day of this session.")
        m = model.load(root)
    who = team or "nobody in particular"
    say(f"A session with {who} on {on}. {len([i for i in items(m, team) if not i.extra])} questions to start with. "
        "An answer can open more.\n"
        f"Type the answer, nothing to leave a question open, {NOT_HERE} if it does not apply, or {STOP} to stop asking.")
    done: set[tuple[str, tuple[str, ...]]] = set()
    try:
        while True:
            todo = [item for item in items(m, team) if (item.node, item.keys) not in done]
            if not todo:
                break
            m = _one(root, m, todo[0], on, ask, say, rec)
            done.add((todo[0].node, todo[0].keys))
    except Enough:
        m = model.load(root)
        rec.left += [(i.node, i.question) for i in items(m, team) if (i.node, i.keys) not in done and not i.extra]
    if team:
        _read_back(root, m, team, on, ask, say, rec)
    else:
        say("\nNo team was named, so nothing is read back and nothing is confirmed. A confirmation is a team's to give.")
    rec.path = _keep(root, rec)
    say(f"\n{len(rec.answered)} answered, {len(rec.left)} left open, {len(rec.confirmed)} notes confirmed, "
        f"{len(rec.disputed)} disputed. Kept in {rec.path}.")
    return rec


def _keep(root: Path, rec: Record) -> str:
    folder = root / "Sessions"
    folder.mkdir(exist_ok=True)
    name, count = f"{rec.on} {rec.team or 'No team'}", 1
    while (folder / f"{name}{'' if count == 1 else f' {count}'}.md").exists():
        count += 1
    path = folder / f"{name}{'' if count == 1 else f' {count}'}.md"
    path.write_text(record(rec), encoding="utf-8")
    return path.relative_to(root).as_posix()


def record(rec: Record) -> str:
    """The note kept of a session. It is not part of the map, and the walk does not read it."""
    out = [f"# Session with {rec.team or 'no team named'} on {rec.on}", "",
           "Written by `python -m permeable session` from what was typed at the terminal. No model wrote this."]
    if rec.moved_from:
        out.append(f"The map described {rec.moved_from} before this session and describes {rec.on} after it.")

    def part(title: str, rows: list[str]) -> None:
        if rows:
            out.extend(["", f"## {title} ({len(rows)})", "", *[f"- {row}" for row in rows]])

    part("Answered", [f"{node}. {question} {text}" for node, question, text in rec.answered])
    part("Left open", [f"{node}. {question}" for node, question in rec.left])
    part("Closed as not applying", [f"{node}. {question}" for node, question in rec.closed])
    part("Notes added", [f"{schema.WORDS[kind]}. {name}" for kind, name in rec.added])
    part("Confirmed", [f"{name}, by the {role}" for name, role in rec.confirmed])
    part("Disputed", [f"{name}, by the {role}. {words}" for name, role, words in rec.disputed])
    part("Disputes a confirmation ended", [f"{name}. {words}" for name, words in rec.withdrawn])
    part("Read back and left", list(rec.put))
    return "\n".join(out) + "\n"


# ---- the sheet to take into the room ---------------------------------------------------------------------------------

def sheet(m: Model, team: str, number: str | None = None) -> str:
    """One team's sheet: what to ask them and what to read back. For one number's walk, or for every number."""
    team = _team(m, team)
    near = set(walk.reach(m, number)) if number else set(m.notes)
    asks = [item for item in items(m, team) if item.node in near and not item.extra]
    far = walk.depth(m)
    back = sorted((n for n in near if m.kind(n) not in ("link", "objective") and belongs(m, n, team)
                   and m.standing(n) != "confirmed"), key=lambda n: (far.get(n, 99), n))
    person = walk.whom(m, team)
    out = [f"# Session sheet for {team}", "",
           f"Written by code from the map of {m.about['company']} as of {m.about['as_of']}. No model wrote this."
           + (f" {m.about['company']} is a fictional company." if m.about.get("fictional") else "")]
    if m.about.get("purpose"):
        out.append(f"What this map is for. {m.about['purpose']}")
    out.append(f"About {number} only." if number else "About every number in the map.")
    out.append(f"{person.text}." if person.who else "The map holds no contact for this team.")
    out += ["", f"## Ask ({len(asks)})", ""]
    out += [f"{count}. {item.node} ({schema.WORDS[m.kind(item.node)].lower()}). {item.question}"
            for count, item in enumerate(asks, start=1)] or ["Nothing. Every question that goes to this team has an answer."]
    out += ["", f"## Read back, and ask if it is right ({len(back)})", ""]
    if not back:
        out.append("Nothing. The team has confirmed every note about it.")
    for name in back:
        out += [f"### {name} ({schema.WORDS[m.kind(name)].lower()})", "", m.notes[name].first, ""]
        out += [f"- {question} {text}" for question, text in answers(m, name)]
        out += [f"- {m.said(name)}", ""]
    return "\n".join(out).rstrip() + "\n"
