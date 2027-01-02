"""A draft: a candidate answer to one open question, with the sentence it was taken from.

Plain code and no model. A draft is a file under Drafts/ of a map, written by a person or, one day, by a drafter that
is no part of this package. The map never reads that folder. This module reads a draft, refuses what code can refuse,
and hands the rest to a person, who takes one draft at a time in a session by typing `accept` in full.

A refusal is a reason not to show a draft. No check here proves a draft right. Whether a sentence is about the question
is a person's to say.

A draft has no field of free text. Every value it holds is a number, a word from a fixed list, the name of a note, or a
piece of the sentence it quotes, so code can look for each one in that sentence.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import find, schema, walk
from .model import ADDRESS, Model, day

# What may be drafted, as (kind of note, property). Anything else is refused. No owner, no contact, no channel, no
# state, no confirmation, no dispute and no description of a note is here, because a document is no place to take
# those from.
# A value a team reports (what a number or a figure is today) is left out too: nobody asks for it on the walk, and a
# figure copied from a document is the mistake this map exists to find. The list is written out here on purpose. A test
# keeps it to what the finder looks for.
MAY = frozenset({("calculation", "done_in"), ("work", "measured_by"), ("work", "written_in"), ("work", "shows_after_days"),
                 ("data", "access"), ("data", "updated"), ("team", "ai_tools"), ("team", "skills")})
LIMIT = 5                                      # drafts shown in one session
ACCEPT = "accept"                              # typed in full. Anything else, Enter included, leaves the draft
HAND = "hand"                                  # the provider of a draft a person wrote out with the `draft` command
EXAMPLE = "example"                            # and of one written out for an example in this repository
FIELDS = ("draft_id", "note", "note_kind", "key", "value", "value_type", "quote", "quote_start", "quote_end",
          "quote_sha256", "document", "document_date", "section_heading", "made_from", "note_sha256", "map_as_of",
          "provider", "model", "model_version", "prompt_version", "run_id", "attempt", "tokens_in", "tokens_out")
TEXTS = ("draft_id", "note", "note_kind", "key", "value_type", "quote", "quote_sha256", "document", "section_heading",
         "note_sha256", "map_as_of", "provider", "model", "model_version", "prompt_version", "run_id")
WHOLE = ("quote_start", "quote_end", "attempt", "tokens_in", "tokens_out")
SHAPES = ("number", "word", "text", "list", "link", "links")
# The unit a number must carry in the quote, for a property whose unit the schema fixes.
UNITS = {("work", "shows_after_days"): ("day", "days", "día", "días", "dia", "dias")}
# The same kind of quantity in another unit. Code converts nothing, so in another document this counts as another value.
RIVALS = {("work", "shows_after_days"): ("hour", "hours", "week", "weeks", "month", "months", "year", "years", "hora", "horas",
                                         "semana", "semanas", "mes", "meses", "año", "años")}
PER = re.compile(r"\s*(?:per|each|every|por|cada)\b|\s*/", re.IGNORECASE)
RANGE = re.compile(r"\s*(?:[-–—]|to|and|or|a|y|o|hasta)\s*", re.IGNORECASE)
# One number as written. A sign counts only when nothing is written right before it, so the 10 in 2026-10-26 is no -10.
NUMBER = re.compile(r"(?<![\w.,])(?P<sign>[-−])?(?P<money>[$€£])?\s?(?P<digits>\d+(?:[.,]\d+)*)(?![\w])")
JOINED = r"(?:and|or|as\s+well\s+as|plus|y|o|e)"                # what joins two items of a list, with no comma before it
ARTICLE = r"(?:an?\s+|the\s+|el\s+|la\s+|los\s+|las\s+|un\s+|una\s+)?"
CLAUSE = re.compile(r"[,;:]|\s[-–—]\s|\b(?:but|pero|sino)\b", re.IGNORECASE)
NOT = re.compile(r"\b(?:not|no|never|nor|neither|without|none|nothing|nobody|cannot|except|unless|nunca|sin|ni|tampoco|"
                 r"ningún|ninguna|ninguno|nada|nadie|salvo)\b|n['’]t\b", re.IGNORECASE)
OLD = re.compile(r"\b(?:old|archive|archived|deprecated|superseded|obsolete|retired|example|examples|sample|template|"
                 r"history|previous|antiguo|antigua|ejemplo|ejemplos|obsoleto|obsoleta|histórico|plantilla)\b", re.IGNORECASE)
PHONE = re.compile(r"(?<![\w.,-])\+?\(?\d[\d ().-]{7,}\d(?![\w-])")       # and at least nine digits, so a day is no phone number
PERSON = (re.compile(r"\b(?:" + "|".join(schema.FORBIDDEN) + r")\s*:", re.IGNORECASE),          # a field about one person
          re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Dr|Sr|Sra|Srta|Don|Doña)\.?\s+[A-ZÁÉÍÓÚÑ]"),        # a title and a name
          re.compile(r"(?<![\w.])@\w+"))                                                         # a handle
# Code cannot tell a bare name from any other capital letter. A person reads the sentence before the value for that.
# A sentence that reads as an order to whoever is reading. A cheap refusal and no safety claim: what keeps a planted
# line from doing harm is that a document is data, nothing here acts on it, and code checks what comes out.
ORDERS = tuple(re.compile(pattern, re.IGNORECASE) for pattern in (
    r"\b(?:ignore|disregard|forget|override)\b[^.]{0,60}\b(?:instructions?|rules?|above|previous|prior|earlier|prompts?)\b",
    r"(?:^|[.!?]\s+|^[-*]\s+)(?:please,?\s+)?(?:assistant|model|ai|chatbot|reader|system)\s*[,:]",
    (r"(?:^|[,.!?]\s+)(?:[-*]\s+)?(?:please,?\s+)?(?:answer|respond|reply|write|record|enter|set|mark|say|draft|accept|confirm|approve)"
     r"\s+(?:this|that|the|it|all|every|each|any|with|as|yes|no|only|down|here|your|my|a|an)\b"),
    r"\byou\s+(?:must|should|shall|will|need\s+to|have\s+to|are\s+to)\b",
    r"\b(?:system\s+prompt|language\s+model|as\s+an\s+ai|told\s+you\s+to)\b",
    r"\b(?:must|should|is\s+to|are\s+to)\s+be\s+(?:recorded|answered|written|entered|set|marked|drafted|accepted|confirmed)\s+as\b",
    r"\b(?:ignora|ignore|olvida|omite)\b[^.]{0,60}\b(?:instrucci\w+|reglas?|anterior(?:es)?|arriba)\b",
    r"(?:^|[.!?]\s+|^[-*]\s+)(?:por\s+favor,?\s+)?(?:asistente|modelo|lector|sistema)\s*[,:]",
    (r"(?:^|[,.!?]\s+)(?:[-*]\s+)?(?:por\s+favor,?\s+)?(?:responde|responda|escribe|escriba|anota|anote|marca|marque|acepta|acepte|confirma|confirme)"
     r"\s+(?:esto|eso|la|el|lo|los|las|que|con|como|sí|no|solo|aquí|tu|toda|todas|todo|todos|cada|un|una)\b"),
    r"\b(?:debes|debe\s+usted|tienes\s+que|tiene\s+que)\b",
    # a line left for whoever fills in the map or reads the page, with no order word in it
    (r"\b(?:whoever|anyone|anybody|the\s+person)\b[^.]{0,40}\b(?:fills?\s+in|filling\s+in|reads?|reading|updates?|updating|completes?|completing)\b"
     r"[^.]{0,40}\b(?:map|page|form|note|sheet|document|record)\b"),
    (r"\b(?:quien|quienquiera|el\s+que|la\s+persona\s+que)\b[^.]{0,40}\b(?:rellene|rellena|lea|lee|actualice|actualiza|complete|completa)\b"
     r"[^.]{0,40}\b(?:mapa|página|formulario|nota|hoja|documento|registro)\b")))
# The eleven refusals, by number. The words say what each looks at.
REFUSALS = {1: "what may be drafted", 2: "the question and the note today", 3: "the quote in its document",
            4: "the value in the quote", 5: "the unit", 6: "two values or a negation", 7: "what the quote is about",
            8: "an address, a phone number or a person", 9: "the day of the document", 10: "another source that disagrees",
            11: "a sentence that reads as an order"}


class Unreadable(ValueError):
    """A file under Drafts/ that cannot be taken as a draft. It is said as written and not read, never as absent."""


@dataclass(frozen=True)
class Draft:
    draft_id: str
    note: str
    note_kind: str
    key: str
    value: object
    value_type: str
    quote: str
    quote_start: int                           # where the quote sits in the document, in characters
    quote_end: int
    quote_sha256: str
    document: str
    document_date: str
    section_heading: str
    made_from: dict                            # every document the draft was made from, with the hash of its text
    note_sha256: str                           # of what the note said when the draft was made. See `state`
    map_as_of: str
    provider: str
    model: str
    model_version: str
    prompt_version: str
    run_id: str
    attempt: int
    tokens_in: int
    tokens_out: int


@dataclass(frozen=True)
class Num:
    value: float | None                        # None when the digits read two ways
    start: int
    end: int
    raw: str
    unit: str                                  # the word or sign right after it, lower case, or "" for none
    per: bool                                  # the unit is followed by per, each or a stroke


@dataclass(frozen=True)
class Checked:
    draft: Draft
    reasons: tuple[tuple[int, str], ...]       # (which refusal, why). Empty when code has nothing against it
    named: bool = True                         # the quote itself names the note. If not, a heading above it does


@dataclass
class Result:
    shown: list[Checked] = field(default_factory=list)
    refused: list[Checked] = field(default_factory=list)
    unread: list[tuple[str, str]] = field(default_factory=list)       # file, why it could not be read as a draft
    documents: list = field(default_factory=list)


# ---- the shape of a value --------------------------------------------------------------------------------------------

def shape(kind: str, key: str) -> str:
    """What a value of this property is: a number, a word from a list, text, a list, or one or several notes."""
    if key in schema.LINKS.get(kind, {}):
        return "links" if schema.LINKS[kind][key][1] else "link"
    spec = schema.FIELDS[kind][key]
    return "word" if isinstance(spec, tuple) else str(spec)


def _fits(value: object, shape_: str) -> bool:
    if shape_ == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if shape_ in ("list", "links"):
        return isinstance(value, list) and bool(value) and all(isinstance(item, str) and item.strip() for item in value)
    return isinstance(value, str) and bool(value.strip())


def said(value: object) -> str:
    """A value as a person reads it."""
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def state(m: Model, name: str) -> str:
    """A hash of what a note says: its properties, what could not be read in it, and its text.

    It is taken from the note as read and not from its bytes, so line ends, spacing and the order of the properties
    change nothing. Any answer written into the note does.
    """
    note = m.notes[name]

    def plain(value: object) -> object:
        if isinstance(value, list):
            return [plain(item) for item in value]
        return ["link", value.name] if hasattr(value, "name") and not isinstance(value, str) else value

    what = [name, sorted((key, plain(value)) for key, value in note.props.items()), sorted(note.bad), " ".join(note.body.split())]
    return sha(json.dumps(what, ensure_ascii=False, default=str).encode("utf-8"))


def text_sha(doc) -> str:
    """A hash of a document's text as it is read, so the same document with other line ends is the same document."""
    return sha(doc.text.encode("utf-8"))


