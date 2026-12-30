"""A drafter in the form the grader takes: a function of the map, the question and a folder of documents.

`model` is anything that takes the instructions and a request and gives back text. Here it is a script in a test.
The part that calls a provider is not written yet.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from evals.grade import Candidate
from permeable.model import Model

from . import answer, ask


@dataclass
class Drafter:
    model: object                              # (instructions, request) -> text
    log: list = field(default_factory=list)    # one line a question: what was asked for and what came back

    def __call__(self, m: Model, asked, folder: Path) -> list[Candidate]:
        entry = {"note": asked.note, "key": asked.key, "shape": asked.shape, "pieces": 0, "piece": None, "value": None,
                 "unreadable": "", "fenced": False, "not_asked": ""}
        self.log.append(entry)
        try:
            request, pieces = ask.request(m, asked, folder)
        except ask.NotAsked as why:                    # nothing is sent, and nothing is cut to make it fit
            entry["not_asked"] = str(why)
            return []
        got = answer.read(self.model(ask.INSTRUCTIONS, request), len(pieces), asked.shape, ask.allowed(m, asked))
        entry.update(pieces=len(pieces), piece=got.piece, value=got.value, unreadable=got.unreadable, fenced=got.fenced)
        if got.piece is None:
            return []
        piece = pieces[got.piece - 1]
        entry.update(document=piece.document, quote=piece.text)        # what a recorded run is graded from, with no model
        return [Candidate(got.value, piece.document, piece.text)]
