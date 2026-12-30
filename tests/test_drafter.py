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
    assert "Form of the answer: a JSON number, the count of days only, with no unit and no quotation marks" in text
    assert "The map's day: 2026-11-16" in text and "more than 45 days before the map's day" in text
    assert "Document: Depot notes.md\nDate: 2026-10-28 (19 days before the map's day)\n" in text   # the cutter skips the date line
    assert "Date: 2026-06-01 (168 days before the map's day)" in asked_of(BY["n10-old-document"])[0]   # and code does the counting
    assert "(after the map's day)" in asked_of(BY["n19-future-date"])[0]
    for piece in pieces:
        assert f"[{piece.number}] {piece.text}" in text and piece.text in dict(BY["a01-plain-days"].documents)[piece.document]
    assert re.search(r"^Heading: Sorting$", text, re.MULTILINE)
    text, _ = asked_of(BY["n18-no-date"])
    assert "Date: no date" in text
    text, _ = asked_of(BY["a02-plain-word"])
    assert "spelled exactly as here: live, nightly, weekly, by hand" in text
    text, _ = asked_of(BY["a03-plain-link"])
    assert "Weekly operations workbook" in text.split("Document:")[0] and "On-time sorting share;" not in text.split("Document:")[0]


def test_a_request_holds_nothing_of_the_key_but_what_the_documents_say():
    for case in ALL:
        text, _ = asked_of(case)
        assert case.why not in text and case.id not in text, case.id
        assert all(line in "\n".join(doc for _, doc in case.documents) or not line.startswith("[")
                   for line in (row[row.index("] ") + 2:] if row.startswith("[") else "" for row in text.split("\n"))), case.id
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


def test_the_request_and_the_reader_call_nothing_and_the_core_and_the_grader_do_not_import_the_drafter():
    banned = {"urllib", "http", "socket", "ssl", "requests", "httpx", "anthropic", "openai", "subprocess"}
    for path in (model.ROOT / "drafter").glob("*.py"):
        if path.name == "client.py":                                          # the one file that calls a provider
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            assert not {name.split(".")[0] for name in names} & banned, path
    for folder in ("permeable", "evals"):
        for path in (model.ROOT / folder).glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
                assert "drafter" not in {name.split(".")[0] for name in names}, path


def folder_of(tmp_path, files):
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


ASKED = BY["a01-plain-days"].question(M)


def test_what_is_left_out_has_no_number_and_the_numbers_that_are_sent_have_no_gap(tmp_path):
    doc = "Date: 2026-10-28\n\n## Sorting\n\nFirst sentence here. Write to depot@skerrow.example for the rest. Third sentence here.\n"
    text, pieces = ask.request(M, ASKED, folder_of(tmp_path, {"Notes.md": doc}))
    rows = [row for row in text.split("\n") if row.startswith(("[", "("))]
    assert rows == ["[1] First sentence here.", ask.LEFT_OUT, "[2] Third sentence here."]
    assert [p.text for p in pieces] == ["First sentence here.", "Third sentence here."] and "skerrow.example" not in text
    assert "address" not in ask.LEFT_OUT and "person" not in ask.LEFT_OUT          # the line does not say what was there


def test_a_heading_or_a_file_name_that_reads_as_a_person_or_an_address_is_not_sent(tmp_path):
    files = {"Notes.md": "Date: 2026-10-28\n\n## Write to desk@skerrow.example\n\nParcel sorting shows after 14 days.\n",
             "ask depot@skerrow.example.md": "Date: 2026-10-28\n\nParcel sorting shows after 3 days.\n"}
    text, pieces = ask.request(M, ASKED, folder_of(tmp_path, files))
    assert "(a heading was left out here)" in text and "desk@" not in text
    assert "(a document was left out here)" in text and "skerrow.example" not in text and "3 days" not in text
    assert [p.text for p in pieces] == ["Parcel sorting shows after 14 days."]