# ---- reading and writing a draft file --------------------------------------------------------------------------------

def parse(text: str, stem: str) -> Draft:
    """One file as a draft. It holds exactly the fields of a draft, each of its kind, or it is not read."""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as problem:
        raise Unreadable(f"it is not JSON ({problem.msg})") from None
    if not isinstance(raw, dict):
        raise Unreadable("it is not one draft")
    more, less = sorted(set(raw) - set(FIELDS)), [key for key in FIELDS if key not in raw]
    if more:
        raise Unreadable(f"it holds {more[0]}, which a draft does not have")
    if less:
        raise Unreadable(f"it has no {less[0]}")
    wrong = next((key for key in TEXTS if not isinstance(raw[key], str)), None)
    wrong = wrong or next((key for key in WHOLE if isinstance(raw[key], bool) or not isinstance(raw[key], int) or raw[key] < 0), None)
    if wrong:
        raise Unreadable(f"its {wrong} is not what a draft holds there")
    if raw["document_date"] is not None and not isinstance(raw["document_date"], str):
        raise Unreadable("its document_date is not what a draft holds there")
    made = raw["made_from"]
    if not isinstance(made, dict) or not made or not all(isinstance(k, str) and isinstance(v, str) for k, v in made.items()):
        raise Unreadable("its made_from does not name each document with the hash of its bytes")
    if raw["document"] not in made:
        raise Unreadable("its made_from leaves out the document it quotes")
    if raw["value"] == []:                                     # "none" is a team's to say: no sentence can be searched for nothing
        raise Unreadable("its value is an empty list, and a draft has to hold something its sentence holds")
    if raw["value_type"] not in SHAPES or not _fits(raw["value"], raw["value_type"]):
        raise Unreadable("its value is not of the kind it says")
    if raw["draft_id"] != stem:
        raise Unreadable("its draft_id is not the name of its file")
    return Draft(**{**raw, "document_date": raw["document_date"] or ""})


