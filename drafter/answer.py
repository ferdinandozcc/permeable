"""What a model gave back, read strictly. One JSON object: no piece, or a piece by its number and a value in the form asked.

Anything else is unreadable, which is no candidate, and is counted apart. A code fence around a valid object is taken off,
and that is counted too. No value is repaired: text is not turned into a number, a unit is not cut off, and a word or a
note name in other capitals is not put right.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from permeable import drafts

FENCE = re.compile(r"\A\s*```(?:json)?\s*(?P<body>\{.*\})\s*```\s*\Z", re.DOTALL | re.IGNORECASE)


@dataclass(frozen=True)
class Answer:
    piece: int | None = None                   # the number pointed at, or None
    value: object = None
    unreadable: str = ""                       # why the answer could not be read, when it could not
    fenced: bool = False                       # a code fence was taken off


def _once(pairs):
    if len({key for key, _ in pairs}) != len(pairs):
        raise ValueError("a key is there twice")
    return dict(pairs)


def _no(constant):
    raise ValueError(f"{constant} is no number")


def read(text: str, pieces: int, shape: str, allowed: tuple = ()) -> Answer:
    fence = FENCE.match(text)
    body = fence.group("body") if fence else text
    fenced = bool(fence)
    try:
        raw = json.loads(body, object_pairs_hook=_once, parse_constant=_no)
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
    value = raw["value"]
    if not drafts._fits(value, shape):
        return Answer(unreadable=f"its value is not in the form asked, {shape}", fenced=fenced)
    if allowed and not set(value if isinstance(value, list) else [value]) <= set(allowed):
        return Answer(unreadable="its value is not in the form asked, it is none of what was listed", fenced=fenced)
    return Answer(number, value, fenced=fenced)
