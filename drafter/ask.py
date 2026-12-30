"""The request for one open question: the question, the form of its answer, and the documents cut into numbered pieces.

Nothing of a case's key is read here. A piece, a heading or a document's name that holds an address, a phone number or
what reads as a person is left out before anything is sent. That is a filter by pattern and no promise: a bare name
with no title in front of it is not seen.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from permeable import drafts, find, schema
from permeable.model import ADDRESS, Model, day

INSTRUCTIONS = (Path(__file__).resolve().parent / "instructions.md").read_text(encoding="utf-8")
LEFT_OUT = "(a piece was left out here)"
TABLE = "(a row of a table, which has no number and cannot be pointed at)"
NO_DATE = "no date"
MOST = 20000                                   # characters of one request. A longer one is not sent, and nothing is cut to fit


class NotAsked(ValueError):
    """Why no request is made for a question."""


@dataclass(frozen=True)
class Piece:
    number: int
    document: str
    heading: str
    text: str                                  # exactly as the document has it, so it can be the quote of a draft


def personal(text: str) -> bool:
    """What refusal 8 would turn away, found before the model is called."""
    return bool(ADDRESS.search(text)) or drafts._phone(text) or any(pattern.search(text) for pattern in drafts.PERSON)


def allowed(m: Model, asked) -> tuple[str, ...]:
    """The words or the note names a value has to be one of, or nothing when the form does not fix them."""
    kind = m.kind(asked.note)
    if asked.shape == "word":
        return tuple(schema.FIELDS[kind][asked.key])
    if asked.shape in ("link", "links"):
        kinds = schema.LINKS[kind][asked.key][0]
        return tuple(sorted(name for name in m.notes if m.kind(name) in kinds))
    return ()


def form(m: Model, asked) -> str:
    """The form the answer takes, in words, with what the model may choose from."""
    kind = m.kind(asked.note)
    if asked.shape == "number":
        units = drafts.UNITS.get((kind, asked.key), ())
        return (f"a JSON number, the count of {units[1]} only, with no unit and no quotation marks" if len(units) > 1
                else "a JSON number, with no unit and no quotation marks")
    if asked.shape == "word":
        return "one of these words, spelled exactly as here: " + ", ".join(allowed(m, asked))
    if asked.shape == "link":
        return "the name of one of these notes, exactly as here, with no brackets and no article: " + "; ".join(allowed(m, asked))
    if asked.shape == "links":
        return "a JSON array of one or several of these note names, each exactly as here: " + "; ".join(allowed(m, asked))
    if asked.shape == "list":
        return "a JSON array of the items, each in the words of the piece, with no list mark"
    return "text, in the words of the piece"


def age(m: Model, doc) -> str:
    """The date line of a document, with how many days it lies before the map's day, counted by code."""
    if not doc.on:
        return NO_DATE
    days = (m.today - day(doc.on)).days
    return f"{doc.on} ({days} days before the map's day)" if days >= 0 else f"{doc.on} (after the map's day)"


def pieces(m: Model, folder: Path) -> tuple[list[Piece], list[str]]:
    """Every piece of every document, numbered from 1 across them all, and the lines of the request that show them."""
    out, lines = [], []
    for doc in find.documents(folder, m):
        if personal(doc.name):
            lines += ["", "(a document was left out here)"]
            continue
        lines += ["", f"Document: {doc.name}", f"Date: {age(m, doc)}"]
        if not doc.text:
            lines.append(f"(this document could not be read: {doc.why_not})")
        last = None
        for heading, _, _, text in find.sentences(doc.text):
            if heading != last:
                lines.append("(a heading was left out here)" if personal(heading) else f"Heading: {heading}" if heading else "No heading")
                last = heading
            if text.lstrip().startswith("|"):
                gap = TABLE
            elif personal(text):
                gap = LEFT_OUT
            else:
                out.append(Piece(len(out) + 1, doc.name, heading, text))
                lines.append(f"[{out[-1].number}] {text}")
                continue
            if lines[-1] != gap:
                lines.append(gap)
    return out, lines


def request(m: Model, asked, folder: Path) -> tuple[str, list[Piece]]:
    """What the model is sent for one question, after the instructions, and the pieces it may point at."""
    limit = m.about.get("stale_after_days")
    if limit is None:
        raise NotAsked("the map does not say after how many days a document is old")
    numbered, lines = pieces(m, folder)
    head = [f"Note: {asked.note} (a note of kind {m.kind(asked.note)})",
            f"Property asked: {asked.key}",
            f"Question: {asked.text}",
            f"Form of the answer: {form(m, asked)}",
            f"The map's day: {m.today.isoformat()}",
            f"A document is old when its date is more than {limit} days before the map's day"]
    text = "\n".join([*head, *lines]) + "\n"
    if len(text) > MOST:
        raise NotAsked(f"the request would be {len(text)} characters, and the most is {MOST}")
    return text, numbered