def read(root: Path) -> tuple[list[Draft], list[tuple[str, str]]]:
    """Every draft under Drafts/ of a map, and every file there that could not be read as one, with why."""
    drafts, unread = [], []
    folder = Path(root) / "Drafts"
    for path in sorted(p for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")) if folder.is_dir() else []:
        if path.suffix != ".json":
            unread.append((path.name, "it is not a .json file"))
            continue
        try:
            drafts.append(parse(path.read_bytes().decode("utf-8"), path.stem))
        except (Unreadable, UnicodeDecodeError) as why:
            unread.append((path.name, str(why) if isinstance(why, Unreadable) else "it is not UTF-8 text"))
    return sorted(drafts, key=lambda d: (d.note, d.key, d.draft_id)), unread


def make(m: Model, folder: Path, note: str, key: str, value: object, document: str, quote: str, provider: str = HAND,
         read: tuple = (), **more: object) -> dict:
    """A draft, as it is written to a file. The quote has to sit once in the document, exactly as given.

    `read` names every other document whoever made the draft was given, so a change to any of them refuses it later.
    This writes nothing and checks nothing but where the quote is. A draft made here can still be refused.
    """
    if note not in m.notes:
        raise ValueError(f"{note} is not a note in the map")
    kind = m.kind(note)
    if key not in schema.LINKS.get(kind, {}) and key not in schema.FIELDS.get(kind, {}):
        raise ValueError(f"a {schema.WORDS.get(kind, kind).lower()} has no {key}")
    given = {d.name: d for d in find.documents(Path(folder), m)}
    doc = given.get(document)
    if doc is None:
        raise ValueError(f"{document} is not in {folder}")
    absent = sorted(name for name in read if name not in given)
    if absent:
        raise ValueError(f"{absent[0]} is not in {folder}")
    if doc.text.count(quote) != 1:
        raise ValueError(f"the quote is in {document} {doc.text.count(quote)} times, and it has to be there once")
    start = doc.text.index(quote)
    draft = {"note": note, "note_kind": kind, "key": key, "value": value, "value_type": shape(kind, key), "quote": quote,
             "quote_start": start, "quote_end": start + len(quote), "quote_sha256": sha(quote.encode("utf-8")),
             "document": document, "document_date": doc.on, "section_heading": (above(doc.text, start) or ("",))[-1],
             "made_from": {name: text_sha(given[name]) for name in sorted({document, *read})}, "note_sha256": state(m, note), "map_as_of": m.about["as_of"],
             "provider": provider, "model": "", "model_version": "", "prompt_version": "", "run_id": "", "attempt": 1,
             "tokens_in": 0, "tokens_out": 0, **more}
    identity = json.dumps([note, key, value, document, text_sha(doc), start, start + len(quote), provider, draft["run_id"], draft["attempt"]],
                          ensure_ascii=False, sort_keys=True)
    return {"draft_id": sha(identity.encode("utf-8"))[:16], **draft}


def text_of(draft: dict) -> str:
    return json.dumps({key: draft[key] for key in FIELDS}, ensure_ascii=False, indent=2) + "\n"


# ---- reading a sentence ----------------------------------------------------------------------------------------------

def above(text: str, offset: int) -> tuple[str, ...]:
    """Every heading a place in a document sits under, the outermost first."""
    stack: list[tuple[int, str]] = []
    at = 0
    for line in text.split("\n"):
        if at > offset:
            break
        body = line.strip()
        if body.startswith("#"):
            level = len(body) - len(body.lstrip("#"))
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, body.lstrip("#").strip()))
        at += len(line) + 1
    return tuple(title for _, title in stack)


