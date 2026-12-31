"""A session with a team. Ask what nobody has answered, write what they say, read it back, and take their word.

A person runs this at a terminal with the team in the room. The code asks and writes. It answers nothing itself:
an answer left empty stays an open question, and a confirmation or a dispute is typed by a person in the team's name.

One thing is written that nobody typed out. When the person holding the session names a folder of documents, the
drafts made from them are checked by code and shown one at a time, and a draft is written into its note only when that
person types `accept` in full. The note then says which answer was taken from a draft, until the team confirms or
disputes it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import drafts, model, page, schema, walk, write
from .model import Model
from .notes import Link

NUMBER = re.compile(r"^-?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?$")
# What the walk does not ask and the page still shows. Asked once in a session, and never an open question.
MORE = {"reported": "What value was last published?", "baseline": "What value did it start from?",
        "value": "What is this figure today?", "unit": "What unit is it in?", "as_of": "On what day was that value true?",
        "system": "Which system is this data in?", "location": "Where in that system?",
        "reach": "How could a program read it?", "reports_to": "Which role does this team report to?",
        "costs": "In a sentence, what does this work cost the team as a whole? Never one person."}
DATED = {"kpi": "reported", "figure": "value"}                   # the day is asked only once there is a value
FIRST = {"calculation": ("inputs", "names", "expression")}       # a calculation is asked what goes in before how
ASIDE = {"rag": "The state", "status": "In one sentence, why", "contact": "The role to contact, never a person's name",
         "channel": "Where to reach them"}
HINTS = {"url": "An address that starts with https://.", "unit": "A word or a sign, like % or EUR.",
         "names": "Short names with commas between, like sold, made.", "expression": "Like sold / made * 100.",
         "contact": "One role.", "channel": "A channel or a shared address of the team, never one person's.",
         "shows_after_days": "A number of days."}
TEXT = ("text",)                 # not a property: the sentence under the properties that says what the note is
STOP, NOT_HERE, NO, SAME, YES, SHOW = "stop", "-", "no", "same", "yes", "show"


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
    partly: list[tuple[str, str, str]] = field(default_factory=list)      # one half of a two-part answer, written
    new_today: set[tuple[str, str]] = field(default_factory=set)           # (note, property) written in this session
    not_reached: list[str] = field(default_factory=list)                   # notes the read back stopped before
    closed: list[tuple[str, str]] = field(default_factory=list)
    added: list[tuple[str, str]] = field(default_factory=list)             # kind, note
    confirmed: list[tuple[str, str]] = field(default_factory=list)         # note, role
    disputed: list[tuple[str, str, str]] = field(default_factory=list)     # note, role, the team's words
    withdrawn: list[tuple[str, str]] = field(default_factory=list)         # note, the dispute a confirmation ended
    put: list[str] = field(default_factory=list)                           # read back and neither confirmed nor disputed
    unwritten: list[tuple[str, str]] = field(default_factory=list)         # note, why what the team said could not be written
    drafts_shown: list[str] = field(default_factory=list)                  # each draft put to the person, in a line
    drafts_accepted: list[tuple[str, str, str]] = field(default_factory=list)     # note, property, the line it was shown as
    drafts_refused: list[str] = field(default_factory=list)                # a draft code refused, with why
    drafts_back: list[str] = field(default_factory=list)                   # accepted, then taken back in the same session
    drafts_over: list[str] = field(default_factory=list)                   # not shown, because a session shows only so many
    drafts_stopped: list[str] = field(default_factory=list)                # not shown, because the person typed stop
    drafts_unread: list[str] = field(default_factory=list)                 # a file under Drafts that could not be read
    undo: dict = field(default_factory=dict)                               # (note, property) -> the note before and after a draft went in
    path: str = ""


def many(count: int, one: str, more: str | None = None) -> str:
    """`1 note`, `2 notes`: a count with the word that fits it."""
    return f"{count} {one if count == 1 else more or one + 's'}"


# ---- what to ask -----------------------------------------------------------------------------------------------------

def belongs(m: Model, name: str, team: str | None, also_nobodys: bool = False) -> bool:
    """Whether a note is this team's. With no team named, every note is.

    A team in the room is also asked about notes nobody answers for yet, because that is how a first session starts.
    Only its own notes are read back to it.
    """
    whose = walk.whom(m, name).team
    return team is None or whose == team or (also_nobodys and whose is None)


def items(m: Model, team: str | None) -> list[Item]:
    """Everything to ask, nearest a number first, an objective before its numbers.

    For each note: what it is in a sentence, what it cannot do without, the questions of the walk in the walk's own
    order, and last the values the walk does not ask for.
    """
    def mine(name: str) -> bool:
        return belongs(m, name, team, also_nobodys=True)

    found = [Item(q.node, q.keys, q.question, needed=q.keys[0] in schema.REQUIRED.get(m.kind(q.node), ()))
             for q in walk.opens(m) if mine(q.node)]
    for name in m.notes:
        kind, props = m.kind(name), m.notes[name].props
        asked = {key for ask in schema.asks(kind, m.about) for key in ask.keys} | set(schema.REQUIRED.get(kind, ()))
        if mine(name):
            found += [Item(name, (key,), MORE[key], extra=True) for key in schema.FIELDS[kind]
                      if key in MORE and key not in asked and key not in props
                      and (key != "as_of" or DATED.get(kind) in props)]
    found += [Item(name, TEXT, f"In a sentence, what is {name}?", extra=True) for name in m.notes
              if m.kind(name) != "link" and mine(name) and m.notes[name].first.startswith(write.NAMED)]
    far = {**walk.depth(m), **{name: -1 for name in m.of("objective")}}

    def order(item: Item) -> tuple:
        first = FIRST.get(m.kind(item.node), ())
        if item.keys == TEXT:
            return far.get(item.node, 99), item.node, -1
        place = first.index(item.keys[0]) if item.keys[0] in first else len(first) + (0 if item.needed else 2 if item.extra else 1)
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
            digits = text.replace(",", "")
            return (float(digits) if "." in digits else int(digits)), []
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
        if name.lower() == node.lower():
            raise Unclear(f"{node} cannot point at itself.")
        if have and Link(have) in links:
            raise Unclear(f"{have} is named twice.")
        if have:
            if m.kind(have) not in kinds:
                raise Unclear(f"{have} is a {schema.WORDS[m.kind(have)].lower()} in this map, and this takes a "
                              f"{' or a '.join(schema.WORDS[k].lower() for k in kinds)}.")
            links.append(Link(have))
            continue
        if write.allowed(name):
            raise Unclear(f"{write.allowed(name).capitalize()}.")
        if name.lower() in {n.lower() for _, n in new}:
            raise Unclear(f"{name} is named twice.")
        words = {schema.WORDS[k].lower(): k for k in kinds}
        near = sorted(n for n in m.notes if m.kind(n) in kinds and min(len(name), len(n)) >= 4 and (name.lower() in n.lower() or n.lower() in name.lower()))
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
    for ask in schema.asks(m.kind(name), m.about):
        aside = [key for key in ask.keys if key in m.get(name, "does_not_apply", [])]
        parts = [item["text"] for key in ask.keys if key not in aside for item in page._answer(m, name, key)]
        if aside and len(aside) == len(ask.keys):
            parts = ["Does not apply here."]
        elif aside:
            parts += [f"{ASIDE.get(key, key)} does not apply here." for key in aside]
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


def _write(root: Path, m: Model, item: Item, key: str, value: object, new: list[tuple[str, str]], on: str,
           also: dict | None = None) -> tuple[Model, str]:
    """Write one answer and read the map again. If the map cannot read it, put everything back and say why."""
    path = root / m.notes[item.node].path
    before, made = path.read_bytes(), []
    try:
        for kind, name in new:
            made.append(write.stub(root, kind, name, on))       # one at a time, so a failure half way leaves none behind
        dated = {"as_of": on} if key in ("rag", "status") and "as_of" in schema.FIELDS[m.kind(item.node)] else {}
        write.set_keys(path, {key: value, **dated, **(also or {}), "changed_on": on})       # a state typed today is the state as of today
        again = model.load(root)
        why = again.unread.get((item.node, key), "")
        if not why and key not in again.notes[item.node].props:
            why = "it was left out when the note was read again, and `check` says why"
        lost = [name for _, name in new if name not in again.notes]
        if not why and lost:
            why = f"the new note {lost[0]} could not be read"
    except (ValueError, OSError) as problem:
        again, why = m, str(problem)
    if why:
        for stub in made:
            stub.unlink(missing_ok=True)
        path.write_bytes(before)
        return model.load(root), why
    return again, ""


def _safely(path: Path, change) -> str:
    """Make one change to a note. If it fails, the note is put back as it was and the reason comes back."""
    before = path.read_bytes()
    try:
        change()
    except (ValueError, OSError) as problem:
        path.write_bytes(before)
        return str(problem)
    return ""


def _typed(m: Model, item: Item, ask, say) -> str:
    """One line from the person. `show` prints what the note says so far and asks again."""
    while True:
        text = " ".join(ask("  > ").split())
        if text.lower() != SHOW:
            return text
        said = answers(m, item.node)
        say(f"  {item.node} so far. " + (" ".join(f"{question} {answer}" for question, answer in said) or "Nothing yet."))


def _one(root: Path, m: Model, item: Item, on: str, ask, say, rec: Record, to_go: int = 0) -> Model:
    kind = m.kind(item.node)
    path = root / m.notes[item.node].path
    say(f"\n{item.node}  ({schema.WORDS[kind]})\n  {item.question}" + (f"  [{to_go} more after this]" if to_go else ""))
    if item.keys == TEXT:
        text = _typed(m, item, ask, say)
        if text.lower() == STOP:
            raise Enough
        if text.startswith(write.NAMED):
            say("  That is how an undescribed note starts, so it is not taken as a description.")
        elif text == NOT_HERE:
            say("  A note cannot do without a sentence on what it is. Leave it empty to come back to it.")
        elif text:
            why = _safely(path, lambda: (write.set_text(path, text), write.set_keys(path, {"changed_on": on})))
            if why:
                say(f"  Nothing was written. {why[:1].upper() + why[1:]}.")
            else:
                rec.answered.append((item.node, item.question, text))
        return model.load(root)
    typed = []
    for key in item.keys:
        if key in m.notes[item.node].props:
            continue                                            # half of a two-part answer is already there
        label = f"  {ASIDE.get(key, key)}. " if len(item.keys) > 1 else "  "
        say(f"{label}{hint(kind, key)}")
        got = empty = False
        for _ in range(2):
            text = _typed(m, item, ask, say)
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
                aside = [*m.get(item.node, "does_not_apply", []), *[k for k in item.keys if k not in m.notes[item.node].props]]
                why = _safely(path, lambda aside=aside: write.set_keys(path, {"does_not_apply": aside, "changed_on": on}))
                if why:
                    say(f"  Nothing was written. {why[:1].upper() + why[1:]}.")
                    continue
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
            rec.new_today.add((item.node, key))
            typed.append(text)
            got = True
            break
        if not got:
            if not empty:
                say("  Left open.")
            break
    if all(key in m.notes[item.node].props for key in item.keys):
        rec.answered.append((item.node, item.question, " ".join(typed)))
    else:
        if typed:                                               # one half was written, and the record says so
            rec.partly.append((item.node, item.question, " ".join(typed)))
        if not item.extra:
            rec.left.append((item.node, item.question))
    return m


def _read_back(root: Path, m: Model, team: str, on: str, ask, say, rec: Record) -> None:
    far = walk.depth(m)
    mine = sorted((n for n in m.notes if m.kind(n) not in ("link", "objective") and belongs(m, n, team)
                   and m.standing(n) != "confirmed"), key=lambda n: (far.get(n, 99), n))
    if not mine:
        say(f"\nEvery note about {team} is confirmed.")
        return
    say(f"\nRead {'this note' if len(mine) == 1 else f'each of these {len(mine)} notes'} back to {team}. {'Type' if len(mine) == 1 else 'For each one, type'} the role that confirms it, "
        f"{NO} if the team says it is wrong, or nothing to leave it. A role, never a person's name. What is typed here is "
        "a role typed at this keyboard on this day, and the map claims no more than that.")
    role = ""
    for count, name in enumerate(mine):
        say(f"\n{name}  ({schema.WORDS[m.kind(name)]})\n  {m.notes[name].first}")
        fresh = {question for ask_ in schema.asks(m.kind(name), m.about) for key in ask_.keys if (name, key) in rec.new_today
                 for question in [ask_.question]}
        for question, text in answers(m, name):
            say(f"  {'New today. ' if question in fresh else ''}{question} {text}")
        for entry in m.get(name, "drafted_from") or []:
            say(f"  Taken from a draft, and typed by nobody. {entry}. Read the answer to the team as a draft.")
        say(f"  {m.said(name)}")
        text = " ".join(ask("  Confirmed by > ").split())
        path = root / m.notes[name].path

        def put(changes: dict, path: Path = path, name: str = name) -> bool:
            """Write what the team said about one note. If it cannot be written the note stays as it was, and that is said."""
            why = _safely(path, lambda: write.set_keys(path, changes))
            if why:
                say(f"  Nothing was written. {why[:1].upper() + why[1:]}.")
                rec.unwritten.append((name, why))
            return not why

        if text.lower() == STOP:
            rec.not_reached += mine[count:]                     # not read back, so nothing says they were put to the team
            return
        if text.lower() == SAME and role:
            text = role
        if text.lower() == NO:
            who = " ".join(ask("  Who says so? A role > ").split())
            words = " ".join(ask("  In the team's words, what is wrong? No names of people > ").split())
            if who and words and "@" not in who + words:
                if put({"asked_on": on, "disputed_by": who, "disputed_on": on, "dispute": words, "said_in": rec.path,
                        "drafted_from": None}):
                    rec.disputed.append((name, who, words))
                continue
            say("  A dispute needs a role and the team's words, and no address in either. No dispute was written, "
                "and the note is kept as put to the team.")
            text = ""
        if not text or "@" in text or text.lower() == SAME:
            if text:
                say("  That is not a role. No confirmation was written, and the note is kept as put to the team.")
            if put({"asked_on": on}):
                rec.put.append(name)
            continue
        ended = str(m.get(name, "dispute") or "a dispute that could not be read") if m.argued(name) else None
        if put({"asked_on": on, "changed_on": None, "confirmed_by": text, "confirmed_on": on, "disputed_by": None,
                "disputed_on": None, "dispute": None, "dispute_about": None, "said_in": rec.path, "drafted_from": None}):
            role = text
            rec.confirmed.append((name, role))
            if ended:
                rec.withdrawn.append((name, ended))


def _line(c: drafts.Checked) -> str:
    d = c.draft
    return f"{d.note}. {d.key}. {drafts.said(d.value)}, from {d.document}" + (f" of {d.document_date}" if d.document_date else ", which has no day")


def _drafts(root: Path, m: Model, team: str | None, on: str, folder: Path, ask, say, rec: Record) -> Model:
    """Show the drafts code has nothing against, one at a time, and write one only when `accept` is typed in full."""
    found = drafts.every(m, folder)
    rec.drafts_unread = [f"{name}, because {why}" for name, why in found.unread]
    rec.drafts_refused = [f"{_line(c)}. {' '.join(why for _, why in c.reasons)}" for c in found.refused
                          if c.draft.note not in m.notes or belongs(m, c.draft.note, team, also_nobodys=True)]
    order = {(item.node, key): place for place, item in enumerate(items(m, team)) for key in item.keys}
    queue = sorted((c for c in found.shown if (c.draft.note, c.draft.key) in order),
                   key=lambda c: (order[(c.draft.note, c.draft.key)], c.draft.draft_id))
    say(f"\n{many(len(queue), 'draft')} from {folder.name} can be shown, and {many(len(rec.drafts_refused), 'draft was', 'drafts were')} refused by code."
        + (f" {many(len(rec.drafts_unread), 'file')} under Drafts could not be read." if rec.drafts_unread else "")
        + (f" A session shows {drafts.LIMIT} at most." if len(queue) > drafts.LIMIT else ""))
    if queue:
        say(f"Read the document and the sentence before the value. Type {drafts.ACCEPT} in full to take a draft. Anything else "
            f"leaves it, and the question is asked as usual. {STOP} leaves the rest.")
    while queue and len(rec.drafts_shown) < drafts.LIMIT:
        c = queue.pop(0)
        d = c.draft
        c = drafts.again(m, folder, d)                          # a draft taken a moment ago may have changed the note this one is for
        if c.reasons:
            why = " ".join(reason for _, reason in c.reasons)
            say(f"\n{d.note}. A draft for {d.key} is no longer shown. {why}")
            rec.drafts_refused.append(f"{_line(c)}. Before it was shown. {why}")
            continue
        say("\n" + "\n".join(drafts.lines(m, c)))
        rec.drafts_shown.append(_line(c))
        typed = " ".join(ask(f"  {drafts.ACCEPT}, or nothing to leave it > ").split()).lower()
        if typed == STOP:
            rec.drafts_stopped = [_line(left) for left in queue]
            say(f"  {many(len(queue), 'draft')} not shown.")
            queue = []
            break
        if typed != drafts.ACCEPT:
            say("  Left. Nothing was written.")
            continue
        m = model.load(root)
        now = drafts.again(m, folder, d)                        # everything once more, at the moment it is taken
        if now.reasons:
            say("  Not written. " + " ".join(why for _, why in now.reasons))
            rec.drafts_refused.append(f"{_line(c)}. At the moment it was accepted. {' '.join(why for _, why in now.reasons)}")
            continue
        value = ([Link(name) for name in d.value] if d.value_type == "links" else Link(d.value) if d.value_type == "link"
                 else int(d.value) if d.value_type == "number" and float(d.value).is_integer() else d.value)
        item = Item(d.note, (d.key,), d.key)
        from_ = [*(m.get(d.note, "drafted_from") or []), drafts.source(d)]
        path = root / m.notes[d.note].path
        before = path.read_bytes()
        m, why = _write(root, m, item, d.key, value, [], on, {"drafted_from": from_})
        if not why and drafts.source(d) not in (m.get(d.note, "drafted_from") or []):
            path.write_bytes(before)                            # the answer went in and the line that says it was drafted did not
            m, why = model.load(root), "the line that says where the answer was drafted from could not be read back"
        if why:
            say(f"  Not written. The map could not read that. {why[:1].upper() + why[1:]}.")
            rec.drafts_refused.append(f"{_line(c)}. The map could not read it. {why}")
            continue
        rec.drafts_accepted.append((d.note, d.key, _line(c)))
        rec.undo[(d.note, d.key)] = (before, path.read_bytes())
        rec.new_today.add((d.note, d.key))
        say(f"  Written into {d.note} as taken from a draft. The team has not confirmed it.")
    rec.drafts_over = [_line(c) for c in queue]
    if queue:
        say(f"\n{many(len(queue), 'draft waits', 'drafts wait')} for the next session.")
    return m


def _take_back(root: Path, m: Model, on: str, ask, say, rec: Record) -> Model:
    """Before anything is read back, any draft accepted in this session can be taken out of its note again."""
    while rec.drafts_accepted:
        say(f"\n{many(len(rec.drafts_accepted), 'draft was', 'drafts were')} accepted in this session.")
        for number, (_, _, line) in enumerate(rec.drafts_accepted, 1):
            say(f"  {number}. {line}")
        typed = " ".join(ask("  The number of one to take it back, or nothing to keep them > ").split())
        if not typed.isdigit() or not 1 <= int(typed) <= len(rec.drafts_accepted):
            break
        note, key, line = rec.drafts_accepted[int(typed) - 1]
        path = root / m.notes[note].path
        rest = [entry for entry in m.get(note, "drafted_from") or [] if not str(entry).startswith(f"{key} from ")]
        before, after = rec.undo[(note, key)]
        if path.read_bytes() == after:                          # nothing else was typed into the note since, so it goes back whole
            why = _safely(path, lambda path=path, before=before: path.write_bytes(before))
        else:
            why = _safely(path, lambda path=path, key=key, rest=rest: write.set_keys(path, {key: None, "drafted_from": rest or None, "changed_on": on}))
        if why:
            say(f"  Nothing was changed. {why[:1].upper() + why[1:]}.")
            break
        rec.drafts_accepted.pop(int(typed) - 1)
        rec.drafts_back.append(line)
        rec.new_today.discard((note, key))
        m = model.load(root)
        rec.left += [(q.node, q.question) for q in walk.opens(m) if q.node == note and key in q.keys and (q.node, q.question) not in rec.left]
        say(f"  Taken out of {note}. The question is open again.")
    return m


def run(root: Path, team: str | None, on: str | None, ask, say, documents: Path | None = None) -> Record:
    """Hold a session on one map. `ask` takes a prompt and gives back the line a person typed. `say` shows them a line.

    With a folder of documents named, the drafts under Drafts/ are checked against it and shown before the questions.
    """
    root = Path(root)
    m = model.load(root)
    if m.fatal:
        raise Stop("The map note cannot be read, so no session can be held. " + " ".join(m.fatal))
    as_of = m.about["as_of"]
    on = on or as_of
    if model._check_value("date", on):
        raise Stop("The day of the session is written as 2026-09-30, and it has to be a day that exists.")
    if on < as_of:
        raise Stop(f"The map describes {as_of}. A session cannot be held on {on}, before that day.")
    known = {name.lower(): name for name in m.of("team")}
    if team is not None and team.lower() not in known:
        nobody = f"No team in the map is called {team}. The teams are {', '.join(m.of('team')) or 'none yet'}."
        if write.allowed(team) or " ".join(ask(f"{nobody} Add {team} as a new team? {YES} or {NO} > ").split()).lower() != YES:
            raise Stop(nobody)
    rec = Record(team, on)
    if on > as_of:
        moved = " ".join(ask(f"The map describes {as_of} and this session is on {on}. Every state and value written before will "
                             f"read as that much older. Move the day the map describes to {on}? {YES} or {NO} > ").split())
        if moved.lower() != YES:
            raise Stop(f"Nothing was written. A session on {on} cannot write into a map that describes {as_of}.")
        write.set_keys(root / m.about["path"], {"as_of": on})
        rec.moved_from = as_of
        m = model.load(root)
    if team is not None and team.lower() not in known:
        write.stub(root, "team", team, on)
        rec.added.append(("team", team))
        m = model.load(root)
    team = rec.team = {name.lower(): name for name in m.of("team")}.get(team.lower()) if team else None
    rec.path = _place(root, rec)
    who = team or "no team"
    say(f"A session with {who} on {on}. {many(len([i for i in items(m, team) if not i.extra or i.keys == TEXT]), 'question')} to start with. "
        "An answer can open more.\n"
        f"Type the answer, nothing to leave a question open, {NOT_HERE} if it does not apply, {SHOW} to see the note so far, "
        f"or {STOP} to stop asking.")
    if m.unread or m.dropped:
        say(f"{many(len(m.unread), 'written answer')} and {many(len(m.dropped), 'whole note')} in this map could not be read. "
            "What is a question of the walk is asked again here, and `check` lists them all.")
    if documents is not None:
        m = _drafts(root, m, team, on, Path(documents), ask, say, rec)
    done: set[tuple[str, tuple[str, ...]]] = set()
    again = True
    try:
        while True:
            todo = [item for item in items(m, team) if (item.node, item.keys) not in done]
            if not todo and again and rec.left:
                again = False                                   # once, so two slips on one question do not lose it
                if " ".join(ask(f"\n{many(len(rec.left), 'question was', 'questions were')} left open. Go through {'it' if len(rec.left) == 1 else 'them'} "
                               f"once more? {YES} or {NO} > ").split()).lower() == YES:
                    done -= {(i.node, i.keys) for i in items(m, team) if not i.extra and (i.node, i.question) in rec.left}
                    rec.left = []
                    continue
            if not todo:
                break
            m = _one(root, m, todo[0], on, ask, say, rec, len([i for i in todo[1:] if not i.extra]))
            done.add((todo[0].node, todo[0].keys))
    except Enough:
        m = model.load(root)
        rec.left += [(i.node, i.question) for i in items(m, team) if (i.node, i.keys) not in done and not i.extra
                     and (i.node, i.question) not in rec.left]
    m = _take_back(root, m, on, ask, say, rec)
    if team:
        _read_back(root, m, team, on, ask, say, rec)
    else:
        say("\nNo team was named, so nothing is read back and nothing is confirmed. A confirmation is a team's to give.")
    (root / rec.path).parent.mkdir(exist_ok=True)
    (root / rec.path).write_text(record(rec), encoding="utf-8")
    took = f", {many(len(rec.drafts_accepted), 'draft')} accepted" if documents is not None else ""
    say(f"\n{len(rec.answered)} answered{took}, {len(rec.left)} left open, {many(len(rec.confirmed), 'note')} confirmed, "
        f"{len(rec.disputed)} disputed{f', {len(rec.unwritten)} could not be written' if rec.unwritten else ''}. Kept in {rec.path}.")
    return rec


def _place(root: Path, rec: Record) -> str:
    """Where the record of this session will be kept. Settled at the start, so a confirmation can say where it was taken."""
    team = "".join(c if c.isalnum() or c in " -_" else "-" for c in (rec.team or "No team"))
    name, count = f"{rec.on} {team}", 1
    while (root / "Sessions" / f"{name}{'' if count == 1 else f' {count}'}.md").exists():
        count += 1
    return f"Sessions/{name}{'' if count == 1 else f' {count}'}.md"


def record(rec: Record) -> str:
    """The note kept of a session. It is not part of the map, and the walk does not read it."""
    out = [f"# Session with {rec.team or 'no team named'} on {rec.on}", "",
           "Written by `python -m permeable session` from what was typed at the terminal. No model wrote this."]
    if rec.drafts_accepted or rec.drafts_back:
        out.append("An answer under Drafts accepted was not typed. It was taken from a draft when the person holding the "
                   "session typed accept in full, and its note says so until the team confirms or disputes it.")
    if rec.moved_from:
        out.append(f"The map described {rec.moved_from} before this session and describes {rec.on} after it.")

    def part(title: str, rows: list[str]) -> None:
        if rows:
            out.extend(["", f"## {title} ({len(rows)})", "", *[f"- {row}" for row in rows]])

    part("Answered", [f"{node}. {question} {text}" for node, question, text in rec.answered])
    part("Answered in part", [f"{node}. {question} {text}" for node, question, text in rec.partly])
    part("Left open", [f"{node}. {question}" for node, question in rec.left])
    part("Closed as not applying", [f"{node}. {question}" for node, question in rec.closed])
    part("Notes added", [f"{schema.WORDS[kind]}. {name}" for kind, name in rec.added])
    part("Confirmed", [f"{name}, by the {role}" for name, role in rec.confirmed])
    part("Disputed", [f"{name}, by the {role}. {words}" for name, role, words in rec.disputed])
    part("Disputes a confirmation ended", [f"{name}. {words}" for name, words in rec.withdrawn])
    part("Read back and left", list(rec.put))
    part("Read back, and what the team said could not be written", [f"{name}. {why}" for name, why in rec.unwritten])
    part("Not reached in the read back", list(rec.not_reached))
    part("Drafts shown", list(rec.drafts_shown))
    part("Drafts accepted", [line for _, _, line in rec.drafts_accepted])
    part("Drafts taken back", list(rec.drafts_back))
    part("Drafts refused by code", list(rec.drafts_refused))
    part("Drafts not shown, over the limit for one session", list(rec.drafts_over))
    part("Drafts not shown, because the person stopped", list(rec.drafts_stopped))
    part("Files under Drafts that could not be read", list(rec.drafts_unread))
    return "\n".join(out) + "\n"


# ---- the sheet to take into the room ---------------------------------------------------------------------------------

def sheet(m: Model, team: str, number: str | None = None) -> str:
    """One team's sheet: what to ask them and what to read back. For one number's walk, or for every number."""
    team = _team(m, team)
    near = set(walk.reach(m, number)) if number else set(m.notes)
    every = [item for item in items(m, team) if item.node in near]
    what = [item for item in every if item.keys == TEXT]
    asks = [item for item in every if not item.extra]
    more = [item for item in every if item.extra and item.keys != TEXT]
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
    def listed(rows: list[Item]) -> list[str]:
        return [f"{count}. {item.node} ({schema.WORDS[m.kind(item.node)].lower()}). {item.question}"
                for count, item in enumerate(rows, start=1)]

    if what:
        out += ["", f"## Say what each of these is ({len(what)})", "", *listed(what)]
    out += ["", f"## Ask ({len(asks)})", ""]
    out += listed(asks) or ["Nothing. Every question that goes to this team has an answer."]
    if more:
        out += ["", f"## Ask if there is time ({len(more)})", "",
                "The walk does not need these. A value, a date or a place that makes the map more use.", "", *listed(more)]
    out += ["", f"## Read back, and ask if it is right ({len(back)})", ""]
    if not back:
        out.append("Nothing. The team has confirmed every note about it.")
    for name in back:
        out += [f"### {name} ({schema.WORDS[m.kind(name)].lower()})", "", m.notes[name].first, ""]
        out += [f"- {question} {text}" for question, text in answers(m, name)]
        out += [f"- {m.said(name)}", ""]
    return "\n".join(out).rstrip() + "\n"
