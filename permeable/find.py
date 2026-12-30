"""Sentences in a team's own documents that may hold the answer to an open question. It proposes no answer.

Plain code and no model. For each open question of a kind it knows how to look for, it shows the sentences that name the
note and carry a cue for the question, with the document, its day and where the sentence sits. A person reads them and
types the answer in a session, as before. Nothing is written into the map.

What it will not look for, because a document is no place to take them from: who owns something, who does the work, who
decides, who to contact, and what state something is in. Those are a team's to say.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import walk
from .model import ADDRESS, Model, day

# (kind of note, property) -> what a sentence must hold besides the note's name. A pattern is searched in lower case.
CUES: dict[tuple[str, str], str] = {
    ("calculation", "done_in"): r"\b(worked out|calculated|computed|counted|workbook|sheet|dashboard|report)\b",
    ("work", "measured_by"): r"\b(measured|measure|tracked|counted|scored)\b",
    ("work", "written_in"): r"\b(written|documented|described|runbook|guide|procedure|playbook|specification|handbook)\b",
    ("work", "shows_after_days"): r"\b\d+\s*(day|week|month)s?\b",
    ("data", "access"): r"\b(access|request|requested|permission|read role|log in)\b",
    ("data", "updated"): r"\b(updated|refreshed|nightly|hourly|daily|weekly|live)\b",
    ("team", "ai_tools"): r"\b(ai|assistant|copilot|model)\b",
    ("team", "skills"): r"\b(skills?|trained|training|certified|experience)\b",
}
SHOWN = 3                                      # sentences shown for one question, the best first
DATE = re.compile(r"^date:\s*(\S.*?)\s*$", re.IGNORECASE)
# A sentence ends at . ! or ? when a space and then a capital, a digit or an opening mark follows. So 12.5, an address and
# "p. ej." end nothing, and neither does "i.e. 1 week". "Dr. Lee" does, and the sentence is then shown in two parts.
END = re.compile(r"(?<!\bi\.e)(?<!\be\.g)(?<!\bapprox)(?<!\bp\. ej)[.!?]+(?=\s+[A-ZÁÉÍÓÚÑÜ0-9¿¡\"'(\[])\s*")
REMOVED = "[address removed]"


@dataclass(frozen=True)
class Document:
    name: str
    text: str
    sha256: str                                # of the file's bytes, so a changed document is known as changed
    on: str | None                             # the day written at its top, as 2026-10-26
    why_not: str = ""                          # why it was not searched, if it was not


@dataclass(frozen=True)
class Hit:
    node: str
    key: str
    document: str
    on: str
    heading: str
    start: int                                 # where the sentence sits in the document, in characters
    end: int
    text: str                                  # the sentence, with any address taken out
    old: bool                                  # the document is older than the map's own limit


@dataclass
class Found:
    asked: list = field(default_factory=list)          # every open question of a kind the finder looks for
    hits: dict = field(default_factory=dict)           # (note, property) -> sentences, the best first
    documents: list = field(default_factory=list)
    left: int = 0                                      # open questions of a kind it does not look for


def documents(folder: Path, m: Model) -> list[Document]:
    """Every text file in the folder. One with no day at its top, an unreadable day or a day after the map's is not searched."""
    out = []
    for path in sorted(p for p in folder.rglob("*") if p.suffix.lower() in (".md", ".txt") and p.is_file()):
        raw = path.read_bytes()
        name, sha = path.relative_to(folder).as_posix(), hashlib.sha256(raw).hexdigest()
        try:
            text = raw.decode("utf-8-sig").replace("\r\n", "\n")
        except UnicodeDecodeError:
            out.append(Document(name, "", sha, None, "it is not UTF-8 text"))
            continue
        said = next((DATE.match(line).group(1) for line in text.split("\n")[:5] if DATE.match(line)), None)
        why = ""
        if said is None:
            why = "it has no day at its top"
        else:
            try:
                if day(said) > m.today:
                    why = f"its day, {said}, is after the map's"
            except ValueError:
                why, said = f"its day, {said}, cannot be read", None
        out.append(Document(name, text, sha, said, why))
    return out


def sentences(text: str):
    """(heading above, start, end, sentence). A list item is one sentence. A heading is context and never a sentence."""
    heading, at = "", 0
    for line in text.split("\n"):
        start, at = at, at + len(line) + 1
        body = line.strip()
        if not body or DATE.match(body):
            continue
        if body.startswith("#"):
            heading = body.lstrip("#").strip()
            continue
        offset = start + line.index(body)
        if body[:2] in ("- ", "* "):
            yield heading, offset, offset + len(body), body
            continue
        begin = 0
        for stop in [*(match.end() for match in END.finditer(body)), len(body)]:      # a full stop inside a word ends nothing
            piece = body[begin:stop].strip()
            if piece:
                at_ = offset + begin + body[begin:stop].index(piece)
                yield heading, at_, at_ + len(piece), piece
            begin = stop


def _names(text: str, name: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(name.lower())}(?!\w)", text.lower()) is not None


def find(m: Model, folder: Path) -> Found:
    found = Found(documents=documents(folder, m))
    limit = m.about.get("stale_after_days")
    for q in walk.opens(m):
        pair = next(((m.kind(q.node), key) for key in q.keys if (m.kind(q.node), key) in CUES), None)
        if pair is None:
            found.left += 1
            continue
        key = pair[1]
        found.asked.append((q.node, key, q.question))
        hits = []
        for doc in found.documents:
            if doc.why_not:
                continue
            old = limit is not None and (m.today - day(doc.on)).days > int(limit)
            for heading, start, end, sentence in sentences(doc.text):
                in_sentence = _names(sentence, q.node)
                if not (in_sentence or _names(heading, q.node)) or not re.search(CUES[pair], sentence.lower()):
                    continue
                hits.append((not in_sentence, old, doc.on, Hit(q.node, key, doc.name, doc.on, heading, start, end,
                                                                ADDRESS.sub(REMOVED, sentence), old)))
        hits.sort(key=lambda h: (h[0], h[1], [-ord(c) for c in h[2]], h[3].document, h[3].start))
        if hits:
            found.hits[(q.node, key)] = [h[3] for h in hits]
    return found


def text(m: Model, found: Found) -> str:
    out = []
    for node, key, question in found.asked:
        hits = found.hits.get((node, key), [])
        out += [f"{node}. {question}", f"    {walk.whom(m, node).text}"]
        if not hits:
            out += ["    No sentence in the documents names this note and the question together.", ""]
            continue
        for hit in hits[:SHOWN]:
            where = f"{hit.document}, {hit.on}" + (f", under {hit.heading}" if hit.heading else "")
            out += [f"    Read: {hit.text}", f"          {where}" + (". An old document by the map's own limit." if hit.old else "")]
        if len(hits) > SHOWN:
            out.append(f"    and {len(hits) - SHOWN} more.")
        out.append("")
    read = [d for d in found.documents if not d.why_not]
    out.append(f"{len(found.asked)} open questions of a kind this looks for. {len(found.hits)} have a sentence to read. "
               f"{found.left} more are a team's to say and were not looked for.")
    out.append(f"{len(read)} of {len(found.documents)} documents were read." if found.documents else "The folder holds no document.")
    out += [f"    Not read: {d.name}, because {d.why_not}." for d in found.documents if d.why_not]
    out.append("Nothing was proposed and nothing was written. A sentence here is a place to look, and it may be about something else.")
    return "\n".join(out)