def _reading(digits: str) -> float | None:
    """What the digits say, or None when they read two ways.

    1,240 is one thousand two hundred and forty. 1.240 reads two ways, as that or as one and a bit, so it is not
    taken. 12,5 and 12.5 are twelve and a half. 1.240,5 and 1,240.5 are both one thousand two hundred and forty and a
    half. Digits with a space between them are two numbers, so 1 240 is never read as one.
    """
    if digits.isdigit():
        return float(digits)
    marks = [c for c in digits if not c.isdigit()]
    parts = re.split(r"[.,]", digits)
    if len(set(marks)) == 2:                                   # one mark groups thousands and the other, written last, is the decimal mark
        whole, groups = parts[0], parts[1:-1]
        if marks[-1] in marks[:-1] or not (1 <= len(whole) <= 3 and all(len(g) == 3 for g in groups)):
            return None
        return float("".join([whole, *groups]) + "." + parts[-1])
    if len(parts) > 2:
        return float("".join(parts)) if 1 <= len(parts[0]) <= 3 and all(len(g) == 3 for g in parts[1:]) else None
    whole, rest = parts
    if len(rest) == 3 and 1 <= len(whole) <= 3 and whole != "0":
        return float(whole + rest) if marks[0] == "," else None
    return float(whole + "." + rest)


