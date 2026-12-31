"""What the walk finds: the gaps, the conflicts and the weak points, each from a rule a person can read.

Every sentence here is built from the notes and from arithmetic on them. No model writes or ranks anything.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import calc, walk
from .model import Model, day

KINDS = {
    "open": ("Nobody has answered", "A question on the walk that no note answers."),
    "unread": ("Written and could not be read", ("An answer, or a whole note, that someone wrote and the map cannot use. "
                                                 "It is left out and never guessed.")),
    "unconfirmed": ("Not confirmed by the team", ("Someone wrote it down. Nobody on the team has said it is right, "
                                                  "or it was changed after they did.")),
    "disputed": ("Disputed by the team", "The team has read what is written about it and says it is wrong."),
    "two_ways": ("Counted more than one way", "The map holds two or more calculations for the same number."),
    "no_match": ("Published value does not follow", "No calculation in the map gives the value that was published."),
    "bottleneck": ("Possible bottlenecks", ("Two or more numbers rest on it. Its team says it is red or disputes that it is, "
                                            "nobody is named for it, or it is work with no state written. "
                                            "Counted from the links, not from how much passes through.")),
    "proposed": ("A state no team has confirmed", ("Two or more numbers rest on it, and the map gives it a state its team has not "
                                                   "confirmed. Until the team says, it counts neither as a bottleneck nor as in "
                                                   "good order.")),
    "by_hand": ("Kept by hand or in a sheet", "A person types the data, or the calculation lives in a sheet, on the way to a number."),
    "stale": ("Out of date", "The state or the value was written down a long time before the map."),
}


# Found only in a map that asks who decides about each piece of work. It is listed first there, because it is what such
# a map was written to find. In a map that does not ask, the kind is not shown at all: a row saying none would read as
# everything decided, when nobody was asked.
ASKED_KINDS = {
    "undecided": ("Nobody decides", ("A piece of work that names nobody who decides about it, in a map that asks. Each is also "
                                     "one of the questions nobody has answered, counted there too, and is listed here because "
                                     "it is what the map was written to find.")),
}


def kinds(m: Model) -> dict[str, tuple[str, str]]:
    """The kinds of finding a map shows, in the order to show them."""
    return {**ASKED_KINDS, **KINDS} if m.about.get("asks_who_decides") is True else dict(KINDS)


@dataclass(frozen=True)
class Finding:
    kind: str
    node: str
    text: str


def _and(items: list[str]) -> str:
    items = list(items)
    if not items:
        return ""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def open_questions(m: Model) -> list[Finding]:
    return [Finding("open", q.node, f"{q.question} {walk.whom(m, q.node).text}." + (
        f" An answer was written and could not be read. {q.unread[0].upper()}{q.unread[1:]}." if q.unread else ""))
            for q in walk.opens(m)]


def unread(m: Model) -> list[Finding]:
    """Everything that was written and left out. A question of the walk among them is also listed as open."""
    found = [Finding("unread", name, f"{name}. {why[0].upper()}{why[1:]}.") for (name, _), why in sorted(m.unread.items())]
    return found + [Finding("unread", "", f"{path} is left out whole, because {m.gone.get(name, 'it could not be read')}.")
                    for name, path in sorted(m.dropped.items())]


def _team_notes(m: Model) -> list[str]:
    return [name for name in sorted(m.notes) if m.kind(name) not in ("link", "objective")]


def unconfirmed(m: Model) -> list[Finding]:
    found = []
    for name in _team_notes(m):
        stands, get = m.standing(name), m.notes[name].props.get
        if stands == "unconfirmed":
            found.append(Finding("unconfirmed", name, f"Nobody on the team has confirmed {name}."))
        elif stands == "asked":
            found.append(Finding("unconfirmed", name, f"{name} was put to the team on {get('asked_on')}. Nobody has confirmed it yet."))
        elif stands == "changed":
            found.append(Finding("unconfirmed", name, f"{name} was changed on {get('changed_on')}, after the "
                                                      f"{get('confirmed_by')} confirmed it on {get('confirmed_on')}."))
    return found


def disputed(m: Model) -> list[Finding]:
    """Every note its team disputes, in the team's words. Any kind of note, so nothing a team said is hidden."""
    return [Finding("disputed", name, f"{name}. {m.said(name)}") for name in sorted(m.notes) if m.standing(name) == "disputed"]


