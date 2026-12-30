"""The request for one open question: the question, the form of its answer, and the documents cut into numbered pieces.

Nothing of a case's key is read here. A piece that holds an address, a phone number or a person is left out before
anything is sent, and the request says a piece was left out.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from permeable import drafts, find, schema
from permeable.model import ADDRESS, Model

INSTRUCTIONS = (Path(__file__).resolve().parent / "instructions.md").read_text(encoding="utf-8")
LEFT_OUT = "(a piece was left out here, because it holds an address, a phone number or a person)"
NO_DATE = "no date"


@dataclass(frozen=True)
class Piece:
    number: int
    document: str
    heading: str
    text: str                                  # exactly as the document has it, so it can be the quote of a draft


def personal(text: str) -> bool:
    """What refusal 8 would turn away, found before the model is called."""
    return bool(ADDRESS.search(text)) or drafts._phone(text) or any(pattern.search(text) for pattern in drafts.PERSON)


def form(m: Model, asked) -> str:
    """The form the answer takes, in words, with what the model may choose from."""
    kind = m.kind(asked.note)
    if asked.shape == "number":
        units = drafts.UNITS.get((kind, asked.key), ())
        return f"a number of {units[1]}" if len(units) > 1 else "a number"
    if asked.shape == "word":
        return "a word, one of: " + ", ".join(schema.FIELDS[kind][asked.key])
    if asked.shape in ("link", "links"):
        kinds = schema.LINKS[kind][asked.key][0]
        names = sorted(name for name in m.notes if m.kind(name) in kinds)
        many = "links, one or several of these notes" if asked.shape == "links" else "a link, one of these notes"
        return f"{many}: " + "; ".join(names)
    return "a list" if asked.shape == "list" else "text"


def pieces(m: Model, folder: Path) -> tuple[list[Piece], list[str]]:
    """Every piece of every document, numbered from 1 across them all, and the lines of the request that show them."""
    out, lines = [], []
    for doc in find.documents(folder, m):
        lines += ["", f"Document: {doc.name}", f"Date: {doc.on or NO_DATE}"]
        last = None
        for heading, _, _, text in find.sentences(doc.text):
            if heading != last:
                lines.append(f"Heading: {heading}" if heading else "No heading")
                last = heading
            if personal(text):
                lines.append(LEFT_OUT)
                continue
            out.append(Piece(len(out) + 1, doc.name, heading, text))
            lines.append(f"[{out[-1].number}] {text}")
    return out, lines


def request(m: Model, asked, folder: Path) -> tuple[str, list[Piece]]:
    """What the model is sent for one question, after the instructions, and the pieces it may point at."""
    numbered, lines = pieces(m, folder)
    head = [f"Note: {asked.note} (a note of kind {m.kind(asked.note)})",
            f"Property asked: {asked.key}",
            f"Question: {asked.text}",
            f"Form of the answer: {form(m, asked)}",
            f"The map's day: {m.today.isoformat()}",
            f"A document is old after {m.about.get('stale_after_days')} days"]
    return "\n".join([*head, *lines]) + "\n", numbered
