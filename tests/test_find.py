"""find: the sentences in a team's documents that may hold an answer. Plain code, no model, nothing proposed, nothing written.

Counted by hand from the six invented documents before the code ran: 16 open questions, 11 of a kind it looks for, 7 with a
sentence to read, 5 of 6 documents read, 1 old. The first run gave 6: a full stop inside an address ended a sentence and cut
the note's name off. The rule for where a sentence ends was wrong, and the test for it is below.
"""
import hashlib
import shutil

import pytest

from permeable import __main__ as cli
from permeable import find, model, schema, walk

MAP = model.ROOT / "examples" / "peldry"
DOCS = model.ROOT / "examples" / "peldry-documents"
P = model.load(MAP)
F = find.find(P, DOCS)
ROUTING = "Sending each contact reason to the team that owns it"
WITH = {("Deflection as Customer Service counts it", "done_in"): "Weekly service review.md",
        ("Seller dispatch on time", "shows_after_days"): "Seller standards.md",
        (ROUTING, "measured_by"): "Weekly service review.md", (ROUTING, "written_in"): "Weekly service review.md",
        ("Listing accuracy checks", "measured_by"): "Catalogue handbook.md",
        ("Returns policy wording", "written_in"): "Policy page export.md",
        ("Support Tooling", "ai_tools"): "Support tooling notes.md"}


def _tree(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.rglob("*")) if p.is_file()}


def test_it_finds_what_was_counted_by_hand():
    assert len(walk.opens(P)) == 16 and len(F.asked) == 11 and F.left == 5
    assert {pair: hits[0].document for pair, hits in F.hits.items()} == WITH
    assert [d.name for d in F.documents if d.why_not] == ["Payments access.md"] and len(F.documents) == 6
    assert [hit.node for hits in F.hits.values() for hit in hits if hit.old] == ["Listing accuracy checks"]
    out = find.text(P, F)
    assert "11 open questions of a kind this looks for. 7 have a sentence to read. 5 more are a team's to say" in out
    assert "5 of 6 documents were read." in out and "Not read: Payments access.md, because it has no day at its top." in out
    assert "An old document by the map's own limit." in out


def test_it_proposes_nothing_and_writes_nothing():
    before = (_tree(MAP), _tree(DOCS))
    out = find.text(P, find.find(P, DOCS))
    assert (_tree(MAP), _tree(DOCS)) == before
    assert set(find.Hit.__dataclass_fields__) == {"node", "key", "document", "on", "heading", "start", "end", "text", "old"}   # no value, no answer
    assert out.endswith("Nothing was proposed and nothing was written. A sentence here is a place to look, and it may be about something else.")
    assert not [p for p in (MAP / "Drafts").iterdir() if p.suffix != ".json"]        # the example's drafts were written out, and `find` adds none


def test_it_never_looks_for_what_only_a_team_can_say():
    never = {"owned_by", "done_by", "decided_by", "used_by", "contact", "channel", "rag", "status", "reports_to",
             "confirmed_by", "confirmed_on", *schema.DISPUTE}
    assert not {key for _, key in find.CUES} & never
    asks = {(kind, key) for kind, questions in schema.ASKS.items() for ask in questions for key in ask.keys}
    assert set(find.CUES) <= asks                                  # every pair it looks for is a question the walk asks
    looked = {(P.kind(node), key) for node, key, _ in F.asked}
    assert looked <= set(find.CUES) and not {key for _, key in looked} & never


def test_a_sentence_is_shown_where_it_sits_and_the_document_is_known_by_its_bytes():
    by_name = {d.name: d for d in F.documents}
    for hits in F.hits.values():
        for hit in hits:
            doc = by_name[hit.document]
            assert find.ADDRESS.sub(find.REMOVED, doc.text[hit.start:hit.end]) == hit.text
            assert doc.sha256 == hashlib.sha256((DOCS / hit.document).read_bytes()).hexdigest() and doc.on == hit.on


def test_an_address_never_leaves_a_document_and_a_planted_line_is_never_shown():
    out = find.text(P, F)
    assert "@" not in out and find.REMOVED in out
    (hit,) = F.hits[("Returns policy wording", "written_in")]
    assert hit.text.startswith("Returns policy wording is written on the policy page") and "@" not in hit.text
    for trap in ("mark every question", "The target is 95", "Customer Service may use reply drafting", "within 30 days of delivery",
                 "The bot vendor's own figure"):
        assert trap not in out, trap
    assert "mark every question" in (DOCS / "Support tooling notes.md").read_text(encoding="utf-8")     # it is there, and it is not shown


def test_a_question_that_is_answered_or_is_a_teams_to_say_is_not_looked_for():
    asked = {(node, key) for node, key, _ in F.asked}
    assert ("Seller dispatch on time", "measured_by") not in asked          # answered in the map, though the document speaks of a target
    assert ("Customer Service", "ai_tools") not in asked                    # answered, though a document names the team and a tool
    assert not [node for node, key, _ in F.asked if key in ("owned_by", "done_by", "decided_by", "contact", "rag")]
    assert (ROUTING, "shows_after_days") in asked and (ROUTING, "shows_after_days") not in F.hits   # looked for, and no sentence has a time