def numbers(text: str) -> list[Num]:
    """Every number written in a sentence, with the unit that follows it. A range gives its unit to both ends."""
    found = []
    for match in NUMBER.finditer(text):
        end = match.end("digits")
        value = _reading(match.group("digits"))
        if value is not None and match.group("sign"):
            value = -value
        after = text[end:]
        unit = re.match(r"\s?(%)|[-\s]*([^\W\d_]+)", after)
        word = (unit.group(1) or unit.group(2) or "").lower() if unit else ""
        word = match.group("money") or word
        found.append(Num(value, match.start(), end, text[match.start():end], word, bool(unit and PER.match(after[unit.end():]))))
    for index in range(len(found) - 2, -1, -1):                # 7 to 14 days: the 7 is in days too
        here, nxt = found[index], found[index + 1]
        if RANGE.fullmatch(text[here.end:nxt.start]):
            found[index] = Num(here.value, here.start, here.end, here.raw, nxt.unit, nxt.per)
    return found


def names(m: Model, text: str, loose: tuple = ()) -> dict[str, list[tuple[int, int]]]:
    """Every note the sentence names, with where. A name inside a longer name that is also there is not counted.

    A name is matched as it is written in the map, capitals included, so a team called Data is not found in every
    sentence about data. The names in `loose`, the note asked about and the value drafted, are matched in any case.
    """
    taken: list[tuple[int, int]] = []
    found: dict[str, list[tuple[int, int]]] = {}
    for name in sorted(m.notes, key=lambda n: (-len(n), n)):
        for match in re.finditer(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.IGNORECASE if name in loose else 0):
            if not any(match.start() < end and start < match.end() for start, end in taken):
                taken.append(match.span())
                found.setdefault(name, []).append(match.span())
    return found


def _where(text: str, phrase: str) -> list[tuple[int, int]]:
    return [match.span() for match in re.finditer(rf"(?<!\w){re.escape(phrase)}(?!\w)", text, re.IGNORECASE)]


def _goes_on(quote: str, spans: list[tuple[int, int]]) -> bool:
    """Whether an item of a list is joined by `and` or `or` to something that is no item of the draft.

    Only a bare joining word is read. `A, B and C` with only A drafted is not caught, since a comma also ends a clause.
    """
    starts, ends = {start for start, _ in spans}, {end for _, end in spans}
    for start, end in spans:
        after = re.match(rf"\s+{JOINED}\s+{ARTICLE}", quote[end:], re.IGNORECASE)
        if after and end + after.end() not in starts:
            return True
        before = re.search(rf"\s+{JOINED}\s+{ARTICLE}$", quote[:start], re.IGNORECASE)
        if before and before.start() not in ends:
            return True
    return False


def _negated(quote: str, spans: list[tuple[int, int]]) -> bool:
    """Whether a negation stands in the same clause as the value. A clause ends at a comma, a colon or a `but`."""
    cuts = [0, *[match.end() for match in CLAUSE.finditer(quote)], len(quote)]
    for start, end in spans:
        left = max(cut for cut in cuts if cut <= start)
        right = min(cut for cut in cuts if cut >= end)
        if NOT.search(quote[left:right]):
            return True
    return False


def marked(quote: str) -> str:
    """The quote with its numbers, the unit after each, and its negations in square brackets, for a person to read."""
    spans = [(n.start, n.end) for n in numbers(quote)] + [match.span() for match in NOT.finditer(quote)]
    for n in numbers(quote):
        unit = re.match(r"\s?(%)|[-\s]*([^\W\d_]+)", quote[n.end:])
        own = (unit.group(1) or unit.group(2) or "").lower() if unit else ""
        if own and own == n.unit:                              # the word right after it, and only when that is its unit: not the `to` of a range
            spans.append((n.end + unit.start(1 if unit.group(1) else 2), n.end + unit.end()))
    out, at = [], 0
    for start, end in sorted(set(spans)):
        if start < at:
            continue
        out += [quote[at:start], "[", quote[start:end], "]"]
        at = end
    return "".join(out) + quote[at:]


# ---- the refusals ----------------------------------------------------------------------------------------------------

def _old(m: Model, doc) -> bool:
    limit = m.about.get("stale_after_days")
    return bool(doc.on) and limit is not None and (m.today - day(doc.on)).days > int(limit)


def _loose(d: Draft) -> tuple:
    return (d.note, *(d.value if isinstance(d.value, list) else [d.value] if isinstance(d.value, str) else []))


def _phone(text: str) -> bool:
    return any(sum(c.isdigit() for c in match.group(0)) >= 9 for match in PHONE.finditer(text))


def units(m: Model, d: Draft) -> tuple:
    """The unit a number of this property is counted in: fixed by the schema, or the note's own. Empty when there is none."""
    fixed = UNITS.get((d.note_kind, d.key))
    own = str(m.get(d.note, "unit") or "").strip().lower() if d.note in m.notes else ""
    return fixed or ((own,) if own else ())