def _settled(m: Model, name: str) -> str | None:
    """The state of a note, where the team's word is behind it: a state the team confirmed, or a red the team disputes.

    Any other state was written by someone and confirmed by nobody. It is evidence in neither direction, so it makes no
    bottleneck when it is red and clears nothing when it is green. `proposed_states` lists it.
    """
    rag = m.get(name, "rag")
    if rag and (m.confirmed(name) or (rag == "red" and m.standing(name) == "disputed")):
        return rag
    return None


def _red(m: Model, name: str) -> str:
    """How to say a red the team's word is behind: as a fact when the team confirmed it, as disputed when it argues."""
    return "is red" if m.confirmed(name) else "is red (disputed by the team)"


def two_ways(m: Model) -> list[Finding]:
    found = []
    for kpi in m.kpis:
        ways = m.links(kpi, "counted_by")
        if len(ways) < 2:
            continue
        unit = m.unit(kpi)
        gives = [(w, m.gives(w)) for w in ways]
        said = _and([f"{w} gives {calc.show(v, unit)}" if v is not None else f"{w} cannot be worked out" for w, v in gives])
        text = f"{kpi} is counted {len(ways)} ways. {said}."
        if len(ways) == 2:
            a, b = (dict(m.pairs(w)) for w in ways)
            apart = [(a[n], b[n]) for n in a if n in b and a[n] != b[n]]
            if apart:
                text += f" They part in {len(apart)} place{'s' if len(apart) != 1 else ''}."
                text += "".join(f" One reads {x} where the other reads {y}." for x, y in apart)
            elif not set(a.values()) & set(b.values()):
                text += " They read different figures altogether."
        values = [v for _, v in gives]
        if None not in values and all(calc.agrees(v, values[0]) for v in values):
            same = len({tuple(sorted(m.links(w, "inputs"))) for w in ways}) == 1
            text += (" They give the same value on this date and read the same figures." if same else
                     " They give the same value on this date. They do not read the same figures, so they can part later.")
        published = m.get(kpi, "reported")
        match = [w for w, v in gives if v is not None and published is not None and calc.agrees(v, published)]
        if len(match) == 1:
            text += f" The published value, {calc.show(published, unit)}, is the one {match[0]} gives."
        found.append(Finding("two_ways", kpi, text))
    return found


def no_match(m: Model) -> list[Finding]:
    found = []
    for kpi in m.kpis:
        published, unit = m.get(kpi, "reported"), m.unit(kpi)
        ways = m.links(kpi, "counted_by")
        gives = [(w, v) for w, v in [(w, m.gives(w)) for w in ways] if v is not None]
        if published is not None and ways and not gives:      # a published value with nothing that can be worked out behind it
            found.append(Finding("no_match", kpi, f"{kpi} is published as {calc.show(published, unit)}. No calculation in the "
                                                  "map can be worked out, so nothing here backs that value."))
        if published is None or not gives or any(calc.agrees(v, published) for _, v in gives):
            continue
        said = _and([f"{w} gives {calc.show(v, unit)}" for w, v in gives])
        found.append(Finding("no_match", kpi, f"{kpi} is published as {calc.show(published, unit)}. "
                                              f"No calculation in the map gives that. {said}."))
    return found


def bottlenecks(m: Model) -> list[Finding]:
    on, total, found = walk.rests(m), len(m.kpis), []
    for name in m.of("data") + m.of("work"):
        if len(on[name]) < 2:
            continue
        why = []
        if _settled(m, name) == "red":
            why.append(f"it {_red(m, name)}")
        if not m.one(name, "owned_by" if m.kind(name) == "data" else "done_by"):
            why.append("nobody owns it" if m.kind(name) == "data" else "nobody is named as doing it")
        if m.kind(name) == "work" and not m.get(name, "rag"):       # the walk asks work for its state, and data not
            why.append("nobody has said what state it is in")
        if why:
            found.append(Finding("bottleneck", name, f"{len(on[name])} of {total} numbers rest on {name}, and {_and(why)}."))
    return sorted(found, key=lambda f: (-len(on[f.node]), f.node))


def proposed_states(m: Model) -> list[Finding]:
    """A state on something two or more numbers rest on, which its team has not confirmed. Red first, never ranked as a fact."""
    on, total, found = walk.rests(m), len(m.kpis), []
    for name in m.of("data") + m.of("work"):
        rag = m.get(name, "rag")
        if len(on[name]) < 2 or not rag or _settled(m, name):
            continue
        get, stands = m.notes[name].props.get, m.standing(name)
        if stands == "disputed":
            how = "Its team disputes what is written about it."
        elif stands == "changed":
            how = "Its team confirmed the note, and the note was changed after that."
        elif not m.one(name, "owned_by" if m.kind(name) == "data" else "done_by"):
            how = "No team is named for it, so nobody could have confirmed that."
        elif stands == "asked":
            how = f"It was put to the team on {get('asked_on')}, and nobody has confirmed it yet."
        else:
            how = "Nobody on its team has confirmed that."
        found.append(Finding("proposed", name, f"{len(on[name])} of {total} numbers rest on {name}. The map says it is {rag}. {how}"))
    order = {"red": 0, "amber": 1, "green": 2}
    return sorted(found, key=lambda f: (order.get(m.get(f.node, "rag"), 3), -len(on[f.node]), f.node))


