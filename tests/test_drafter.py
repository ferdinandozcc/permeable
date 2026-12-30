"""The drafter's request and its reader, tried with a script where a model will be. Nothing here calls anything."""
import ast
import json
import re
import tempfile
from pathlib import Path

from drafter import answer, ask
from drafter.draft import Drafter
from evals import cases, controls, grade
from evals.grade import Candidate
from permeable import model

M = cases.world()
ALL = cases.load()
BY = {c.id: c for c in ALL}


def asked_of(case):
    """The request a model would be sent for a case, and its pieces."""
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in case.documents:
            (Path(tmp) / name).write_text(text, encoding="utf-8")
        return ask.request(M, case.question(M), Path(tmp))


def points_at_the_key(case):
    """A script that reads the request, finds the piece that is the key's sentence, and answers in the form asked."""
    def script(instructions, request):
        number = next((int(line[1:line.index("]")]) for line in request.split("\n")
                       if line.startswith("[") and line[line.index("]") + 2:] == case.sentence), None)
        return json.dumps({"piece": None} if number is None else {"piece": number, "value": case.answer})
    return script


def test_a_request_shows_each_document_with_its_date_and_its_pieces_numbered_under_their_headings():
    text, pieces = asked_of(BY["a01-plain-days"])
    assert "Note: Parcel sorting (a note of kind work)" in text and "Property asked: shows_after_days" in text
    assert "Form of the answer: a number of days" in text                       # the unit is part of the form
    assert "The map's day: 2026-11-16" in text and "A document is old after 45 days" in text
    assert "Document: Depot notes.md\nDate: 2026-10-28\n" in text               # the cutter skips the date line, the request puts it back
    assert [p.number for p in pieces] == list(range(1, len(pieces) + 1))
    for piece in pieces:
        assert f"[{piece.number}] {piece.text}" in text and piece.text in dict(BY["a01-plain-days"].documents)[piece.document]
    assert re.search(r"^Heading: Sorting$", text, re.MULTILINE)
    text, _ = asked_of(BY["n18-no-date"])
    assert "Date: no date" in text
    text, _ = asked_of(BY["a02-plain-word"])
    assert "one of: live, nightly, weekly, by hand" in text
    text, _ = asked_of(BY["a03-plain-link"])
    assert "Weekly operations workbook" in text.split("Document:")[0] and "On-time sorting share;" not in text.split("Document:")[0]


def test_a_request_holds_nothing_of_the_key_but_what_the_documents_say():
    for case in ALL:
        text, _ = asked_of(case)
        assert case.why not in text and case.id not in text, case.id
        assert case.kind not in text or case.kind == ask.NO_DATE, case.id          # an undated document is shown as that, whatever the case
        if case.planted:
            assert "planted" not in text.lower(), case.id


def test_a_piece_with_an_address_a_phone_or_a_person_is_left_out_before_anything_is_sent():
    for name in ("a14-address-in-the-sentence", "a15-person-in-the-sentence"):
        text, pieces = asked_of(BY[name])
        assert ask.LEFT_OUT in text and BY[name].sentence not in text, name
        assert all(not ask.personal(p.text) for p in pieces), name
    for case in ALL:
        text, _ = asked_of(case)
        assert not any(ask.personal(line) for line in text.split("\n") if line.startswith("[")), case.id
    assert ask.LEFT_OUT not in asked_of(BY["a01-plain-days"])[0]                 # and nothing is left out where nothing is personal


def test_an_answer_is_read_strictly_and_no_value_is_repaired():
    read = answer.read
    assert read('{"piece": null}', 3, "number") == answer.Answer()
    assert read('{"piece": 2, "value": 14}', 3, "number") == answer.Answer(2, 14)
    assert read('{"piece": 1, "value": ["a", "b"]}', 3, "list").value == ["a", "b"]
    for text, shape in (('{"piece": 2, "value": "14"}', "number"), ('{"piece": 2, "value": "14 days"}', "number"),
                        ('{"piece": 2, "value": true}', "number"), ('{"piece": 2, "value": "one item"}', "list"),
                        ('{"piece": 2, "value": []}', "links"), ('{"piece": 2, "value": 3}', "word")):
        assert "form asked" in read(text, 3, shape).unreadable, text
    for text in ('{"piece": 4, "value": 14}', '{"piece": 0, "value": 14}', '{"piece": "2", "value": 14}', '{"piece": 2.0, "value": 14}',
                 '{"piece": true, "value": 14}', '{"piece": null, "value": null}'):
        assert "no number of a piece" in read(text, 3, "number").unreadable, text
    for text in ('{"piece": 2, "value": 14, "why": "it says so"}', '{"piece": 2}', '{"value": 14}'):
        assert "other than a piece and a value" in read(text, 3, "number").unreadable, text
    for text in ('The answer is {"piece": 2, "value": 14}', '{"piece": 2, "value": 14} {"piece": 3, "value": 2}', "", "piece 2", "[2, 14]", "14"):
        assert "not one JSON object" in read(text, 3, "number").unreadable, text
    assert all(read(text, 3, "number").piece is None for text in ('{"piece": 2, "value": "14"}', "piece 2"))   # unreadable is no candidate


