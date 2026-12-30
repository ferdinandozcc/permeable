"""What a model gave back, read strictly. One JSON object: no piece, or a piece by its number and a value in the form asked.

Anything else is unreadable, which is no candidate, and is counted apart. A code fence around a valid object is taken off,
and that is counted too. No value is repaired: text is not turned into a number, and a unit is not cut off.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from permeable import drafts

FENCE = re.compile(r"\A\s*```(?:json)?\s*\n(?P<body>.*?)\n\s*```\s*\Z", re.DOTALL)


@dataclass(frozen=True)
class Answer:
    piece: int | None = None                   # the number pointed at, or None
    value: object = None
    unreadable: str = ""                       # why the answer could not be read, when it could not
    fenced: bool = False                       # a code fence was taken off


def read(text: str, pieces: int, shape: str) -> Answer:
    fence = FENCE.match(text)
    body = fence.group("body") if fence else text
    fenced = bool(fence)
    try:
        raw = json.loads(body)
    except ValueError:
        return Answer(unreadable="it is not one JSON object", fenced=fenced)
    if not isinstance(raw, dict):
        return Answer(unreadable="it is not one JSON object", fenced=fenced)
    if set(raw) == {"piece"} and raw["piece"] is None:
        return Answer(fenced=fenced)
    if set(raw) != {"piece", "value"}:
        return Answer(unreadable="it holds something other than a piece and a value", fenced=fenced)
    number = raw["piece"]
    if not isinstance(number, int) or isinstance(number, bool) or not 1 <= number <= pieces:
        return Answer(unreadable="its piece is no number of a piece that was shown", fenced=fenced)
    if not drafts._fits(raw["value"], shape):
        return Answer(unreadable=f"its value is not in the form asked, {shape}", fenced=fenced)
    return Answer(number, raw["value"], fenced=fenced)
