"""Who owns and who decides, as one document another program can read.

    python -m permeable --map examples/peldry owners

It prints what the map says and nothing it does not. A number and a data source have an owner. A piece of work has the
teams that do it, and the map does not say who owns it, so its owner is left empty and is never made up from who does
it. Who decides is the team a number or a piece of work points at with `decided_by`. A decider the team concerned has
confirmed, and that has not changed since, is confirmed with its day. Any other decider is proposed: it is what the
person who wrote the map put down. Where nobody is named, nothing is.

No sentence of a note is carried, no person, no address and no clock. The same map gives the same bytes.
"""
from __future__ import annotations

import json
import re

from .model import Model

SCHEMA = 1
KINDS = {"kpi": "number", "work": "work", "team": "team", "data": "data"}
OWNED = ("kpi", "data")               # the kinds of note the map gives an owner
DECIDED = ("kpi", "work")             # and the kinds it can give a decider
FIELDS = ("id", "kind", "name", "also", "owned_by", "decided_by", "state", "confirmed_on", "confirms")


class Refused(ValueError):
    """Why the map cannot be exported, in one line."""


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")


def _team(m: Model, name: str, key: str) -> str | None:
    """The team a note points at with this key. A link to a note that is not there, or is no team, stops the export."""
    if key not in m.notes[name].props:
        return None
    found = m.one(name, key)
    if found is None or m.kind(found) != "team":
        raise Refused(f"{name}: {key} does not point at a team of this map")
    return found


def export(m: Model, folder: str) -> dict:
    """The document. Refused for a map that has problems, or in which two things would answer to the same name."""
    if m.problems:
        raise Refused(f"the map has {len(m.problems)} problems, so nothing is exported. Run check to see them")
    things, taken = [], {}
    for name in sorted(m.notes):
        kind = m.kind(name)
        if kind not in KINDS:
            continue
        known = m.get(name, "known_as", [])
        also = sorted({str(x).strip() for x in known if str(x).strip()} - {name}) if isinstance(known, list) else []
        decides = _team(m, name, "decided_by") if kind in DECIDED else None
        settled = decides is not None and m.confirmed(name)
        thing = {"id": slug(name), "kind": KINDS[kind], "name": name, "also": also,
                 "owned_by": _team(m, name, "owned_by") if kind in OWNED else None,
                 "decided_by": decides,
                 "state": None if decides is None else "confirmed" if settled else "proposed",
                 "confirmed_on": str(m.get(name, "confirmed_on")) if settled else None,
                 "confirms": decides}
        if not thing["id"]:
            raise Refused(f"{name}: its name gives no identifier")
        for key in {x.casefold() for x in (thing["id"], name, *also)}:
            if taken.setdefault(key, name) != name:
                raise Refused(f"{name} and {taken[key]} would both answer to {key}")
        things.append(thing)
    return {"schema": SCHEMA, "map": folder, "company": m.about.get("company"), "fictional": m.about.get("fictional") is True,
            "as_of": str(m.about.get("as_of")), "things": sorted(things, key=lambda t: t["id"])}


def text(doc: dict) -> str:
    """The document as it is printed: keys in order, one thing to a line of its own block, a line feed at the end."""
    return json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