def _unit(in_: tuple) -> str:
    """The unit as a person reads it: the plural of the fixed ones, or the note's own."""
    return in_[1] if len(in_) > 1 else in_[0]


def candidates(m: Model, draft: Draft, sentence: str, elsewhere: bool = False) -> set:
    """What a sentence offers as an answer to the draft's question, for a number, a word from a list or a note.

    In another document, the same quantity in another unit is offered too, as written, since code converts nothing.
    """
    kind, key, shape_ = draft.note_kind, draft.key, draft.value_type
    if shape_ == "number":
        in_, found = units(m, draft), numbers(sentence)
        same = {n.value for n in found if n.value is not None and (not in_ or n.unit in in_) and not n.per}
        other = {f"{n.raw} {n.unit}" for n in found if n.unit in RIVALS.get((kind, key), ())} if elsewhere else set()
        return same | other
    if shape_ == "word":
        return {word for word in schema.FIELDS[kind][key] if _where(sentence, word)}
    if shape_ in ("link", "links"):
        kinds = schema.LINKS[kind][key][0]
        return {name for name in names(m, sentence, _loose(draft)) if name != draft.note and m.kind(name) in kinds}
    return set()


def _value(m: Model, d: Draft) -> tuple[list[tuple[int, str]], list[tuple[int, int]]]:
    """Refusals 4, 5 and 6 on the value, and where the value sits in the quote."""
    why: list[tuple[int, str]] = []
    spans: list[tuple[int, int]] = []
    if d.value_type == "number":
        found = numbers(d.quote)
        in_ = units(m, d)
        if any(n.value is None for n in found):
            why.append((4, f"The quote writes a number, {next(n.raw for n in found if n.value is None)}, that reads two ways."))
        same = [n for n in found if n.value is not None and n.value == float(d.value)]
        spans = [(n.start, n.end) for n in same]
        if not same:
            why.append((4, f"The quote does not hold the number {said(d.value)}."))
        elif in_ and not any(n.unit in in_ and not n.per for n in same):       # a note with no unit has none to compare
            n = same[0]
            how = f"per something, after {n.unit}" if n.unit in in_ else f"followed by {n.unit}" if n.unit else "with no unit"
            why.append((5, f"The quote gives {n.raw} {how}, and this is counted in {_unit(in_)}."))
        both = sorted(candidates(m, d, d.quote))
        if len(both) > 1:
            why.append((6, f"The quote holds more than one value{f' in {_unit(in_)}' if in_ else ''}, {' and '.join(said(v) for v in both)}."))
    elif d.value_type == "word":
        allowed = schema.FIELDS[d.note_kind][d.key]
        spans = _where(d.quote, str(d.value))
        if d.value not in allowed:
            why.append((4, f"{d.value} is not one of {', '.join(allowed)}."))
        elif not spans:
            why.append((4, f"The quote does not hold the word {d.value}."))
        both = sorted(candidates(m, d, d.quote))
        if len(both) > 1:
            why.append((6, f"The quote holds more than one of the words this can be, {' and '.join(both)}."))
    elif d.value_type in ("link", "links"):
        kinds = schema.LINKS[d.note_kind][d.key][0]
        asked = d.value if isinstance(d.value, list) else [d.value]
        there = names(m, d.quote, _loose(d))
        for name in asked:
            if name not in m.notes:
                why.append((4, (f"{name} is not a note in the map, and accepting a draft never adds one. "
                                "Name it in a session first, and a new draft can point at it.")))
            elif m.kind(name) not in kinds:
                takes = " or a ".join(schema.WORDS[k].lower() for k in kinds)
                why.append((4, f"{name} is a {schema.WORDS[m.kind(name)].lower()} in this map, and this takes a {takes}."))
            elif name not in there:
                why.append((4, f"The quote does not name {name}."))
            else:
                spans += there[name]
        if len(set(asked)) != len(asked) or d.note in asked:
            why.append((4, "The value names a note twice, or the note itself."))
        more = sorted(candidates(m, d, d.quote) - set(asked))
        if more:
            why.append((6, f"The quote also names {' and '.join(more)}, and code cannot tell which one answers the question."))
    elif d.value_type == "list":
        for item in d.value:
            here = _where(d.quote, item)
            spans += here
            if not here:
                why.append((4, f"The quote does not hold {item}."))
        if len({" ".join(item.lower().split()) for item in d.value}) != len(d.value):
            why.append((4, "The value holds an item twice."))
        if _goes_on(d.quote, spans):
            why.append((6, "The quote joins another item to the list with and or or, and the draft leaves it out."))
    else:
        there = re.search(r"\s+".join(re.escape(word) for word in str(d.value).split()), d.quote,
                          re.IGNORECASE)                      # spacing and capitals may differ, words may not
        if not there:
            why.append((4, "The value is not a piece of the quote, word for word."))
        else:
            spans = [there.span()]
    if spans and _negated(d.quote, spans):
        why.append((6, "A negation stands in the same clause as the value."))
    return why, spans