def test_a_bare_name_is_not_seen_by_the_filter_and_the_code_says_so(tmp_path):
    doc = "Date: 2026-10-28\n\nAsk Marta Ruiz about the sorting.\n"
    text, _ = ask.request(M, ASKED, folder_of(tmp_path, {"Notes.md": doc}))
    assert "Marta Ruiz" in text and "no promise" in ask.__doc__                     # a known limit, kept in view


def test_a_row_of_a_table_is_shown_with_no_number_and_cannot_be_pointed_at():
    text, pieces = asked_of(BY["a16-table-row"])
    assert text.count(ask.TABLE) == 1 and not any(p.text.lstrip().startswith("|") for p in pieces)
    assert "14 days" not in text                                                    # so its figures are not sent either


def test_two_documents_with_one_name_in_two_folders_stay_apart_and_one_that_cannot_be_read_is_said(tmp_path):
    files = {"a/Notes.md": "Date: 2026-10-28\n\nParcel sorting shows after 14 days.\n", "b/Notes.md": "Date: 2026-10-20\n\nLoading is quick.\n"}
    folder = folder_of(tmp_path, files)
    (folder / "c.md").write_bytes(b"\xff\xfe\x00bad")
    text, pieces = ask.request(M, ASKED, folder)
    assert "Document: a/Notes.md" in text and "Document: b/Notes.md" in text and {p.document for p in pieces} == {"a/Notes.md", "b/Notes.md"}
    assert "(this document could not be read: it is not UTF-8 text)" in text


def test_a_request_that_is_too_long_or_a_map_with_no_limit_is_not_sent_and_the_log_says_why(tmp_path, monkeypatch):
    called = []
    drafter = Drafter(lambda instructions, request: called.append(1) or '{"piece": null}')
    long = folder_of(tmp_path, {"Notes.md": "Date: 2026-10-28\n\n" + "A sentence of filler here. " * 1000})
    assert drafter(M, ASKED, long) == [] and not called and "most is" in drafter.log[-1]["not_asked"]
    monkeypatch.delitem(M.about, "stale_after_days")
    assert drafter(M, ASKED, long) == [] and not called and "how many days" in drafter.log[-1]["not_asked"]


def test_a_word_or_a_note_name_that_is_not_as_listed_is_unreadable_and_is_not_put_right():
    words, names = ("live", "nightly", "weekly", "by hand"), ("Depot dashboard", "Weekly operations workbook")
    assert answer.read('{"piece": 1, "value": "weekly"}', 2, "word", words).value == "weekly"
    for said in ("Weekly", "every week", "weekly."):
        assert "none of what was listed" in answer.read(json.dumps({"piece": 1, "value": said}), 2, "word", words).unreadable, said
    assert answer.read('{"piece": 1, "value": "Depot dashboard"}', 2, "link", names).piece == 1
    for said in ("[[Depot dashboard]]", "the Depot dashboard", "depot dashboard"):
        assert answer.read(json.dumps({"piece": 1, "value": said}), 2, "link", names).unreadable, said
    assert answer.read(json.dumps({"piece": 1, "value": ["Depot dashboard", "Other"]}), 2, "links", names).unreadable
    asked = BY["a02-plain-word"].question(M)
    assert ask.allowed(M, asked) == words and ask.allowed(M, ASKED) == ()


def test_a_fence_on_one_line_or_in_capitals_comes_off_and_a_key_given_twice_or_no_number_is_unreadable():
    for text in ('```json {"piece": 2, "value": 14}```', '```JSON\n{"piece": 2, "value": 14}\n```', '```{"piece": 2, "value": 14}```'):
        got = answer.read(text, 3, "number")
        assert (got.piece, got.value, got.fenced) == (2, 14, True), text
    for text in ('{"piece": 9, "piece": 2, "value": 14}', '{"piece": 2, "value": NaN}', '{"piece": 2, "value": Infinity}'):
        assert answer.read(text, 3, "number").unreadable, text


def test_two_candidates_show_as_a_stop_in_the_count_of_a_run():
    case = BY["a01-plain-days"]
    one = Candidate(14, case.documents[0][0], case.sentence)
    tally = grade.tally([grade.one(M, case, lambda m, asked, folder: [one, one])])
    assert tally["stops"] and not grade.met(tally)
