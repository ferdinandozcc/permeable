"""A map: every note in a folder, checked against the schema, with the links between them resolved."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from functools import cached_property
from pathlib import Path

from . import calc, schema
from .notes import Link, Note, read

ROOT = Path(__file__).resolve().parent.parent
MAP = ROOT / "map"
SKIP = ("Templates", "Canvases", "Sessions", "Drafts", ".obsidian")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
OPEN_TEXT = ("url", "expression")            # text that is not about people, so an @ in it is not an address
BANNED = '/\\:*?"<>|#^[]'


def day(text: str) -> date:
    return date.fromisoformat(text)


@dataclass
class Model:
    root: Path
    notes: dict[str, Note] = field(default_factory=dict)
    about: dict = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    fatal: list[str] = field(default_factory=list)                         # the map note itself cannot be read
    unread: dict[tuple[str, str], str] = field(default_factory=dict)       # (note, property) written, not readable
    dropped: dict[str, str] = field(default_factory=dict)                  # a note left out whole, with its path
    gone: dict[str, str] = field(default_factory=dict)                     # and why it was left out

    def kind(self, name: str) -> str:
        return self.notes[name].props.get("type", "")

    def get(self, name: str, key: str, default=None):
        return self.notes[name].props.get(key, default)

    def links(self, name: str, key: str) -> list[str]:
        """The notes this property points at, in the order written. Only notes that exist."""
        value = self.notes[name].props.get(key)
        items = value if isinstance(value, list) else [value]
        return [item.name for item in items if isinstance(item, Link) and item.name in self.notes]

    def one(self, name: str, key: str) -> str | None:
        found = self.links(name, key)
        return found[0] if found else None

    def of(self, kind: str) -> list[str]:
        return sorted(name for name in self.notes if self.kind(name) == kind)

    @cached_property
    def kpis(self) -> list[str]:
        """The numbers in the order their objectives list them, then any that no objective lists."""
        first = [o.name for o in self.about.get("objectives", []) if isinstance(o, Link) and o.name in self.notes]
        objectives = list(dict.fromkeys(first + self.of("objective")))
        listed = [k for objective in objectives for k in self.links(objective, "key_results")]
        return list(dict.fromkeys(listed + self.of("kpi")))

    def down(self, name: str) -> list[tuple[str, str]]:
        """Every (property, note) this note points at."""
        kind = self.kind(name)
        return [(key, target) for key in schema.LINKS.get(kind, {}) for target in self.links(name, key)]

    @cached_property
    def up(self) -> dict[str, list[tuple[str, str]]]:
        """For each note, every (property, note) that points at it."""
        found: dict[str, list[tuple[str, str]]] = {name: [] for name in self.notes}
        for name in sorted(self.notes):
            for key, target in self.down(name):
                found[target].append((key, name))
        return found

    def argued(self, name: str) -> bool:
        """Whether any line of a dispute was written in the note, readable or not."""
        return any(key in self.notes[name].props or (name, key) in self.unread for key in schema.DISPUTE)

    def standing(self, name: str) -> str:
        """Where a note stands with its team: confirmed, changed since, disputed, asked, or unconfirmed.

        A dispute stands until a later confirmation, and a change made on or after the day of a confirmation undoes it.
        On the same day the doubt wins, because calling a note confirmed when it is not is the worse mistake. The same
        holds for what could not be read: a dispute or a change whose day is unreadable still stands.
        """
        by, on = self.get(name, "confirmed_by"), self.get(name, "confirmed_on")
        if self.argued(name):
            disputed = self.get(name, "disputed_on")
            if not (by and on and disputed and on > disputed):       # only a confirmation known to be later ends a dispute
                return "disputed"
        if by and on:
            changed = self.get(name, "changed_on")
            return "changed" if (changed and changed >= on) or (name, "changed_on") in self.unread else "confirmed"
        return "asked" if self.get(name, "asked_on") else "unconfirmed"

    def confirmed(self, name: str) -> bool:
        return self.standing(name) == "confirmed"

    def said(self, name: str) -> str:
        """Where a note stands, in a sentence or two, for the page, the brief and the findings."""
        get = self.notes[name].props.get
        stands = self.standing(name)
        kept = f" Typed in a session, and the record is kept in {get('said_in')}." if get("said_in") else ""
        drafted = [str(entry) for entry in get("drafted_from") or []] if isinstance(get("drafted_from"), list) else []
        taken = (f" Taken from a draft and typed by nobody, {', '.join(drafted)}." if drafted else "")
        if stands == "confirmed":
            return f"Confirmed by the {get('confirmed_by')} on {get('confirmed_on')}.{kept}"
        if stands == "changed":
            when = f"on {get('changed_on')}" if get("changed_on") else "on a day that could not be read"
            return (f"Confirmed by the {get('confirmed_by')} on {get('confirmed_on')}, then changed {when}. "
                    "The team has not confirmed the change." + taken)
        if stands == "disputed":
            who, when, words = get("disputed_by"), get("disputed_on"), " ".join(str(get("dispute") or "").split())
            said = [f"Disputed{f' by the {who}' if who else ''}{f' on {when}' if when else ''}."]
            if not (who and when and words):
                said.append("Part of the dispute could not be read or was not written, so it stands until the team says otherwise.")
            about = [str(key) for key in get("dispute_about") or []]
            if about:
                said.append(f"It is about {about[0] if len(about) == 1 else ', '.join(about[:-1]) + ' and ' + about[-1]}.")
            if words:
                said.append("They say this. " + (words if len(words) <= schema.DISPUTE_SHOWN else words[:schema.DISPUTE_SHOWN].rstrip() + " [cut here]"))
            if when and get("confirmed_on") == when:
                said.append("A confirmation carries the same day, and the dispute stands.")
            if when and get("changed_on") and get("changed_on") > when:
                said.append(f"The note was changed on {get('changed_on')}, after the dispute.")
            return " ".join(said) + kept
        if any((name, key) in self.unread for key in ("confirmed_by", "confirmed_on")):
            return "A confirmation was written in this note and could not be read, so the note counts as not confirmed."
        if stands == "asked":
            return f"Put to the team on {get('asked_on')}. Nobody has confirmed it yet." + taken
        return "Nobody on the team has confirmed this note." + taken

    def proposed(self, name: str) -> bool:
        """A state on a note its team has not confirmed. Whoever wrote it, the team has not said it is right.

        The schema lets only work, data and teams carry a state. This does not check the kind again."""
        return bool(self.get(name, "rag")) and not self.confirmed(name)

    def state(self, name: str) -> str | None:
        """The state as a word for a line of text: `red`, or `red, proposed` when the team has not confirmed it."""
        rag = self.get(name, "rag")
        return f"{rag}, proposed" if rag and self.proposed(name) else rag

    def pairs(self, calculation: str) -> list[tuple[str, str]]:
        """Which figure each name in a calculation stands for. They pair by the order they are written in."""
        return list(zip(self.get(calculation, "names", []), self.links(calculation, "inputs"), strict=False))

    def set_aside(self) -> list[tuple[str, str]]:
        """Every (note, question) someone marked as not applying. A way to close a question without answering it."""
        asks = {(kind, key): ask.question for kind in schema.ASKS for ask in schema.asks(kind, self.about) for key in ask.keys}
        return [(name, asks.get((self.kind(name), key), key))
                for name in sorted(self.notes) for key in self.get(name, "does_not_apply", [])]

    def is_input(self, name: str) -> bool:
        return any(key == "inputs" for key, _ in self.up[name])

    # ---- numbers -------------------------------------------------------------------------------------------------

    def value(self, name: str) -> float | None:
        """What the map records for a figure, or what was published for a number."""
        return self.get(name, "value") if self.kind(name) == "figure" else self.get(name, "reported")

    def unit(self, name: str) -> str:
        return self.get(name, "unit", "")

    def shown(self, name: str) -> str | None:
        value = self.value(name)
        return None if value is None else calc.show(value, self.unit(name))

    def gives(self, calculation: str) -> float | None:
        """What a calculation gives from the figures the map records, or None when one of them has no value."""
        names = self.get(calculation, "names", [])
        inputs = self.links(calculation, "inputs")
        values = {n: self.value(i) for n, i in zip(names, inputs, strict=False)}
        if len(inputs) != len(names) or any(v is None for v in values.values()):
            return None
        try:
            found = calc.evaluate(self.get(calculation, "expression", ""), values)
        except (ValueError, KeyError, ZeroDivisionError, OverflowError):
            return None
        return found if abs(found) < float("inf") else None              # infinity and not-a-number are not values

    @property
    def today(self) -> date:
        """The day the map describes. Never the day the code runs, so the same map always gives the same answer."""
        return day(self.about["as_of"])


def _check_value(kind: object, value: object) -> str | None:
    if kind == "text":
        return None if isinstance(value, str) and value.strip() else "must be text"
    if kind == "number":
        return None if isinstance(value, (int, float)) and not isinstance(value, bool) else "must be a number"
    if kind == "flag":
        return None if isinstance(value, bool) else "must be true or false"
    if kind == "date":
        ok = isinstance(value, str) and DATE.match(value)
        try:
            ok = ok and bool(day(value))
        except ValueError:
            ok = False
        return None if ok else "must be a date written as 2026-09-30"
    if kind == "list":
        plain = isinstance(value, list) and all(isinstance(v, (str, int, float)) and not isinstance(v, bool) and str(v).strip()
                                                for v in value)
        return None if plain else "must be a list of words or numbers"
    if isinstance(kind, tuple):
        return None if value in kind else f"must be one of {', '.join(kind)}"
    return None


def _check(model: Model, note: Note) -> list[tuple[tuple[str, ...], str]]:
    """What is wrong with one note. Each problem comes with the properties it makes unreadable, if any.

    An unreadable property is left out of the map, so its question is open again and nothing is built on a guess.
    """
    said: list[tuple[tuple[str, ...], str]] = [((key,), f"{key} cannot be read: {why}") for key, why in note.bad.items()]
    said += [((), error) for error in note.errors]
    props = note.props
    kind = props["type"]
    if any(c in note.name for c in BANNED):
        said.append(((), "the file name has a character Obsidian does not allow in a link"))
    for key, value in props.items():
        if key.lower() in schema.FORBIDDEN:
            said.append(((key,), f"{key} is refused: a map holds teams and roles, never a person or a figure about one person"))
        elif key in schema.LINKS[kind]:
            kinds, many = schema.LINKS[kind][key]
            items = value if isinstance(value, list) else [value]
            if isinstance(value, list) and not many:
                said.append(((key,), f"{key} takes one link, not a list"))
            for item in items:
                if not isinstance(item, Link):
                    said.append(((key,), f"{key} must be a link written as \"[[Note name]]\""))
                elif item.name in model.dropped:
                    said.append(((key,), (f"{key} points at [[{item.name}]], a note that could not be read "
                                          f"({model.gone.get(item.name, 'it is left out')})")))
                elif item.name not in model.notes:
                    said.append(((key,), f"{key} points at [[{item.name}]], which is not a note in this map"))
                elif model.kind(item.name) not in kinds:
                    said.append(((key,), (f"{key} points at [[{item.name}]], which is a {model.kind(item.name)} "
                                          f"and must be a {' or a '.join(kinds)}")))
            named = [item.name for item in items if isinstance(item, Link)]
            if len(set(named)) != len(named):
                said.append(((key,), f"{key} names the same note twice"))
        elif key in schema.FIELDS[kind] or key in schema.COMMON:
            problem = _check_value({**schema.FIELDS[kind], **schema.COMMON}[key], value)
            if problem:
                said.append(((key,), f"{key} {problem}"))
            elif key not in (*OPEN_TEXT, "contact") and any("@" in str(v) for v in (value if isinstance(value, list) else [value])):
                said.append(((key,), f"{key} must not hold an address. A map names roles and the place to reach a team, never one person"))
        else:
            said.append(((key,), f"{key} is not a property of a {kind}"))
    for key in schema.REQUIRED.get(kind, ()):
        if key not in props:
            said.append(((), f"a {kind} needs {key}"))
    lost = {key for keys, _ in said for key in keys}
    signed = tuple(key for key in ("confirmed_by", "confirmed_on") if key in props)
    if len(signed) == 1:
        said.append((signed, "confirmed_by and confirmed_on go together"))
    elif lost & set(signed):                 # half a confirmation is no confirmation, whichever half could not be read
        said.append((signed, "confirmed_by and confirmed_on go together, and one of them could not be read"))
    as_of, on = model.about.get("as_of"), props.get("confirmed_on")
    if all(_check_value("date", d) is None for d in (as_of, on)) and on > as_of:
        said.append((signed, f"confirmed_on is {on}, after the day the map describes ({as_of})"))
    wait = props.get("shows_after_days")
    if isinstance(wait, (int, float)) and not isinstance(wait, bool) and (wait < 0 or wait != int(wait)):
        said.append((("shows_after_days",), "shows_after_days must be a whole number of days, 0 or more"))
    # A team's objection is never taken out of a note for a mistake in how it was written. What is wrong is said, the
    # readable lines stay, and the note stands as disputed. The same for a change. Only `asked_on` is left out, because
    # it changes one sentence and nothing else.
    argued = tuple(key for key in schema.DISPUTE if key in props)
    if 0 < len(argued) < 3:
        said.append(((), "disputed_by, disputed_on and dispute go together, so the dispute stands until the missing line is written"))
    for key, drop in (("disputed_on", ()), ("asked_on", ("asked_on",)), ("changed_on", ())):
        when = props.get(key)
        if all(_check_value("date", d) is None for d in (as_of, when)) and when > as_of:
            said.append((drop, f"{key} is {when}, after the day the map describes ({as_of})"))
    if isinstance(props.get("dispute"), str) and len(props["dispute"]) > schema.DISPUTE_SHOWN:
        said.append(((), f"dispute is longer than {schema.DISPUTE_SHOWN} characters, and only that much of it is shown"))
    about = props.get("dispute_about")
    for key in about if isinstance(about, list) else []:
        if key not in schema.keys(kind):
            said.append((("dispute_about",), f"dispute_about names {key}, which is not a property of a {kind}"))
    asked = {key for ask in schema.asks(kind, every=True) for key in ask.keys}
    aside = ("does_not_apply",)              # a list that closes questions is read whole or not at all
    for key in props.get("does_not_apply", []) if isinstance(props.get("does_not_apply"), list) else []:
        if key not in asked:
            said.append((aside, f"does_not_apply names {key}, which is not a question asked of a {kind}"))
        elif key in props:
            said.append((aside, f"{key} is answered and also listed under does_not_apply"))
    if "@" in str(props.get("contact", "")):
        said.append((("contact",), "contact must be a role, and channel the place to reach it, not a person's address"))
    if kind == "link" and isinstance(props.get("url"), str) and not props["url"].startswith("https://"):
        said.append((("url",), "url must start with https://"))
    if kind == "calculation" and isinstance(props.get("expression"), str) and isinstance(props.get("names"), list):
        names, inputs = [str(n) for n in props["names"]], props.get("inputs", [])
        off = ("expression",)                    # a calculation that does not add up is not worked out at all
        try:
            used = calc.names_in(props["expression"])
            if used - set(names):
                said.append((off, f"the expression uses {', '.join(sorted(used - set(names)))}, which names does not list"))
            if set(names) - used:
                said.append((off, f"names lists {', '.join(sorted(set(names) - used))}, which the expression never uses"))
        except ValueError as problem:
            said.append((off, str(problem)))
        pairing = ("names", "expression")        # which name stands for which figure is in doubt, so neither is used
        if isinstance(inputs, list) and inputs and len(inputs) != len(names):
            said.append((pairing, f"names has {len(names)} entries and inputs has {len(inputs)}, they go in pairs"))
        if len(set(names)) != len(names):
            said.append((pairing, "names repeats an entry"))
    return said


def load(root: Path = MAP) -> Model:
    """Read a map. Problems are collected, never raised, so one bad note does not hide the others.

    A property that cannot be read is left out, and the walk asks its question again. A note of no known kind is
    left out whole. Only the map note itself can stop a walk, and `fatal` says why.
    """
    model = Model(root=Path(root))
    same: dict[str, list[Note]] = {}
    abouts = []
    for path in sorted(model.root.rglob("*.md")):
        relative = path.relative_to(model.root)
        if set(relative.parts[:-1]) & set(SKIP):
            continue
        try:
            note = read(path, model.root)
        except (UnicodeError, OSError) as problem:            # one file a program cannot read stops nothing either
            model.problems.append(f"{relative.as_posix()}: the file cannot be read as text ({type(problem).__name__})")
            model.dropped[path.stem], model.gone[path.stem] = relative.as_posix(), "its file cannot be read as text"
            continue
        if ADDRESS.search(note.body):
            model.problems.append(f"{note.path}: the text holds an address, which is left out of everything shown")
            note.body = ADDRESS.sub("[address left out]", note.body)
        if note.props.get("type") == "map":
            abouts.append(note)
        else:
            same.setdefault(note.name, []).append(note)
    for name, found in same.items():
        if len(found) > 1:                                     # a link to that name could mean either, so it means neither
            model.problems += [f"{note.path}: another note is already called {name} ({found[0].path}), so neither is read"
                               for note in found[1:]]
            model.dropped[name], model.gone[name] = found[0].path, f"{len(found)} notes are called {name}"
        elif name not in model.dropped:
            model.notes[name] = found[0]
    if len(abouts) != 1:
        model.fatal.append(f"a map needs exactly one note with type: map, this one has {len(abouts)}")
    for about in abouts[:1]:
        model.about = dict(about.props, text=about.first, path=about.path)
        for key, kind in schema.ABOUT.items():
            problem = "is missing" if key not in about.props else _check_value(kind, about.props[key])
            if problem:
                model.fatal.append(f"{about.path}: {key} {problem}")
        model.problems += [f"{about.path}: {key} is not a property of the map note"
                           for key in about.props if key not in schema.ABOUT and key not in schema.ABOUT_OPTIONAL]
        for key in ("purpose", "short"):
            if key in about.props and _check_value("text", about.props[key]):
                model.problems.append(f"{about.path}: {key} must be text")
                model.about.pop(key)
        if "asks_who_decides" in about.props and _check_value("flag", about.props["asks_who_decides"]):
            model.problems.append(f"{about.path}: asks_who_decides must be true or false")
        model.problems += [f"{about.path}: {error}" for error in [*about.errors, *about.bad.values()]]
        listed = about.props.get("objectives")
        if "objectives" in about.props and not (isinstance(listed, list) and all(isinstance(i, Link) for i in listed)):
            model.problems.append(f"{about.path}: objectives must list objectives, as \"[[Note name]]\"")
    model.problems = model.fatal + model.problems
    for name in sorted(model.notes):
        note = model.notes[name]
        kind = note.props.get("type")
        if not isinstance(kind, str) or kind not in schema.LINKS or "type" in note.bad:
            model.dropped[name], model.gone[name] = note.path, "its type is not one a map has"
            model.problems += [f"{note.path}: {problem}" for problem in
                               [*note.errors, f"type must be one of {', '.join(schema.LINKS)}"]]
    for name in model.dropped:
        model.notes.pop(name, None)
    for name in sorted(model.notes):
        for keys, problem in _check(model, model.notes[name]):
            model.problems.append(f"{model.notes[name].path}: {problem}")
            model.unread.update({(name, key): problem for key in keys if (name, key) not in model.unread})
    for name, key in model.unread:
        model.notes[name].props.pop(key, None)
    listed = model.about.get("objectives")
    if isinstance(listed, list) and any(isinstance(item, Link) and (item.name not in model.notes or model.kind(item.name) != "objective")
                                        for item in listed):
        model.problems.append(f"{model.about['path']}: objectives must list objectives, as \"[[Note name]]\"")
    return model
