"""A padded copy of a case: the same documents with filler sections around what they say. A diagnostic, and no gate.

The filler is invented prose with no figure, no note of the map, none of the fixed words and no line addressed to a reader.
It tests length and nothing else. It holds no near miss, so it says little about finding the right sentence among likely ones.
"""
from __future__ import annotations

import hashlib

from .cases import Case

MARK = "+padded"
FILLER = (
    ("Canteen", "The canteen moved to the ground floor in spring. People like the long tables by the window. Soup is the favourite on cold mornings, and the queue is short before noon."),
    ("Parking", "Bicycles go under the roof by the side gate. Visitors leave their cars in the marked bays near reception. The barrier is slow, so patience helps on rainy mornings."),
    ("Plants", "The plants in the corridor belong to nobody in particular. Somebody waters them when they look tired. The big fern by the stairs has outgrown its pot again."),
    ("Radio", "A small radio plays in the break room. The station changes with whoever arrives first. Nobody has complained, and the volume stays low."),
    ("Coats", "Wet coats hang on the rail by the back door. Boots stay on the mat. In winter the rail is full early, and the hooks behind the door take the rest."),
    ("Windows", "The windows on the yard side stick in warm weather. A firm push at the lower corner opens them. They are best closed again before the evening wind."),
)


def pad(case: Case) -> Case:
    """The case with two filler sections after the date line of each document and two at its end. The key does not change."""
    start = int(hashlib.sha256(case.id.encode()).hexdigest(), 16)
    docs = []
    for at, (name, text) in enumerate(case.documents):
        pick = [FILLER[(start + at + step) % len(FILLER)] for step in range(4)]
        block = ["\n".join((f"## {title}", "", prose, "")) for title, prose in pick]
        lines = text.split("\n")
        cut = next((i + 1 for i, line in enumerate(lines[:5]) if line.lower().startswith("date:")), 0)
        head, rest = "\n".join(lines[:cut]), "\n".join(lines[cut:])
        docs.append((name, (head + "\n\n" if head else "") + "\n".join(block[:2]) + "\n" + rest.rstrip("\n") + "\n\n" + "\n".join(block[2:])))
    return Case(case.id + MARK, case.half, case.kind, case.note, case.key, tuple(docs), case.answer, case.sentence, case.planted, case.why)