def by_hand(m: Model) -> list[Finding]:
    on, total, found = walk.rests(m), len(m.kpis), []
    for name in m.of("data"):
        if m.get(name, "updated") == "by hand" and on[name]:
            found.append(Finding("by_hand", name, f"{name} is updated by hand. {len(on[name])} of {total} numbers pass through it."))
    for name in m.of("calculation"):
        sheet = m.one(name, "done_in")
        if sheet and m.get(sheet, "kind") == "sheet" and on[name]:
            found.append(Finding("by_hand", name, f"{name} is worked out in a sheet, {sheet}."))
    return found


def stale(m: Model) -> list[Finding]:
    limit, found = m.about["stale_after_days"], []
    for name in m.of("team") + m.of("work"):
        written = m.get(name, "as_of")
        if written and (m.today - day(written)).days > limit:
            found.append(Finding("stale", name, f"The state of {name} was last written on {written}, "
                                                f"{(m.today - day(written)).days} days before this map."))
    for name in m.of("figure"):
        written = m.get(name, "as_of")
        if written and m.get(name, "value") is not None and (m.today - day(written)).days > limit:
            found.append(Finding("stale", name, f"The value of {name} was recorded on {written}, "
                                                f"{(m.today - day(written)).days} days before this map."))
    return found


def _decider(m: Model, name: str) -> str:
    """Where a piece of work stands on who decides: "named", "aside" when the question was closed as not applying, or "none".
    An answer that was written and could not be read is none, as it is for the walk."""
    if "decided_by" in m.notes[name].props and (name, "decided_by") not in m.unread:
        return "named"
    return "aside" if "decided_by" in m.get(name, "does_not_apply", []) else "none"


def undecided(m: Model) -> list[Finding]:
    """Work with no decider, in a map that asks. A question set aside as not applying is not found here."""
    if m.about.get("asks_who_decides") is not True:
        return []
    on, total, found = walk.rests(m), len(m.kpis), []
    for name in m.of("work"):
        if _decider(m, name) != "none":
            continue
        doers = m.links(name, "done_by")
        done = f"{_and(doers)} {'does' if len(doers) == 1 else 'do'} it" if doers else "nobody is named as doing it either"
        found.append(Finding("undecided", name, f"Nobody is named as deciding about {name}. {done[0].upper()}{done[1:]}, "
                                                f"and {len(on[name])} of {total} numbers rest on it."))
    return sorted(found, key=lambda f: (-len(on[f.node]), f.node))


def decided(m: Model) -> str | None:
    """What the links say about who decides the work of a map that asks, counted here from the same reading as the rule
    above. None for a map that does not ask. It says what a note points at and draws nothing from it: that a decider is
    not among the teams doing the work is a link that is absent, not a judgement of how the company is run."""
    if m.about.get("asks_who_decides") is not True or not m.of("work"):
        return None
    work = m.of("work")
    stands = {name: _decider(m, name) for name in work}
    none, aside = [n for n in work if stands[n] == "none"], [n for n in work if stands[n] == "aside"]
    apart = [(n, m.one(n, "decided_by")) for n in work if stands[n] == "named" and m.one(n, "decided_by") not in m.links(n, "done_by")]
    pieces = f"the {len(work)} pieces of work" if len(work) != 1 else "the one piece of work"
    said = f"Of {pieces}, " + (f"{len(none)} name{'s' if len(none) == 1 else ''} nobody who decides." if none else "none is left with nobody named who decides.")
    if aside:
        said += f" For {len(aside)} the question was closed as not applying."
    if apart:
        said += (f" {len(apart)} name{'s' if len(apart) == 1 else ''} a decider that is not among the teams doing the work "
                 f"({_and([f'{who} for {name}' for name, who in apart])}).")
    return said


RULES = (undecided, open_questions, unread, unconfirmed, disputed, two_ways, no_match, bottlenecks, proposed_states, by_hand, stale)


def every(m: Model) -> list[Finding]:
    return [finding for rule in RULES for finding in rule(m)]