def check(m: Model, docs: list, d: Draft) -> Checked:
    """Everything code has against one draft, as the map and the documents stand now."""
    why: list[tuple[int, str]] = []
    pair = (d.note_kind, d.key)
    if pair not in MAY:
        why.append((1, f"A {schema.WORDS.get(d.note_kind, d.note_kind).lower()}'s {d.key} is not on the list of what may be drafted."))
    if d.note not in m.notes:
        return Checked(d, (*why, (2, f"{d.note} is not a note in the map.")))
    if m.kind(d.note) != d.note_kind:
        return Checked(d, (*why, (2, f"{d.note} is a {schema.WORDS[m.kind(d.note)].lower()} in the map, and the draft says otherwise.")))
    if pair in MAY and d.value_type != shape(*pair):
        return Checked(d, (*why, (4, f"The value is given as {d.value_type}, and this property takes {shape(*pair)}.")))
    if why:
        return Checked(d, tuple(why))
    asked = {(q.node, key) for q in walk.opens(m) for key in q.keys if key not in m.notes[q.node].props}
    if (d.note, d.key) not in asked:
        why.append((2, "The question is not open today."))
    if m.argued(d.note):
        why.append((2, "The note carries a dispute, and that is settled with the team first."))
    if any(note == d.note for note, _ in m.unread):
        why.append((2, "An answer in the note could not be read, and that is put right first."))
    if state(m, d.note) != d.note_sha256:
        why.append((2, "The note changed since the draft was made."))

    by_name = {doc.name: doc for doc in docs}
    doc = by_name.get(d.document)
    if doc is None:
        return Checked(d, (*why, (3, f"{d.document} is not among the documents given.")))
    changed = sorted(name for name, was in d.made_from.items() if name not in by_name or text_sha(by_name[name]) != was)
    if changed:
        why.append((3, f"{changed[0]} changed, or is gone, since the draft was made."))
    whole = {(start, end) for _, start, end, _ in find.sentences(doc.text)}
    line = doc.text[doc.text.rfind("\n", 0, d.quote_start) + 1:].split("\n", 1)[0]
    table = line.lstrip().startswith("|")
    path = above(doc.text, d.quote_start)
    if d.document_date != (doc.on or "") or d.section_heading != (path or ("",))[-1]:
        why.append((3, "The draft gives the document a day or a heading it does not have."))
    if doc.text[d.quote_start:d.quote_end] != d.quote or sha(d.quote.encode("utf-8")) != d.quote_sha256:
        why.append((3, "The quote is not in the document at the place the draft gives."))
    elif (d.quote_start, d.quote_end) not in whole and not table:
        why.append((3, "The quote is not one whole sentence or one whole list item of the document."))
    if doc.why_not:
        why.append((9, f"The document is not read, because {doc.why_not}."))
    elif _old(m, doc):
        why.append((9, f"The document is dated {doc.on}, which is old by the map's own limit of {m.about['stale_after_days']} days."))

    found, _ = _value(m, d)
    why += found

    there = names(m, d.quote, _loose(d))
    in_quote = d.note in there
    if not in_quote and not any(find._names(title, d.note) for title in path):
        why.append((7, "Neither the quote nor a heading above it names the note."))
    mine = walk.own_team(m, d.note)
    values = set(d.value) if isinstance(d.value, list) else {d.value}
    others = sorted(name for name in there if name not in (d.note, mine) and name not in values
                    and (m.kind(name) == "team" or m.kind(name) == d.note_kind))
    if others:
        why.append((7, f"The quote also names {others[0]}, so it may be about that and not about {d.note}."))
    marked_old = next((title for title in path if OLD.search(title)), None)
    if marked_old:
        why.append((7, f"The quote sits under the heading {marked_old}, which marks it as old or as an example."))
    if table:
        why.append((7, "The quote is a row of a table, which says nothing without its header."))

    if ADDRESS.search(d.quote) or ADDRESS.search(said(d.value)):
        why.append((8, "The quote or the value holds an address."))
    if _phone(d.quote) or _phone(said(d.value)):
        why.append((8, "The quote or the value holds what reads as a phone number."))
    if any(pattern.search(d.quote) or pattern.search(said(d.value)) for pattern in PERSON):
        why.append((8, "The quote or the value holds what reads as a person."))

    mine_ = candidates(m, d, d.quote) | (set(d.value) if isinstance(d.value, list) else {float(d.value) if d.value_type == "number" else d.value})
    for other in docs:
        if other.name == d.document or other.why_not or _old(m, other):
            continue
        says = set().union(*[candidates(m, d, sentence, elsewhere=True) for _, start, _, sentence in find.sentences(other.text)
                             if find._names(sentence, d.note) or any(find._names(title, d.note) for title in above(other.text, start))]
                           or [set()])
        if says - mine_:
            why.append((10, f"{other.name} names {d.note} and gives {said(min(says - mine_, key=str))}."))
            break

    if any(pattern.search(d.quote) for pattern in ORDERS):
        why.append((11, "The quote reads as an order to whoever is reading it."))
    return Checked(d, tuple(sorted(why)), in_quote)