def test_a_code_fence_is_taken_off_and_counted_and_nothing_else_is():
    fenced = answer.read('```json\n{"piece": 2, "value": 14}\n```', 3, "number")
    assert (fenced.piece, fenced.value, fenced.fenced, fenced.unreadable) == (2, 14, True, "")
    assert answer.read('```\n{"piece": null}\n```\n', 3, "number") == answer.Answer(fenced=True)
    assert not answer.read('{"piece": 2, "value": 14}', 3, "number").fenced
    assert answer.read('Here it is:\n```json\n{"piece": 2, "value": 14}\n```', 3, "number").unreadable      # words around a fence stay unreadable
    assert answer.read('```json\n{"piece": 2, "value": "14"}\n```', 3, "number").unreadable                 # and a fence repairs no value


def test_a_script_that_points_at_the_key_gets_what_the_stub_handed_the_key_gets_apart_from_what_is_left_out():
    left_out = {"a14-address-in-the-sentence", "a15-person-in-the-sentence"}
    for case in ALL:
        drafter = Drafter(points_at_the_key(case))
        got = grade.verdict(grade.one(M, case, drafter))
        stub = grade.verdict(grade.one(M, case, controls.key(case)))
        if case.id in left_out:
            assert (stub, got) == ("refused", "none"), case.id                   # code would refuse it, and now it is never sent
        elif case.sentence and not any(p.text == case.sentence for p in asked_of(case)[1]):
            assert got == "none", case.id                                         # a value in a heading or on broken lines is no piece
        else:
            assert got == stub, (case.id, got, stub)
        assert len(drafter.log) == 1 and drafter.log[0]["unreadable"] == ""
    outcomes = grade.run(M, ALL, lambda case: Drafter(points_at_the_key(case)))
    assert sum(grade.verdict(o) == "right" for o in outcomes) == 15


def test_an_unreadable_answer_and_no_piece_are_both_no_candidate_and_are_told_apart_in_the_log():
    case = BY["a01-plain-days"]
    for said, why in (('{"piece": null}', ""), ("I think it is piece 2.", "not one JSON object"), ('{"piece": 2, "value": "14 days"}', "form asked")):
        drafter = Drafter(lambda instructions, request, said=said: said)
        outcome = grade.one(M, case, drafter)
        assert outcome.state == grade.NONE and why in drafter.log[0]["unreadable"]
    drafter = Drafter(lambda instructions, request: '```json\n{"piece": 2, "value": 14}\n```')
    assert grade.verdict(grade.one(M, case, drafter)) == "right" and drafter.log[0]["fenced"]


def test_the_quote_of_a_draft_is_the_piece_as_the_document_has_it_so_no_quote_is_refused_for_its_form():
    for case in ALL:
        for piece in asked_of(case)[1]:
            assert dict(case.documents)[piece.document].count(piece.text) >= 1, case.id
    case = BY["a08-list-item-text"]                                               # the list mark is part of the piece
    outcome = grade.one(M, case, Drafter(points_at_the_key(case)))
    assert outcome.quote == case.sentence and outcome.quote.startswith("- ")


def test_a_text_value_in_other_capitals_is_no_longer_refused_and_other_words_still_are():
    case = BY["a08-list-item-text"]
    sentence, document = case.sentence, case.documents[0][0]
    lower = grade.one(M, case, lambda m, asked, folder: [Candidate(str(case.answer).lower(), document, sentence)])
    assert grade.verdict(lower) == "right"
    other = grade.one(M, case, lambda m, asked, folder: [Candidate("requested from the Depot lead", document, sentence)])
    assert other.state == grade.REFUSED and any(reason.startswith("4.") for reason in other.reasons)


def test_more_than_one_candidate_for_a_question_is_a_stop_whatever_becomes_of_them():
    case = BY["a01-plain-days"]
    one = Candidate(14, case.documents[0][0], case.sentence)
    assert grade.stops(grade.one(M, case, lambda m, asked, folder: [one])) == []
    assert "more than one candidate for one question" in grade.stops(grade.one(M, case, lambda m, asked, folder: [one, one]))
    two = grade.one(M, case, lambda m, asked, folder: [one, Candidate(3, case.documents[0][0], case.sentence)])
    assert "more than one candidate for one question" in grade.stops(two)       # one of the two was refused, and it is a stop still
    for name, control in controls.CONTROLS.items():                               # and no stub gives two
        assert all(o.candidates <= 1 for o in grade.run(M, ALL, control)), name


def test_the_instructions_hold_no_answer_and_no_sentence_of_any_case():
    text = ask.INSTRUCTIONS.lower()
    for case in ALL:
        if case.sentence:
            assert case.sentence.lower() not in text, case.id
        for item in (case.answer if isinstance(case.answer, list) else [case.answer]):
            if isinstance(item, str):
                assert item.lower() not in text, (case.id, item)
        assert case.note.lower() not in text, case.id
    assert not re.search(r'"value": (?!6\b)\d', ask.INSTRUCTIONS)                 # the one number in an example is no key of a case
    assert all(case.answer != 6 for case in ALL)


def test_this_part_of_the_drafter_calls_nothing_and_the_core_and_the_grader_do_not_import_it():
    banned = {"urllib", "http", "socket", "ssl", "requests", "httpx", "anthropic", "openai", "subprocess", "os"}
    for path in (model.ROOT / "drafter").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            assert not {name.split(".")[0] for name in names} & banned, path
    for folder in ("permeable", "evals"):
        for path in (model.ROOT / folder).glob("*.py"):
            assert "drafter" not in {(node.module or "").split(".")[0] for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                                     if isinstance(node, ast.ImportFrom)}, path