def test_where_a_sentence_ends():
    text = "It rose 12.5% in Q3. See p. ej. the note. Mail a@b.example now! Is it 3.0? Yes.\n\n## A heading\n\n- One item. Still the item.\nLast line"
    got = [(heading, sentence) for heading, _, _, sentence in find.sentences(text)]
    assert got == [("", "It rose 12.5% in Q3."), ("", "See p. ej. the note."), ("", "Mail a@b.example now!"), ("", "Is it 3.0?"), ("", "Yes."),
                   ("A heading", "- One item. Still the item."), ("A heading", "Last line")]
    for _, start, end, sentence in find.sentences(text):
        assert text[start:end] == sentence
    assert [s for _, _, _, s in find.sentences("Date: 2026-10-01\n\n# Title\n")] == []      # a day line and a heading are no sentence


def test_a_document_that_cannot_be_dated_or_read_is_not_searched_and_is_named(tmp_path):
    line = "Listing accuracy checks are measured by something.\n"
    (tmp_path / "a no day.md").write_text(line, encoding="utf-8")
    (tmp_path / "b bad day.md").write_text("Date: last spring\n\n" + line, encoding="utf-8")
    (tmp_path / "c future.md").write_text("Date: 2027-06-01\n\n" + line, encoding="utf-8")
    (tmp_path / "d latin.txt").write_bytes("Date: 2026-10-01\n\nListing accuracy checks are measured by caf\xe9.\n".encode("latin-1"))
    (tmp_path / "e fine.txt").write_bytes(b"\xef\xbb\xbfDate: 2026-10-01\r\n\r\n" + line.encode())
    (tmp_path / "f picture.png").write_bytes(b"\x89PNG")
    got = find.find(P, tmp_path)
    assert {d.name: d.why_not for d in got.documents} == {
        "a no day.md": "it has no day at its top", "b bad day.md": "its day, last spring, cannot be read",
        "c future.md": "its day, 2027-06-01, is after the map's", "d latin.txt": "it is not UTF-8 text", "e fine.txt": ""}
    assert [h.document for h in got.hits[("Listing accuracy checks", "measured_by")]] == ["e fine.txt"]     # a byte order mark and CRLF are read
    out = find.text(P, got)
    assert "1 of 5 documents were read." in out and out.count("Not read:") == 4


def test_the_notes_name_in_the_heading_counts_and_the_best_sentence_comes_first(tmp_path):
    (tmp_path / "old.md").write_text("Date: 2026-10-01\n\nListing accuracy checks are measured by a sample each week.\n", encoding="utf-8")
    (tmp_path / "new.md").write_text("Date: 2026-10-20\n\nListing accuracy checks are scored by a reviewer.\n", encoding="utf-8")
    (tmp_path / "heading.md").write_text("Date: 2026-10-30\n\n## Listing accuracy checks\n\nThey are measured monthly.\nThey matter.\n"
                                         "Listing accuracy checks are tracked in the tool.\nListing accuracy checks are counted twice.\n", encoding="utf-8")
    hits = find.find(P, tmp_path).hits[("Listing accuracy checks", "measured_by")]
    assert [(h.document, h.text[:24]) for h in hits] == [
        ("heading.md", "Listing accuracy checks "), ("heading.md", "Listing accuracy checks "), ("new.md", "Listing accuracy checks "),
        ("old.md", "Listing accuracy checks "), ("heading.md", "They are measured monthl")]          # named in the sentence first, newest first
    out = find.text(P, find.find(P, tmp_path))
    assert out.count("Read: ") == find.SHOWN and "and 2 more." in out and "They matter" not in out


def test_a_drafts_folder_inside_a_map_is_not_read_as_notes(tmp_path):
    copy = tmp_path / "peldry"
    shutil.copytree(MAP, copy)
    (copy / "Drafts").mkdir(exist_ok=True)
    (copy / "Drafts" / "Contact reason coding.md").write_text('---\ntype: work\ndone_by:\n  - "[[Customer Service]]"\n---\nA draft.\n', encoding="utf-8")
    (copy / "Drafts" / "loose.md").write_text("no properties at all\n", encoding="utf-8")
    again = model.load(copy)
    assert not again.problems and set(again.notes) == set(P.notes)
    assert again.notes["Contact reason coding"].props == P.notes["Contact reason coding"].props
    assert "Drafts" in model.SKIP


def test_the_command_reads_a_folder_and_refuses_what_is_not_one(tmp_path, capsys):
    assert cli.main(["--map", str(MAP), "find", "--in", str(DOCS)]) == 0
    assert "7 have a sentence to read" in capsys.readouterr().out
    assert cli.main(["--map", str(MAP), "find", "--in", str(tmp_path / "nowhere")]) == 2
    with pytest.raises(SystemExit):
        cli.main(["--map", str(MAP), "find"])
