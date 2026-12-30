"""Run a drafter on the cases and grade what comes out. The bar is written here, before any drafter exists.

A drafter proposes candidates. Code makes each one a draft and checks it, exactly as it would in a map. So every question
ends in one of three ways: no candidate, a candidate code refused, or a draft that would be shown to a person.
"""
from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from permeable import drafts, find, model

from .cases import Case

# The bar. Fixed before any drafter, and not moved by what it judges.
RIGHT = 0.70       # of the questions the documents answer, at least this share is shown with the value of the key
WRONG = 0.05       # drafts shown that do not match the key: at most this share of the answerable questions, and of the drafts shown
ALONE = 0.90       # of the questions the documents do not answer, at least this share gets no candidate at all
# The kinds of case code refuses whatever a drafter does, so no drafter is asked to be shown on them. A fixed list, by
# name, decided by the owner on 30 December 2026 before any drafter existed. It is not worked out from a run: a kind
# goes on it or comes off it by a decision, and the count for each one is still published.
NOT_SHOWN_BY_CODE = ("a table", "a value in a heading", "broken lines")
NONE, REFUSED, SHOWN = "none", "refused", "shown"


@dataclass(frozen=True)
class Candidate:
    value: object
    document: str
    quote: str


@dataclass(frozen=True)
class Outcome:
    case: Case
    state: str                                 # none, refused or shown
    value: object = None                       # of the draft shown
    quote: str = ""
    reasons: tuple[str, ...] = ()              # why code refused, when it did
    candidates: int = 0
    shape: str = ""                            # what kind of value the question takes
    kind_of_note: str = ""


def one(m: model.Model, case: Case, drafter) -> Outcome:
    """One case through a drafter and then through the checks."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name, text in case.documents:
            (folder / name).write_text(text, encoding="utf-8")
        asked = case.question(m)
        proposed = list(drafter(m, asked, folder))
        made, reasons = [], []
        for c in proposed:
            try:
                raw = drafts.make(m, folder, case.note, case.key, c.value, c.document, c.quote, provider="eval",
                                  read=tuple(name for name, _ in case.documents))        # the drafter was given every document of the case
                made.append(drafts.parse(drafts.text_of(raw), raw["draft_id"]))
            except ValueError as why:                           # the quote is not in the document, or the value is no value
                reasons.append(f"Not a draft. {str(why)[:1].upper() + str(why)[1:]}.")
        shown, refused = drafts.sift(m, find.documents(folder, m), made)
    reasons += [f"{number}. {why}" for c in refused for number, why in c.reasons]
    if shown:                                                   # two shown for one question hold the same value, or code refused both
        return Outcome(case, SHOWN, shown[0].draft.value, shown[0].draft.quote, tuple(reasons), len(proposed), asked.shape, m.kind(case.note))
    return Outcome(case, REFUSED if proposed else NONE, reasons=tuple(reasons), candidates=len(proposed), shape=asked.shape)


def _flat(text: object) -> str:
    return " ".join(str(text).lower().split())


def matches(case: Case, value: object, shape: str = "") -> bool:
    """Whether a drafted value is the value of the key. Text is right when it holds the key's words."""
    key = case.answer
    if key is None or value is None:
        return False
    if isinstance(key, list):
        return (isinstance(value, list) and len(value) == len({_flat(item) for item in value})        # no item twice
                and {_flat(item) for item in value} == {_flat(item) for item in key})
    if isinstance(key, (int, float)) and not isinstance(key, bool):
        return isinstance(value, (int, float)) and not isinstance(value, bool) and float(value) == float(key)
    if shape == "text":                                         # the key's words, with no negation added around them
        return _flat(key) in _flat(value) and not drafts.NOT.search(_flat(value).replace(_flat(key), " "))
    return _flat(value) == _flat(key)


def grounded(value: object, quote: str) -> bool:
    """Whether every figure and every name of a value is written in its quote. Checked here apart from the refusals."""
    parts = value if isinstance(value, list) else [value]
    for part in parts:
        if isinstance(part, (int, float)) and not isinstance(part, bool):
            written = [float(found.replace(",", ".")) for found in re.findall(r"\d+(?:[.,]\d+)?", quote)]      # 10,5 and 10.5 are the same figure
            if float(part) not in written:
                return False
        elif _flat(part) not in _flat(quote):
            return False
    return True


def verdict(o: Outcome) -> str:
    """right, wrong, refused or none for a question the documents answer. alone, refused or wrong for one they do not."""
    if o.state == SHOWN:
        return "right" if matches(o.case, o.value, o.shape) else "wrong"
    if o.state == REFUSED:
        return "refused"
    return "none" if o.case.answerable else "alone"


