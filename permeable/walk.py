"""The walk: start at a number and go back, one question at a time, to the data, the work and the team behind it.

Where the map has no answer the walk does not stop quietly. The missing answer becomes an open question, with the
person who can answer it, and it is drawn in the picture as a gap.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import calc, schema
from .model import Model

CARD_W, CARD_H, GAP = 132, 62, 12
BAND_H, GUTTER, PAD = 104, 168, 24
TOP_H = 126                                 # the surface band is taller: it names the objectives above the numbers


@dataclass(frozen=True)
class Open:
    """A question the walk asks that the map does not answer."""
    node: str
    keys: tuple[str, ...]
    step: int
    question: str
    band: int | None
    unread: str = ""             # an answer was written and could not be read: what `check` says about it


@dataclass(frozen=True)
class Whom:
    """Who can answer a question about a note."""
    team: str | None
    who: str | None
    channel: str | None
    stand_in: bool = False       # the team has no contact, so this is the role it reports to and not an answer

    @property
    def text(self) -> str:
        if not self.who:
            return "Nobody to ask yet"
        if self.stand_in:
            return f"Ask the {self.who}, the role {self.team} reports to, since the team has no contact yet"
        return f"Ask the {self.who}" + (f" in {self.channel}" if self.channel else "")


def opens(m: Model) -> list[Open]:
    """Every question no note answers, in the order of the notes."""
    found = []
    for name in sorted(m.notes):
        kind, props = m.kind(name), m.notes[name].props
        aside = props.get("does_not_apply", [])
        # A question is closed only when the note says so and wrote no answer to it. An answer that was written and
        # could not be read opens the question again, whatever the note says about it not applying.
        skipped = {key for key in aside if (name, key) not in m.unread} if isinstance(aside, list) else set()
        first = min((ask.step for ask in schema.asks(kind, m.about)), default=4)
        found += [Open(name, (key,), first, schema.NEEDS[key], None, m.unread.get((name, key), ""))
                  for key in schema.REQUIRED.get(kind, ()) if key not in props]      # what the note cannot do without
        for ask in schema.asks(kind, m.about):
            if ask.inputs_only and not m.is_input(name):
                continue
            asked = [key for key in ask.keys if key not in skipped]      # one half set aside does not close the other half
            if not asked:
                continue
            answered = all(key in props and (props[key] != [] or key not in schema.LINKS[kind]) for key in asked)
            if not answered:
                why = next((m.unread[(name, key)] for key in ask.keys if (name, key) in m.unread), "")
                found.append(Open(name, ask.keys, ask.step, ask.question, ask.band, why))
    return found


def own_team(m: Model, name: str) -> str | None:
    if m.kind(name) == "team":
        return name
    for key in ("done_by", "owned_by", "used_by"):
        team = m.one(name, key)
        if team:
            return team
    return None


def whom(m: Model, name: str) -> Whom:
    """The contact of the team this note belongs to, or of the nearest note above it that has a team."""
    team, seen, queue = own_team(m, name), {name}, [name]
    while team is None and queue:
        current = queue.pop(0)
        for _, parent in m.up[current]:
            if parent not in seen:
                seen.add(parent)
                queue.append(parent)
                team = team or own_team(m, parent)
    if team is None:
        return Whom(None, None, None)
    if m.get(team, "contact"):
        return Whom(team, m.get(team, "contact"), m.get(team, "channel"))
    return Whom(team, m.get(team, "reports_to"), None, stand_in=True)


def reach(m: Model, start: str) -> list[str]:
    """Every note the walk passes on the way back from this one, the start included."""
    seen, queue = [start], [start]
    while queue:
        for _, target in m.down(queue.pop(0)):
            if target not in seen:
                seen.append(target)
                queue.append(target)
    return seen


CAUSE = ("counted_by", "inputs", "moved_by", "depends_on", "kept_in")


def behind(m: Model, start: str) -> list[str]:
    """What a number comes from: its calculations, their figures, where those are kept, the work that moves them and
    what that work depends on. Anything else those notes point at (a team, a link, a measure of the work) is on the
    walk and is not walked further. A measure of a piece of work is not a cause of the number, and following it would
    count the work behind one number as work behind another."""
    seen, queue, beside = [start], [start], []
    while queue:
        for key, target in m.down(queue.pop(0)):
            if key in CAUSE and target not in seen:
                seen.append(target)
                queue.append(target)
            elif key not in CAUSE and target not in beside:
                beside.append(target)
    return seen + [name for name in beside if name not in seen]


def lag(m: Model, kpi: str) -> str:
    """What each piece of work behind a number says about how long it takes to show. Nothing is estimated or added up.

    The quickest and the slowest answer are repeated as answers. They are no window on when the number can move, since
    one piece of work can wait on another, and the sentence says so.
    """
    works = [n for n in behind(m, kpi) if m.kind(n) == "work" and "shows_after_days" not in m.get(n, "does_not_apply", [])]
    days = sorted(wait for wait in (m.get(n, "shows_after_days") for n in works) if wait is not None)
    unread = sum((n, "shows_after_days") in m.unread for n in works)
    unsaid = len(works) - len(days) - unread
    lost = (f" {unread} piece{'' if unread == 1 else 's'} of work wrote a time that could not be read." if unread else "")
    if not days:
        if not works:
            return ""
        return ("Nobody has said how long the work behind it takes to show." if unsaid == len(works)
                else "No time the work behind it takes to show could be read." + lost
                + (f" {unsaid} piece{'' if unsaid == 1 else 's'} of work {'has' if unsaid == 1 else 'have'} not said." if unsaid else ""))
    if days[0] == days[-1]:
        said = (f"Each piece of work behind it that gave a time says it shows after {calc.span(days[0])}." if len(days) > 1
                else f"The one piece of work behind it that gave a time says it shows after {calc.span(days[0])}.")
    else:
        said = (f"Of the work behind it, the quickest piece says it shows after {calc.span(days[0])} and the slowest after "
                f"{calc.span(days[-1])}. The map does not add these up, and one piece of work can wait on another.")
    if unsaid:
        said += f" {unsaid} piece{'' if unsaid == 1 else 's'} of work {'has' if unsaid == 1 else 'have'} not said."
    return said + lost


def rests(m: Model) -> dict[str, list[str]]:
    """For each note, the numbers that rest on it. Worked out once for a map, every rule and brief asks for it."""
    if "rests" in m.__dict__:
        return m.__dict__["rests"]
    found: dict[str, list[str]] = m.__dict__.setdefault("rests", {name: [] for name in m.notes})
    for kpi in m.kpis:
        for name in behind(m, kpi):
            found[name].append(kpi)
    return found


def depth(m: Model) -> dict[str, int]:
    """How many links each note is from the nearest number."""
    found = {kpi: 0 for kpi in m.kpis}
    queue = list(m.kpis)
    while queue:
        current = queue.pop(0)
        for _, target in m.down(current):
            if target not in found:
                found[target] = found[current] + 1
                queue.append(target)
    return found


def next_steps(m: Model) -> list[tuple[Whom, list[Open]]]:
    """The open questions, nearest a number first, grouped by the person who can answer them."""
    far, on = depth(m), rests(m)
    ordered = sorted(opens(m), key=lambda o: (far.get(o.node, 99), -len(on[o.node]), o.node, o.step))
    groups: dict[tuple, list[Open]] = {}
    people: dict[tuple, Whom] = {}
    for question in ordered:
        person = whom(m, question.node)
        key = (person.who, person.channel)
        groups.setdefault(key, []).append(question)
        people.setdefault(key, person)
    return [(people[key], groups[key]) for key in groups]


# ---- the picture of one walk -----------------------------------------------------------------------------------------

@dataclass
class Ladder:
    kpi: str
    bands: list[list[str]] = field(default_factory=lambda: [[] for _ in schema.BANDS])
    edges: list[tuple[str, str, str]] = field(default_factory=list)       # (from, to, "down" or "dep")
    stubs: dict[str, Open] = field(default_factory=dict)                  # stub id -> the question it stands for
    refs: dict[str, str] = field(default_factory=dict)                    # card id -> another number it stands for
    place: dict[str, int] = field(default_factory=dict)                   # note or stub id -> band
    xy: dict[str, tuple[int, int]] = field(default_factory=dict)          # note or stub id -> top left corner
    width: int = 0
    height: int = 0

    def has(self, name: str) -> bool:
        return name in self.place


def ladder(m: Model, kpi: str, columns: int = 0) -> Ladder:
    """One number's walk laid out in bands: which note sits in which layer, what joins them, and where the gaps are.

    `columns` makes the picture at least that many cards wide, so every walk of one map can share a width.
    """
    walk = Ladder(kpi)
    done: set[str] = set()

    def put(name: str, band: int) -> None:
        if name not in walk.place:
            walk.place[name] = band
            walk.bands[band].append(name)

    def join(a: str, b: str, how: str = "down") -> None:
        if (a, b, how) not in walk.edges:
            walk.edges.append((a, b, how))

    def other(number: str) -> str:
        """A number met on the way down is a card of its own, so the surface stays clean."""
        walk.refs["^" + number] = number
        return "^" + number

    def data(name: str) -> None:
        for team in m.links(name, "owned_by"):
            put(team, 6)
            join(name, team)

    def figure(name: str) -> None:
        for source in m.links(name, "kept_in"):
            put(source, 5)
            join(name, source)
            data(source)

    def work(name: str) -> None:
        if name in done:
            return
        done.add(name)
        for team in m.links(name, "done_by"):
            put(team, 6)
            join(name, team)
        for measure in m.links(name, "measured_by"):
            card = measure if m.kind(measure) == "figure" else other(measure)
            put(card, 4)
            join(name, card)
            if m.kind(measure) == "figure":
                figure(measure)
        for needed in m.links(name, "depends_on"):
            if m.kind(needed) == "work":
                put(needed, 3)
                join(name, needed, "dep")
                work(needed)
            else:
                put(needed, 5)
                join(name, needed, "dep")
                data(needed)

    for number in m.kpis:                     # every number sits at the surface, the walked one among them
        put(number, 0)
    for calculation in m.links(kpi, "counted_by"):
        put(calculation, 1)
        join(kpi, calculation)
        for item in m.links(calculation, "inputs"):
            card = item if m.kind(item) == "figure" else other(item)
            put(card, 2)
            join(calculation, card)
            if m.kind(item) == "figure":
                figure(item)
                for moved in m.links(item, "moved_by"):
                    put(moved, 3)
                    join(item, moved)
                    work(moved)

    walked = {kpi} | {b for _, b, _ in walk.edges}
    for question in opens(m):
        if question.node in walked and question.band is not None:
            stub = f"?{question.node}?{question.keys[0]}"
            walk.stubs[stub] = question
            put(stub, question.band)
            join(question.node, stub)
    _arrange(walk, columns)
    return walk


def _arrange(walk: Ladder, columns: int = 0) -> None:
    """Order each band so a note sits under the notes that lead to it, then give every note its place."""
    most = max(columns, *(len(band) for band in walk.bands))
    pitch = CARD_W + GAP
    area = most * pitch - GAP
    centre = GUTTER + area / 2

    def spread(band: list[str]) -> dict[str, float]:
        return {name: (i - (len(band) - 1) / 2) * pitch for i, name in enumerate(band)}

    at: dict[str, float] = {}
    first: dict[str, int] = {}
    for band in walk.bands:
        at.update(spread(band))
        first.update({name: i for i, name in enumerate(band)})     # as written in the notes, to settle a tie
    for _ in range(6):
        for index in range(1, len(walk.bands)):
            band = walk.bands[index]

            def pull(name: str, index: int = index) -> float:
                above = [at[a] for a, b, how in walk.edges if b == name and walk.place[a] < index]
                beside = [at[a] + pitch * 0.45 for a, b, how in walk.edges if b == name and how == "dep"
                          and walk.place[a] == index]
                pulls = above + beside
                return sum(pulls) / len(pulls) if pulls else at[name]

            band.sort(key=lambda name: (round(pull(name), 3), first[name]))
            at.update(spread(band))
    y = 0
    for index, band in enumerate(walk.bands):
        tall = TOP_H if index == 0 else BAND_H
        for name in band:
            walk.xy[name] = (round(centre + at[name] - CARD_W / 2), y + tall - CARD_H - 20)
        y += tall
    walk.width, walk.height = round(GUTTER + area + PAD), y


def chain(walk: Ladder, name: str) -> set[str]:
    """A note, everything above it and everything below it on this walk."""
    found = {name}
    for forward in (True, False):
        queue = [name]
        while queue:
            current = queue.pop()
            for a, b, _ in walk.edges:
                step = b if forward and a == current else a if not forward and b == current else None
                if step and step not in found:
                    found.add(step)
                    queue.append(step)
    return found


# ---- the walk as text ------------------------------------------------------------------------------------------------

def line(m: Model, name: str) -> tuple[str, str]:
    """The short note under a name: a value for a figure, a state for work, a contact for a team."""
    kind = m.kind(name)
    if kind == "kpi":
        return m.shown(name) or _or(m, name, ("reported",), "no value"), _target(m, name)
    if kind == "calculation":
        gives = m.gives(name)
        lost = _or(m, name, ("expression", "names", "inputs"), "")
        return ("gives " + calc.show(gives, _unit_of(m, name))) if gives is not None else (
            "cannot be worked out" + (f", {lost}" if lost else "")), m.one(name, "used_by") or "nobody named"
    if kind == "figure":
        return m.shown(name) or _or(m, name, ("value",), "no value recorded"), ""
    if kind == "work":
        return m.state(name) or _or(m, name, ("rag",), "state unknown"), (
            ", ".join(m.links(name, "done_by")) or _or(m, name, ("done_by",), "nobody named"))
    if kind == "data":
        return m.get(name, "updated") or _or(m, name, ("updated",), "unknown"), (
            m.one(name, "owned_by") or _or(m, name, ("owned_by",), "nobody owns it"))
    if kind == "team":
        reach_them = ", ".join(part for part in (m.get(name, "contact"), m.get(name, "channel")) if part)
        return m.state(name) or _or(m, name, ("rag",), "state unknown"), (
            reach_them or _or(m, name, ("contact", "channel"), "no contact"))
    return "", ""


def _or(m: Model, name: str, keys: tuple[str, ...], nothing: str) -> str:
    """What to print where a value is missing: that nobody wrote one, or that one was written and could not be read."""
    lost = [key for key in keys if (name, key) in m.unread]
    return f"{_and(lost)} written, could not be read" if lost else nothing


def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _target(m: Model, name: str) -> str:
    target = m.get(name, "target")
    return f"target {calc.show(target, m.unit(name))}" if target is not None else _or(m, name, ("target",), "target not set")


def _unit_of(m: Model, calculation: str) -> str:
    """A calculation gives its value in the unit of the number it counts."""
    for key, parent in m.up[calculation]:
        if key == "counted_by":
            return m.unit(parent)
    return ""


def text(m: Model, kpi: str) -> str:
    """One number's walk for a terminal."""
    walk = ladder(m, kpi)
    target, baseline, now = m.get(kpi, "target"), m.get(kpi, "baseline"), m.get(kpi, "reported")
    out = [kpi]
    place = m.one(kpi, "published_in")
    said = f"  published as {m.shown(kpi)}" + (f" in {place}" if place else "") if now is not None else (
        "  " + _or(m, kpi, ("reported",), "no value published"))
    out.append(f"{said}, {_target(m, kpi)}")
    if None not in (baseline, now) and calc.way(baseline, target, now) is not None:
        out.append(f"  {calc.way(baseline, target, now)} % of the way from {calc.show(baseline, m.unit(kpi))}")
    out.append(f"  answered for by {m.one(kpi, 'owned_by') or 'nobody named'}"
               + (f", decided by {m.one(kpi, 'decided_by')}" if m.one(kpi, "decided_by") else ""))
    if lag(m, kpi):
        out.append(f"  {lag(m, kpi)}")
    wide = max([len(n) for n in walk.place if n not in walk.stubs and walk.place[n] > 0] + [20]) + 2
    real = {n for n in walk.place if n in m.notes and (walk.place[n] > 0 or n == kpi)}
    for index in range(1, len(schema.BANDS)):
        names = [n for n in walk.bands[index] if n in walk.place]
        if not names:
            continue
        out += ["", f"  {schema.BANDS[index]}"]
        for name in names:
            if name in walk.stubs:
                question = walk.stubs[name]
                out.append(f"    ?  {question.question}  ({question.node})")
            elif name in walk.refs:
                number = walk.refs[name]
                out.append(f"    {number:<{wide}}{m.shown(number) or 'no value':<18}another number".rstrip())
            else:
                first, second = line(m, name)
                out.append(f"    {name:<{wide}}{first + ' ':<18}{second}".rstrip())
    asked = [q for q in opens(m) if q.node in real]
    out.append("")
    if asked:
        far = depth(m)
        nearest = min(asked, key=lambda q: (far.get(q.node, 99), q.node, q.step))
        many = f"{len(asked)} questions on this walk have no answer" if len(asked) > 1 else "1 question on this walk has no answer"
        out.append(f"  {many}. The nearest one is about {nearest.node}.")
        out.append(f"  {whom(m, nearest.node).text}. {nearest.question}")
        drawn = len(walk.stubs)
        if drawn < len(asked):
            out.append(f"  {drawn} of them {'is' if drawn == 1 else 'are'} drawn above with a question mark. The other "
                       f"{len(asked) - drawn} are about a note already drawn, and `next` lists them all.")
    else:
        out.append("  Every question on this walk has an answer.")
    lost = sorted((name, key) for name, key in m.unread if name in real)
    if lost:
        out.append(f"  {len(lost)} written answer{' on this walk was' if len(lost) == 1 else 's on this walk were'} left out "
                   "because the map could not read "
                   f"{'it' if len(lost) == 1 else 'them'}. `check` says why, and `found` lists {'it' if len(lost) == 1 else 'them'}.")
    return "\n".join(out)