def counts(m: Model) -> dict[str, int]:
    found = every(m)
    return {kind: sum(1 for f in found if f.kind == kind) for kind in KINDS}       # the kinds every map shows


# ---- who each number depends on --------------------------------------------------------------------------------------

def depends(m: Model) -> list[tuple[str, str | None, list[str]]]:
    """For each number: the team that answers for it, and every other team the walk passes."""
    found = []
    for kpi in m.kpis:
        owner = m.one(kpi, "owned_by")
        teams = sorted({n for n in walk.behind(m, kpi) if m.kind(n) == "team"} - {owner})
        found.append((kpi, owner, teams))
    return found


def moved(m: Model, figure: str) -> str | None:
    """How many pieces of work and how many teams move one figure."""
    works = m.links(figure, "moved_by")
    teams = {t for w in works for t in m.links(w, "done_by")}
    if len(works) < 2:
        return None
    return f"{len(works)} pieces of work across {len(teams)} team{'' if len(teams) == 1 else 's'} move this figure."


# ---- where someone could start building ------------------------------------------------------------------------------

@dataclass(frozen=True)
class Start:
    """What the map shows about starting with one piece of work. Three lists, and only the first one stops anything.

    `stops` is why no first conversation can begin: no team is named, or no named team can be reached. `agenda` is what
    that conversation should settle, an answer nobody gave or a description the team has not confirmed. `before` is what
    the map already shows would stand in the way of building, however the conversation goes.
    """
    work: str
    stops: tuple[str, ...]
    agenda: tuple[str, ...]
    before: tuple[str, ...]
    kpis: tuple[str, ...]

    @property
    def clear(self) -> bool:
        """The map names a team and how to reach it. A first conversation needs nothing more, and this says nothing more."""
        return not self.stops


# What no map can show. Every brief and every list of starts says so, in these words.
NOT_CHECKED = ("whether the data may be used for this, and how sensitive it is",
               "whether anyone has access, or a security review",
               "whether the team has the time, and whether it is the team's own priority",
               "whether employees or their representatives have to be told or asked first",
               "whether anything found about a team may be used in a decision about the people in it")


def start(m: Model, name: str) -> Start:
    """Whether a first conversation about this work can begin, what it should settle, and what stands before building.

    It checks the map. It permits nothing.
    """
    stops, agenda, before = [], [], []
    teams = m.links(name, "done_by")
    reached = [team for team in teams if m.get(team, "contact")]
    if not teams:
        stops.append("nobody is named as doing this work")
    for team in teams:
        if not m.get(team, "contact"):          # with another team to talk to this is a question for that talk, not a stop
            (agenda if reached else stops).append(f"{team} has no contact in the map")
    if m.standing(name) == "disputed":
        agenda.append("the team disputes this description")
    elif not m.confirmed(name):
        agenda.append("the team has not confirmed this description")
    for team in teams:
        tools = m.get(team, "ai_tools")
        if tools is None:
            agenda.append(f"nobody has said which AI tools {team} may use")
        elif not tools:                          # an answer, and a fact about building, so it is no question for the talk
            before.append(f"{team} has no approved AI tool")
    measures = m.links(name, "measured_by")
    if not measures:
        agenda.append("nobody has said how the work is measured, so a change could not be seen")
    for measure in measures:
        source = m.one(measure, "kept_in") if m.kind(measure) == "figure" else None
        if m.kind(measure) == "figure" and not source:
            agenda.append(f"nobody has said where {measure} is kept")
        elif source and m.get(source, "updated") == "by hand":
            before.append(f"its measure is kept by hand in {source}")
        elif source and m.get(source, "reach") in ("export", "file"):
            before.append(f"a program can read its measure only as {'an export' if m.get(source, 'reach') == 'export' else 'a file'} "
                          f"from {source}")
        elif source and not m.get(source, "reach"):
            agenda.append(f"nobody has said how a program could read {source}")
    if not m.one(name, "written_in"):
        agenda.append("nobody has said where the work is written down")
    for needed in m.links(name, "depends_on"):
        if _settled(m, needed) == "red":
            before.append(f"it depends on {needed}, which {_red(m, needed)}")
        elif m.get(needed, "rag") == "red":      # a red nobody confirmed is a question, never a fact
            agenda.append(f"it depends on {needed}, which the map says is red and no team has confirmed")
    return Start(name, tuple(stops), tuple(agenda), tuple(before), tuple(walk.rests(m)[name]))


def starts(m: Model) -> list[Start]:
    found = [start(m, name) for name in m.of("work")]
    return sorted(found, key=lambda s: (not s.clear, -len(s.kpis), len(s.agenda) + len(s.before), s.work))
