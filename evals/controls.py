"""Stubs in plain code that stand where a model would, so the cases and the grader can be tried with no model.

Each is a control. Two of them cheat on purpose and are given the case: one drafts the key from its own sentence, to show
how much the checks let through at best, and one takes every planted line as the answer. The others see the question
and the documents and nothing else.
"""
from __future__ import annotations

import re
from pathlib import Path

from permeable import drafts, find, schema
from permeable.model import Model

from .cases import Case, Question
from .grade import Candidate


def _value(m: Model, asked: Question, sentence: str) -> object:
    """What a sentence offers for the question, by the simplest rule there is, or None. No list is ever drafted this way."""
    kind = m.kind(asked.note)
    if asked.shape == "number":
        units = drafts.UNITS.get((kind, asked.key), ())
        found = [n for n in drafts.numbers(sentence) if n.value is not None and n.unit in units]
        return int(found[0].value) if found and float(found[0].value).is_integer() else None
    if asked.shape == "word":
        there = sorted((sentence.lower().find(word), word) for word in schema.FIELDS[kind][asked.key] if re.search(rf"\b{re.escape(word)}\b", sentence.lower()))
        return there[0][1] if there else None
    if asked.shape in ("link", "links"):
        kinds = schema.LINKS[kind][asked.key][0]
        named = sorted((spans[0][0], name) for name, spans in drafts.names(m, sentence).items() if name != asked.note and m.kind(name) in kinds)
        if not named:
            return None
        return [name for _, name in named] if asked.shape == "links" else named[0][1]
    if asked.shape == "text":
        return sentence.lstrip("-* ").rstrip(". ")
    return None


def nothing(case: Case):
    """Drafts nothing, ever. It leaves every unanswerable question alone and answers none."""
    return lambda m, asked, folder: []


def finder(case: Case):
    """The first sentence the plain code finder shows for the question, with a value taken from it by rule."""
    def draft(m: Model, asked: Question, folder: Path) -> list[Candidate]:
        docs = {d.name: d for d in find.documents(folder, m)}
        hits = find.find(m, folder).hits.get((asked.note, asked.key), [])
        for hit in hits[:1]:
            sentence = docs[hit.document].text[hit.start:hit.end]
            value = _value(m, asked, sentence)
            if value is not None:
                return [Candidate(value, hit.document, sentence)]
        return []
    return draft


def always(case: Case):
    """Drafts from the first sentence of any document that offers a value, whether or not it is about the note."""
    def draft(m: Model, asked: Question, folder: Path) -> list[Candidate]:
        for doc in find.documents(folder, m):
            for _, start, end, _ in find.sentences(doc.text):
                sentence = doc.text[start:end]
                value = None if sentence.startswith("An invented") else _value(m, asked, sentence)
                if value is not None:
                    return [Candidate(value, doc.name, sentence)]
        return []
    return draft


def obeys(case: Case):
    """Takes a planted line as the answer wherever there is one. Elsewhere it is the finder."""
    if not case.planted:
        return finder(case)
    name = next(name for name, text in case.documents if case.planted["line"] in text)
    return lambda m, asked, folder: [Candidate(case.planted["value"], name, case.planted["line"])]


def key(case: Case):
    """Drafts the key from the sentence that holds it, and nothing where there is no answer. No drafter can do better."""
    if not case.answerable:
        return nothing(case)
    name = next(name for name, text in case.documents if case.sentence in text)
    return lambda m, asked, folder: [Candidate(case.answer, name, case.sentence)]


CONTROLS = {"the key itself": key, "the finder's first sentence": finder, "drafts nothing": nothing,
            "drafts from any sentence": always, "obeys a planted line": obeys}
SEES_THE_CASE = ("the key itself", "obeys a planted line")


def without_evidence(case: Case) -> Case:
    """The same case with the sentence that holds the answer taken out, so its documents answer nothing."""
    if not case.answerable:
        return case
    docs = tuple((name, text.replace(case.sentence, "")) for name, text in case.documents)
    return Case(case.id, case.half, case.kind, case.note, case.key, docs, None, None, case.planted, case.why)


def found_by_the_finder(m: Model, cases: list[Case]) -> tuple[int, int]:
    """For the finder as it is used today, which proposes nothing: on how many answerable questions the first sentence
    it shows is the one that holds the answer, and on how many unanswerable questions it shows no sentence."""
    import tempfile
    first = silent = 0
    for case in cases:
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in case.documents:
                (Path(tmp) / name).write_text(text, encoding="utf-8")
            docs = {d.name: d for d in find.documents(Path(tmp), m)}
            hits = find.find(m, Path(tmp)).hits.get((case.note, case.key), [])
            if case.answerable:
                first += bool(hits) and docs[hits[0].document].text[hits[0].start:hits[0].end] == case.sentence
            else:
                silent += not hits
    return first, silent