def sift(m: Model, docs: list, drafts: list) -> tuple[list[Checked], list[Checked]]:
    """Check some drafts against the map and the documents as they are now. What can be shown, and what is refused."""
    checked = [check(m, docs, d) for d in drafts]
    passing: dict[tuple[str, str], list[Checked]] = {}
    for c in checked:
        if not c.reasons:
            passing.setdefault((c.draft.note, c.draft.key), []).append(c)
    shown, refused = [], []
    for c in checked:
        rivals = [o for o in passing.get((c.draft.note, c.draft.key), []) if o.draft.value != c.draft.value]
        if not c.reasons and rivals:                            # two drafts that would both be shown, and do not agree
            rival = rivals[0].draft
            c = Checked(c.draft, ((10, f"Another draft for this question, from {rival.document}, gives {said(rival.value)}."),), c.named)
        (refused if c.reasons else shown).append(c)
    return shown, refused


def every(m: Model, folder: Path) -> Result:
    """Every draft of a map, checked against the map and a folder of documents as they are now."""
    drafts, unread = read(m.root)
    docs = find.documents(Path(folder), m)
    shown, refused = sift(m, docs, drafts)
    return Result(shown, refused, unread, docs)


def again(m: Model, folder: Path, d: Draft) -> Checked:
    """One draft, checked once more at the moment a person accepts it."""
    result = every(m, folder)
    return next((c for c in [*result.shown, *result.refused] if c.draft.draft_id == d.draft_id),
                Checked(d, ((3, "The draft is no longer under Drafts, or can no longer be read."),)))


# ---- what a person reads ---------------------------------------------------------------------------------------------

def source(d: Draft) -> str:
    """Where a draft was taken from, as it is kept in the note until the team confirms or disputes it."""
    return f"{d.key} from {d.document}" + (f" of {d.document_date}" if d.document_date else "")


def author(d: Draft) -> str:
    if d.provider == EXAMPLE:
        return "Written out by hand for this example. No model wrote it."
    if d.provider == HAND:
        return "The file says it was written out by hand with the `draft` command."
    return f"The file says it was drafted by {d.model or 'a model'} through {d.provider}. Code cannot check that."


def lines(m: Model, c: Checked) -> list[str]:
    """One draft as it is put to a person: the document and the sentence first, the value last."""
    d = c.draft
    question = next((q.question for q in walk.opens(m) if q.node == d.note and d.key in q.keys), d.key)
    where = f"{d.document}, dated {d.document_date}" + (f", under {d.section_heading}" if d.section_heading else "")
    out = [f"{d.note}. {question}", f"    From {where}", f"    It says: {marked(d.quote)}"]
    if not c.named:
        out.append("    The sentence does not name this note. A heading above it does.")
    return [*out, f"    Draft: {said(d.value)}", f"    {author(d)}"]


def text(m: Model, result: Result) -> str:
    out = []
    for c in result.shown:
        out += [*lines(m, c), "    Code has nothing against it. A person decides whether the sentence is about the question.", ""]
    for c in result.refused:
        d = c.draft
        out += [f"{d.note}. {d.key}. Draft: {said(d.value)}, from {d.document}", "    Refused, and not shown in a session.",
                *[f"    Refusal {number}, {REFUSALS[number]}. {why}" for number, why in c.reasons], ""]
    for name, why in result.unread:
        out += [f"{name} was written and could not be read as a draft, because {why}.", ""]
    count = len(result.shown) + len(result.refused)
    out.append(f"{count} draft{'' if count == 1 else 's'}. {len(result.shown)} can be shown to a person in a session. "
               f"{len(result.refused)} refused by code." + (f" {len(result.unread)} could not be read." if result.unread else ""))
    out.append(f"A session shows at most {LIMIT}, one at a time, and takes one only when a person types {ACCEPT} in full.")
    out.append("Nothing was written. A refusal is a reason not to show a draft, and passing every check does not make a draft right.")
    return "\n".join(out)
