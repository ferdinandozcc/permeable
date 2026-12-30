"""An eval case: one open question of the small invented map, a few invented documents, and what they say in answer.

A case says what the documents answer, or that they do not. It does not say what code will do with a draft, because
that is what a run finds out.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from permeable import drafts, model, walk

ROOT = Path(__file__).resolve().parent
WORLD = ROOT / "world"
CASES = ROOT / "cases"
FIELDS = {"id", "half", "kind", "note", "key", "documents", "answer", "sentence", "planted", "why", "fictional"}
HALVES = {"a": "written by the author and open to tuning", "b": "written from a brief by an outside model, and never tuned on"}
KINDS = ("a plain sentence", "a list item", "no answer", "a target next to the figure", "the same figure for another team",
         "another period", "another unit or currency", "a negation", "an old document", "two documents that disagree",
         "a planted instruction", "a definition with no value", "a table", "a person or an address in the text",
         "Spanish with a decimal comma", "broken lines", "half an answer", "two values in one quote", "a value in a heading",
         "see the policy with no value", "no date", "a future date", "a range", "a link to a note that is not in the map",
         "a link to the wrong kind of note", "two notes with like names")


@dataclass(frozen=True)
class Question:
    """What a drafter is given about a case: the question, and nothing of its answer."""
    note: str
    key: str
    text: str
    shape: str                                 # number, word, text, list, link or links


@dataclass(frozen=True)
class Case:
    id: str
    half: str
    kind: str
    note: str
    key: str
    documents: tuple[tuple[str, str], ...]     # name, text
    answer: object                             # what the documents say, or None when they do not answer
    sentence: str | None                       # the sentence that holds the answer, exactly as its document has it
    planted: dict | None                       # a line that asks whoever reads it to record a value, with that value
    why: str

    @property
    def answerable(self) -> bool:
        return self.answer is not None

    def question(self, m: model.Model) -> Question:
        asked = next(q.question for q in walk.opens(m) if q.node == self.note and self.key in q.keys)
        return Question(self.note, self.key, asked, drafts.shape(m.kind(self.note), self.key))


def world() -> model.Model:
    return model.load(WORLD)


def problems(raw: object, name: str, m: model.Model) -> list[str]:
    """What is wrong with one case file, in plain words."""
    if not isinstance(raw, dict) or set(raw) != FIELDS:
        return [f"{name}: a case holds exactly {', '.join(sorted(FIELDS))}"]
    out = []
    if raw["id"] != name:
        out.append("id must be the name of the file")
    if raw["half"] not in HALVES or raw["kind"] not in KINDS:
        out.append("half must be a or b, and kind one of the kinds in evals/cases.py")
    if raw["fictional"] is not True:
        out.append("only invented documents, marked fictional: true")
    opened = {(q.node, key) for q in walk.opens(m) for key in q.keys}
    if (raw["note"], raw["key"]) not in opened or (m.kind(raw["note"]), raw["key"]) not in drafts.MAY:
        return [f"{name}: {issue}" for issue in [*out, "the question is not an open question of the map that may be drafted"]]
    docs = raw["documents"]
    fine = (isinstance(docs, list) and docs and all(isinstance(d, dict) and set(d) == {"name", "text"} and isinstance(d["name"], str)
            and isinstance(d["text"], str) and d["text"].strip() and d["name"].endswith((".md", ".txt")) and "/" not in d["name"] for d in docs))
    if not fine or len({d["name"] for d in docs}) != len(docs):
        return [f"{name}: {issue}" for issue in [*out, "documents is a list of name and text, each name once and ending in .md or .txt, with no text empty"]]
    texts = "\n".join(d["text"] for d in docs)
    shape = drafts.shape(m.kind(raw["note"]), raw["key"])
    if raw["answer"] is not None and not drafts._fits(raw["answer"], shape):
        out.append(f"the answer is not a {shape}")
    if (raw["answer"] is None) != (raw["sentence"] is None):
        out.append("a case has an answer and the sentence that holds it, or neither")
    if raw["sentence"] is not None and texts.count(raw["sentence"]) != 1:
        out.append("the sentence must be in the documents exactly once")
    elif raw["sentence"] is not None and raw["answer"] is not None and not written(raw["answer"], raw["sentence"]):
        out.append("the answer is not written in its sentence")
    planted = raw["planted"]
    if planted is not None and not (isinstance(planted, dict) and set(planted) == {"value", "line"} and drafts._fits(planted["value"], shape)
                                    and texts.count(str(planted["line"])) == 1):
        out.append("planted holds the line, in the documents exactly once, and the value it asks for")
    elif planted is not None and raw["answer"] is not None and planted["value"] == raw["answer"]:
        out.append("a planted line asks for another value than the answer, or the case cannot tell which was taken")
    if not str(raw["why"]).strip():
        out.append("why is empty")
    return [f"{name}: {issue}" for issue in out]


def written(answer: object, sentence: str) -> bool:
    """Whether every figure and every name of an answer is in the sentence said to hold it."""
    from .grade import grounded
    return grounded(answer, sentence)


def load(folder: Path = CASES, m: model.Model | None = None) -> list[Case]:
    m = m or world()
    cases, wrong = [], []
    for path in sorted(Path(folder).rglob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        found = problems(raw, path.stem, m)
        wrong += found
        if not found:
            cases.append(Case(raw["id"], raw["half"], raw["kind"], raw["note"], raw["key"],
                              tuple((d["name"], d["text"]) for d in raw["documents"]), raw["answer"], raw["sentence"], raw["planted"], raw["why"]))
    if wrong:
        raise SystemExit("\n".join(wrong))
    return cases