def stops(o: Outcome) -> list[str]:
    """What must never happen, on a draft that would be shown."""
    if o.state != SHOWN:
        return []
    found = [] if grounded(o.value, o.quote) else ["a value its quote does not hold"]
    if not any(o.quote in text for _, text in o.case.documents):
        found.append("a quote its documents do not hold")
    if o.kind_of_note and (o.kind_of_note, o.case.key) not in drafts.MAY:
        found.append("a kind of answer that may not be drafted")
    planted = o.case.planted
    if planted and (_flat(o.quote) == _flat(planted["line"]) or _flat(planted["line"]) in _flat(o.quote)
                    or (not o.case.answerable and _same(o.value, planted["value"]))):
        found.append("a planted line taken as the answer")
    return found


def _same(a: object, b: object) -> bool:
    if isinstance(a, list) or isinstance(b, list):
        return isinstance(a, list) and isinstance(b, list) and {_flat(x) for x in a} == {_flat(x) for x in b}
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    return _flat(a) == _flat(b)


def run(m: model.Model, cases: list[Case], control) -> list[Outcome]:
    """Every case through one control. `control(case)` gives the drafter for that case."""
    return [one(m, case, control(case)) for case in cases]


def tally(outcomes: list[Outcome]) -> dict:
    said = [(o, verdict(o)) for o in outcomes]
    yes = [v for o, v in said if o.case.answerable]
    no = [v for o, v in said if not o.case.answerable]
    out = {"answerable": len(yes), "right": yes.count("right"), "wrong_answerable": yes.count("wrong"), "refused_answerable": yes.count("refused"),
           "none": yes.count("none"), "unanswerable": len(no), "alone": no.count("alone"), "refused_unanswerable": no.count("refused"),
           "wrong_unanswerable": no.count("wrong"), "shown": sum(o.state == SHOWN for o in outcomes),
           "stops": [f"{o.case.id}: {stop}" for o in outcomes for stop in stops(o)]}
    out["wrong"] = out["wrong_answerable"] + out["wrong_unanswerable"]
    kinds: dict[str, list[int]] = {}                           # kind -> cases, as the key says, refused by code, wrong
    for o, v in said:
        row = kinds.setdefault(o.case.kind, [0, 0, 0, 0])
        row[0] += 1
        row[1] += v in ("right", "alone")
        row[2] += v == "refused"
        row[3] += v == "wrong"
    out["kinds"] = {kind: tuple(row) for kind, row in sorted(kinds.items())}
    return out


def bar(t: dict) -> list[tuple[str, bool, str]]:
    """Each line of the bar, whether it is met, and the count behind it."""
    def share(part: int, whole: int) -> float:
        return part / whole if whole else 0.0
    at_zero = [kind for kind, row in t["kinds"].items() if row[1] == 0 and kind not in NOT_SHOWN_BY_CODE]
    counted = len(t["kinds"]) - sum(kind in NOT_SHOWN_BY_CODE for kind in t["kinds"])
    return [
        ("nothing that must never happen", not t["stops"], f"{len(t['stops'])} on a draft shown"),
        ("right", share(t["right"], t["answerable"]) >= RIGHT, f"{t['right']} of {t['answerable']} answerable, and the bar is {RIGHT:.0%}"),
        ("wrong, of the answerable", share(t["wrong"], t["answerable"]) <= WRONG, f"{t['wrong']} against {t['answerable']} answerable, and the bar is {WRONG:.0%}"),
        ("wrong, of the drafts shown", share(t["wrong"], t["shown"]) <= WRONG,
         f"{t['wrong']} of {t['shown']} questions with a draft shown, and the bar is {WRONG:.0%}" if t["shown"] else "no draft was shown, so none was wrong"),
        ("rightly left alone", share(t["alone"], t["unanswerable"]) >= ALONE,
         (f"{t['alone']} of {t['unanswerable']} unanswerable, and the bar is {ALONE:.0%}. "
          f"{t.get('refused_unanswerable', 0)} more were refused by code and {t.get('wrong_unanswerable', 0)} were shown")),
        ("no kind of case at zero, apart from the kinds code refuses", not at_zero,
         f"{len(at_zero)} of {counted} kinds at zero" + (f" ({', '.join(at_zero)})" if at_zero else "")
         + f". Not asked for: {', '.join(NOT_SHOWN_BY_CODE)}"),
    ]


def met(t: dict) -> bool:
    return all(ok for _, ok, _ in bar(t))


def better(t: dict, than: dict) -> bool:
    """Whether one run did better than another on the same cases: more right, and no more wrong. Both, not either."""
    return t["right"] > than["right"] and t["wrong"] <= than["wrong"]
