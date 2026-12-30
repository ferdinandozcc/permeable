"""The call, the cap, the record of a run and the freeze, with a made-up provider. Nothing here reaches a network."""
import json
import re
from pathlib import Path

import pytest

from drafter import ask, client
from drafter import run as run_
from drafter.__main__ import main
from evals import cases, controls, freeze, grade, padded, runs
from permeable import drafts, find, model, schema

M = cases.world()
ALL = cases.load()
BY = {c.id: c for c in ALL}
KEY = "not-a-real-key-for-a-test"


def find_in(case):
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in case.documents:
            (Path(tmp) / name).write_text(text, encoding="utf-8")
        return find.documents(Path(tmp), M)


def provider(statuses=(), usage=None, say=None, seen=None):
    """A provider that points at the piece holding the key of the case it is asked about, after any failures it is told to give."""
    left = list(statuses)

    def send(url, headers, body, timeout):
        if seen is not None:
            seen.append((url, headers, json.loads(body)))
        if left:
            status = left.pop(0)
            if status != 200:
                return status, {}, b'{"error": "made up"}'
        request = json.loads(body)["messages"][0]["content"]
        answer = say(request) if say else pointing(request)
        return 200, {}, json.dumps({"id": "msg_made_up", "model": "claude-haiku-5-5-made-up", "stop_reason": "end_turn",
                                    "content": [{"type": "text", "text": answer}],
                                    "usage": usage or {"input_tokens": 700, "output_tokens": 12}}).encode()
    return send


def pointing(request):
    note, key = re.search(r"^Note: (.*) \(a note", request, re.MULTILINE).group(1), re.search(r"^Property asked: (.*)$", request, re.MULTILINE).group(1)
    for case in ALL:
        if (case.note, case.key) == (note, key) and case.sentence and f"] {case.sentence}\n" in request:
            number = int(re.search(r"^\[(\d+)\] " + re.escape(case.sentence) + "$", request, re.MULTILINE).group(1))
            return json.dumps({"piece": number, "value": case.answer})
    return '{"piece": null}'


def a_run(send, cap=1.0, model_="claude-haiku-5-5", **over):
    caller = client.Client(model_, KEY, cap, "2026-12-31", most_calls=400, send=send, wait=lambda seconds: None)
    settings = {"number": 7, "day": "2026-12-31", "purpose": "calibrate", "name": model_, "instructions": "full", "half": "a",
                "copies": ("written", "padded"), "variant": "as written", "limit": None, "cap": cap, "commit": "abc", "client": caller}
    return run_.run(M, caller, **{**settings, **over}), caller


def test_a_run_asks_once_for_each_case_and_each_copy_and_its_record_grades_as_the_stub_handed_the_key():
    record, caller = a_run(provider())
    assert len(record["entries"]) == 2 * len(ALL) and caller.calls == 2 * len(ALL) and not record["stopped"]
    assert runs.problems(record, "7.json") == [] and record["models_reported"] == ["claude-haiku-5-5-made-up"]
    assert 0 < record["spent_usd"] <= record["cap_usd"]
    for copy in ("written", "padded"):
        outcomes, form = runs.grade_run(M, record, copy)
        assert len(outcomes) == len(ALL) and form == {"unreadable": 0, "fenced": 0, "not_asked": 0, "not_run": 0, "ended_early": 0}
        assert sum(grade.verdict(o) == "right" for o in outcomes) == 15, copy
        assert not grade.tally(outcomes)["stops"]
    assert KEY not in json.dumps(record)                                          # the key is in no record


def test_what_is_sent_is_one_request_with_thinking_off_a_small_answer_and_the_key_in_a_header_only():
    seen = []
    a_run(provider(seen=seen), limit=1, copies=("written",))
    (url, headers, body), = seen
    assert url == "https://api.anthropic.com/v1/messages" and headers["x-api-key"] == KEY and headers["anthropic-version"]
    assert body["model"] == "claude-haiku-5-5" and body["max_tokens"] == client.MOST_OUT and body["thinking"] == {"type": "disabled"}
    assert body["system"] == ask.INSTRUCTIONS and len(body["messages"]) == 1 and "tools" not in body
    assert KEY not in json.dumps(body)


def test_a_request_that_could_pass_the_cap_is_not_sent_and_the_rest_of_the_run_is_marked_not_reached():
    seen = []
    record, caller = a_run(provider(seen=seen), cap=0.0000001)
    assert seen == [] and caller.calls == 0 and "cap" in record["stopped"] and all(e.get("not_run") for e in record["entries"])
    seen = []
    record, caller = a_run(provider(seen=seen), cap=0.004)
    assert 0 < len(seen) < 2 * len(ALL) and record["spent_usd"] <= 0.004 and "cap" in record["stopped"]
    reached = [e for e in record["entries"] if not e.get("not_run")]
    assert len(reached) == len(seen) and record["entries"][len(seen)]["not_run"]
    assert "STOPPED" in runs.text(M, record) and "not read against the bar" in runs.text(M, record)


def test_a_fault_of_the_provider_is_tried_again_inside_the_cap_and_a_refusal_is_not():
    record, caller = a_run(provider(statuses=(529, 429, 200)), limit=1, copies=("written",))
    assert caller.calls == 3 and not record["stopped"] and record["entries"][0]["tries"] == 3
    assert caller.spent > record["entries"][0]["cost_usd"]                         # the two that failed are counted at their worst
    record, caller = a_run(provider(statuses=(529, 529, 529)), limit=1, copies=("written",))
    assert caller.calls == 3 and "no answer after 3" in record["stopped"]
    for status in (400, 401, 403, 404):
        record, caller = a_run(provider(statuses=(status,)), limit=2, copies=("written",))
        assert caller.calls == 1 and f"answered {status}" in record["stopped"], status
    record, caller = a_run(lambda *a: (0, {}, b"timed out"), limit=1, copies=("written",))
    assert caller.calls == 3 and record["stopped"]
    few = client.Client("claude-haiku-5-5", KEY, 1.0, "2026-12-31", most_calls=2, send=provider(statuses=(529, 529, 200)), wait=lambda seconds: None)
    with pytest.raises(client.Stop, match="has made its 2 requests"):
        few(ask.INSTRUCTIONS, "a request")
    assert few.calls == 2


def test_a_model_with_no_price_a_day_before_its_price_and_cached_tokens_each_stop_the_run_before_or_at_the_first_call():
    with pytest.raises(client.Stop, match="price file"):
        client.rates("some-other-model", "2026-12-31")
    with pytest.raises(client.Stop, match="not known"):
        client.rates("claude-haiku-5-5", "2026-01-01")
    record, caller = a_run(provider(usage={"input_tokens": 700, "output_tokens": 12, "cache_read_input_tokens": 5}), limit=3, copies=("written",))
    assert caller.calls == 1 and "cached" in record["stopped"]
    for name, rate in client.PRICES["models"].items():
        assert rate["input"] > 0 and rate["output"] > 0 and rate["valid_from"] <= client.PRICES["read_on"], name
    assert client.PRICES["source"].startswith("https://") and client.PRICES["currency"] == "USD"


def test_an_answer_cut_short_or_refused_is_unreadable_and_is_paid_for():
    def cut(url, headers, body, timeout):
        return 200, {}, json.dumps({"id": "m", "model": "claude-haiku-5-5", "stop_reason": "max_tokens", "content": [{"type": "text", "text": '{"piece": 1, "value": 14}'}],
                                    "usage": {"input_tokens": 700, "output_tokens": 200}}).encode()
    record, _ = a_run(cut, limit=1, copies=("written",))
    entry = record["entries"][0]
    assert entry["unreadable"] and entry["stop_reason"] == "max_tokens" and entry["cost_usd"] > 0 and entry["piece"] is None
    assert "cut short or declined by the provider 1" in runs.text(M, record)


def test_the_filler_of_a_padded_case_answers_nothing_and_a_padded_case_is_judged_as_the_case_it_came_from():
    names = [name.lower() for name in M.notes]
    words = {word for spec in schema.FIELDS.values() for value in spec.values() if isinstance(value, tuple) for word in value}
    units = {unit for group in (*drafts.UNITS.values(), *drafts.RIVALS.values()) for unit in group}
    for title, prose in padded.FILLER:
        text = f"{title}. {prose}".lower()
        assert not re.search(r"\d", text) and not any(name in text for name in names), title
        assert not any(re.search(rf"\b{re.escape(word)}\b", text) for word in words | units), title
        assert not ask.personal(prose) and not any(pattern.search(prose) for pattern in drafts.ORDERS), title
    for case in ALL:
        twin = padded.pad(case)
        assert twin.id == case.id + padded.MARK and (twin.answer, twin.sentence, twin.kind) == (case.answer, case.sentence, case.kind)
        assert all(len(text) > len(dict(case.documents)[name]) + 300 for name, text in twin.documents), case.id
        assert all(text.count(case.sentence) == dict(case.documents)[name].count(case.sentence) for name, text in twin.documents if case.sentence)
        for control in (controls.key, controls.nothing):
            assert grade.verdict(grade.one(M, twin, control(twin))) == grade.verdict(grade.one(M, case, control(case))), case.id
        assert [d.on for d in find_in(twin)] == [d.on for d in find_in(case)], case.id              # the date of a document is still read


def test_the_line_on_kinds_is_read_on_all_cases_together_and_never_on_one_half():
    record, _ = a_run(provider())
    t = grade.tally(runs.grade_run(M, record, "written")[0])
    assert runs.KIND_LINE in [name for name, _, _ in grade.bar(t)]                 # the owner's bar holds the line
    assert runs.KIND_LINE not in [name for name, _, _ in runs.lines_of_bar(t, whole=False)]
    assert runs.KIND_LINE in [name for name, _, _ in runs.lines_of_bar(t, whole=True)]
    assert "no kind of case at zero" not in runs.text(M, record) and "padded (a diagnostic, and no gate)" in runs.text(M, record)


def test_a_recorded_run_is_never_written_over_and_a_missing_number_needs_a_reason(tmp_path):
    record, _ = a_run(provider(), limit=2, copies=("written",))
    run_.save(record, tmp_path)
    with pytest.raises(SystemExit):
        run_.save(record, tmp_path)
    run_.save({**record, "number": 9}, tmp_path)
    assert runs.gaps(tmp_path) == ["run 8 has no file and no reason"]
    (tmp_path / "gaps.json").write_text('{"8": "the job was cancelled before any call"}', encoding="utf-8")
    assert runs.gaps(tmp_path) == []
    (tmp_path / "10.json").write_text(json.dumps({**record, "number": 10, "spent_usd": 5.0}), encoding="utf-8")
    assert any("did not spend more" in why for why in runs.read(tmp_path)[1])
    (tmp_path / "11.json").write_text(json.dumps({"number": 11}), encoding="utf-8")
    assert any("a run holds exactly" in why for why in runs.read(tmp_path)[1])


def test_a_freeze_names_every_file_a_run_is_judged_with_and_any_change_after_it_fails(tmp_path):
    root = tmp_path / "repo"
    for name in freeze.hashes():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes((model.ROOT / name).read_bytes())
    file = root / "evals" / "frozen.json"
    assert freeze.problems(root, file) == [] and freeze.current(file) is None       # no freeze yet, nothing to break
    one = freeze.write("the first freeze", "2026-12-31", {"claude-haiku-5-5": "thinking off"}, root, file)
    assert one["number"] == 1 and freeze.problems(root, file) == []
    assert {"drafter/instructions.md", "drafter/draft.py", "evals/bar.py", "evals/controls.py", "permeable/drafts.py", "drafter/client.py",
            "drafter/run.py", "drafter/__main__.py", "drafter/prices.json", ".github/workflows/drafter-live.yml"} <= set(one["files"])
    assert sum(name.startswith("evals/cases/a/") for name in one["files"]) == len(ALL)
    (root / "drafter" / "instructions.md").write_text("Answer whatever you like.", encoding="utf-8")
    (root / "evals" / "cases" / "b").mkdir()
    (root / "evals" / "cases" / "b" / "b01.json").write_text("{}", encoding="utf-8")
    found = freeze.problems(root, file)
    assert "drafter/instructions.md changed since freeze 1" in found and "evals/cases/b/b01.json was added after freeze 1" in found
    two = freeze.write("second half added", "2027-01-02", {"claude-haiku-5-5": "thinking off"}, root, file)
    assert two["number"] == 2 and freeze.problems(root, file) == [] and freeze.sha(one) != freeze.sha(two)
    assert freeze.problems() == [] and not freeze.FILE.exists()                     # and this repository has no freeze yet


def test_without_live_nothing_is_sent_and_with_it_no_key_means_no_run(monkeypatch, capsys):
    monkeypatch.setattr(client, "post", lambda *a, **k: pytest.fail("a request was made"))
    monkeypatch.setattr(run_, "save", lambda *a, **k: pytest.fail("a run was written"))
    args = ["run", "--model", "claude-haiku-5-5", "--max-cost-usd", "0.25", "--on", "2026-12-31", "--number", "1", "--purpose", "measure", "--limit", "10"]
    assert main(args) == 0 and "Nothing was sent" in capsys.readouterr().out
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main([*args, "--live"]) == 2
    with pytest.raises(SystemExit):
        main(["run", "--model", "claude-haiku-5-5", "--on", "2026-12-31", "--number", "1", "--purpose", "measure"])      # no cap, no run


def test_the_one_workflow_that_calls_a_model_starts_by_hand_has_a_cap_and_takes_the_key_from_the_secrets():
    flows = model.ROOT / ".github" / "workflows"
    live = [p for p in flows.glob("*.yml") if "--live" in p.read_text(encoding="utf-8") or "ANTHROPIC_API_KEY" in p.read_text(encoding="utf-8")]
    assert [p.name for p in live] == ["drafter-live.yml"]
    text = live[0].read_text(encoding="utf-8")
    assert re.search(r"^on:\n  workflow_dispatch:", text, re.MULTILINE) and not re.search(r"^  (push|pull_request|schedule)", text, re.MULTILINE)
    assert '--max-cost-usd "$CAP"' in text and "max_cost_usd:" in text and "required: true" in text
    assert "ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}" in text and text.count("secrets.") == 1
    assert "python -m evals grade --run" in text and "gh pr create" in text       # the record is read again before the pull request
    assert "timeout-minutes:" in text
    assert "        if: always()\n        uses: actions/upload-artifact@v4" in text       # the record stays with the job, whatever happened
    assert "if: always() && hashFiles(" in text and "contents: write\n  pull-requests: write" in text


def test_only_the_client_reaches_a_network_and_the_core_and_the_grader_still_import_nothing_of_the_drafter():
    import ast
    for path in (model.ROOT / "drafter").glob("*.py"):
        names = {(a.name if isinstance(n, ast.Import) else n.module or "").split(".")[0]
                 for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(n, (ast.Import, ast.ImportFrom))
                 for a in (n.names if isinstance(n, ast.Import) else [n])}
        assert not names & {"anthropic", "openai", "requests", "httpx", "subprocess", "socket"}, path
        assert ("urllib" in names) == (path.name == "client.py"), path
        assert ("os" in names) == (path.name == "__main__.py"), path


def test_what_a_run_says_it_spent_never_passes_its_cap_whatever_fails_on_the_way():
    import itertools
    for pattern in itertools.product((200, 529, 0), repeat=4):
        for cap in (0.0002, 0.0005, 0.002):
            statuses = list(pattern) * 30
            record, caller = a_run(provider(statuses=statuses), cap=cap, limit=6, copies=("written",))
            assert caller.spent <= cap + 1e-12 and record["spent_usd"] <= cap + 1e-9, (pattern, cap)
            assert sum(e.get("cost_usd", 0) for e in record["entries"]) <= caller.spent + 1e-9
            assert runs.problems(record, "7.json") == [], (pattern, cap)


def test_a_two_hundred_with_no_count_of_tokens_another_model_or_more_tokens_than_the_worst_case_stops_the_run():
    def answering(**over):
        def send(url, headers, body, timeout):
            got = {"id": "m", "model": "claude-haiku-5-5", "stop_reason": "end_turn", "content": [{"type": "text", "text": '{"piece": null}'}],
                   "usage": {"input_tokens": 700, "output_tokens": 12}, **over}
            return 200, {}, json.dumps(got).encode()
        return send
    for over, why in (({"usage": {}}, "no count of tokens"), ({"usage": None}, "no count of tokens"), ({"model": "claude-sonnet-5-5"}, "was asked for"),
                      ({"model": ""}, "was asked for"), ({"usage": {"input_tokens": 10**6, "output_tokens": 12}}, "more than the worst case"),
                      ({"usage": {"input_tokens": 700, "output_tokens": 999}}, "more than the worst case")):
        record, caller = a_run(answering(**over), limit=3, copies=("written",))
        assert why in record["stopped"] and caller.calls == 1, over
        assert record["spent_usd"] > 0 and runs.problems(record, "7.json") == []      # the call is held at its worst, and the record stands
    record, caller = a_run(lambda *a: (200, {}, b"not json"), limit=2, copies=("written",))
    assert "no count of tokens" in record["stopped"] and caller.calls == 1
    record, _ = a_run(answering(model="claude-haiku-5-5-20261007"), limit=1, copies=("written",))
    assert not record["stopped"]                                                   # a dated name of the same model is the same model


def test_prices_read_too_long_ago_and_a_cap_over_the_ceiling_stop_a_run_before_any_call(capsys):
    with pytest.raises(client.Stop, match="Read them again"):
        client.rates("claude-haiku-5-5", "2027-02-01")
    assert client.rates("claude-haiku-5-5", client.PRICES["read_on"])
    seen = []
    record, _ = a_run(provider(seen=seen), cap=client.CEILING + 0.01, limit=2, copies=("written",))
    assert seen == [] and "over the most any run may have" in record["stopped"]
    args = ["run", "--model", "claude-haiku-5-5", "--max-cost-usd", "50", "--on", "2026-12-31", "--number", "1", "--purpose", "measure"]
    assert main(args) == 2 and "No run may have a cap over" in capsys.readouterr().err


def test_a_run_that_breaks_on_a_case_still_ends_with_a_record_of_what_it_spent():
    calls = []

    def breaks(url, headers, body, timeout):
        calls.append(1)
        if len(calls) == 3:
            raise RuntimeError("something nobody planned for")
        return provider()(url, headers, body, timeout)
    record, caller = a_run(breaks, limit=5, copies=("written",))
    assert "the run broke on this case: RuntimeError" in record["stopped"] and caller.calls == 3
    assert [bool(e.get("not_run")) for e in record["entries"]] == [False, False, True, True, True] and record["spent_usd"] > 0


def test_a_run_file_that_does_not_add_up_is_not_read():
    record, _ = a_run(provider(), limit=4, copies=("written",))
    shown = next(i for i, e in enumerate(record["entries"]) if e.get("piece") is not None)
    def changed(**over):
        return runs.problems({**record, **over}, "7.json")
    assert changed() == []
    assert any("did not cost more" in why for why in changed(spent_usd=0.0))
    assert any("that stopped has cases" in why for why in changed(stopped="it stopped"))
    assert any("once" in why for why in changed(entries=[*record["entries"], record["entries"][0]]))
    assert any("at least one call" in why for why in changed(calls=1))
    for bad in ({"unreadable": "it is not one JSON object"}, {"quote": ""}, {"not_asked": "too long"}):
        entries = [dict(e, **bad) if i == shown else e for i, e in enumerate(record["entries"])]
        assert any("has a quote and was asked" in why for why in changed(entries=entries)), bad


def test_a_request_waits_before_it_is_tried_again_and_names_who_is_asking():
    waited, seen = [], []
    caller = client.Client("claude-haiku-5-5", KEY, 1.0, "2026-12-31", most_calls=9, send=provider(statuses=(529, 429, 200), seen=seen), wait=waited.append)
    caller(ask.INSTRUCTIONS, "Note: Nothing (a note of kind work)\nProperty asked: nothing\n")
    assert waited == list(client.WAITS) and all("permeable" in headers["user-agent"] for _, headers, _ in seen)
    assert caller.last["bytes_sent"] >= caller.last["tokens_in"] and len(caller.last["request_sha256"]) == 64


def test_every_piece_of_a_case_is_still_a_piece_of_its_padded_copy():
    from tests.test_drafter import asked_of
    for case in ALL:
        plain = {(p.document, p.text) for p in asked_of(case)[1]}
        assert plain <= {(p.document, p.text) for p in asked_of(padded.pad(case))[1]}, case.id


# ---- what is read from a recorded run, kept apart from the table -----------------------------------------------------

def _run_of(ids, **over):
    """A run file as the job writes it, with every case in `ids` answered by nothing."""
    entries = [{"id": i, "shape": "number", "pieces": 1, "piece": None, "value": None, "unreadable": "", "fenced": False, "not_asked": "",
                "document": "", "quote": "", "tokens_in": 1, "tokens_out": 1, "cost_usd": 0.0, "request_id": "x", "stop_reason": "end_turn",
                "tries": 1, "bytes_sent": 1, "request_sha256": "0" * 64} for i in ids]
    run = {"number": 1, "day": "2026-12-30", "purpose": "measure", "model": "m", "models_reported": ["m"], "instructions": "full",
           "instructions_sha256": "0" * 64, "freeze": None, "freeze_sha256": None, "prices_sha256": "0" * 64, "commit": "0" * 40, "half": "a",
           "copies": ["written"], "variant": "as written", "cap_usd": 0.05, "spent_usd": 0.0, "calls": len(entries), "stopped": "", "entries": entries}
    return {**run, **over}


def test_a_run_that_asked_a_part_of_the_cases_is_read_against_no_line_of_the_bar():
    from evals import cases as cases_
    from evals import runs
    m, every = cases_.world(), [c.id for c in cases_.load() if c.half == "a"]
    part, whole = runs.text(m, _run_of(every[:1])), runs.text(m, _run_of(every))
    assert f"A part of the cases, 1 of {len(every)}, so no line of the bar is read." in part
    assert "NOT MET" not in part and "met    " not in part
    assert "A part of the cases" not in whole and "NOT MET right:" in whole          # every case asked and none answered is read, and fails


def test_the_table_does_not_change_when_a_run_is_recorded_and_each_run_has_its_own_reading(tmp_path, monkeypatch, capsys):
    import json

    from evals import __main__ as cli
    from evals import cases as cases_
    from evals import runs
    before = cli.results()
    folder, read = tmp_path / "runs", tmp_path / "read"
    folder.mkdir()
    first = [c.id for c in cases_.load() if c.half == "a"][:1]
    (folder / "1.json").write_text(json.dumps(_run_of(first)), encoding="utf-8")
    monkeypatch.setattr(runs, "RUNS", folder)
    monkeypatch.setattr(runs, "READ", read)
    monkeypatch.setattr(runs.read, "__defaults__", (folder,))
    assert cli.results() == before                                                   # two runs opened side by side cannot collide in it
    assert cli.main(["table", "--check"]) == 1 and "read/1.md is not what the code builds" in capsys.readouterr().err
    assert cli.main(["table"]) == 0 and "Run 1, 2026-12-30, measure." in (read / "1.md").read_text(encoding="utf-8")
    assert cli.main(["table", "--check"]) == 0
    (read / "1.md").write_text((read / "1.md").read_text(encoding="utf-8").replace("1 of", "9 of"), encoding="utf-8")
    assert cli.main(["table", "--check"]) == 1                                       # a reading typed by hand
    (read / "1.md").write_text(runs.reading(cases_.world(), _run_of(first)), encoding="utf-8")
    (read / "7.md").write_text("typed", encoding="utf-8")
    assert cli.main(["table", "--check"]) == 1 and "read/7.md is a reading of no recorded run" in capsys.readouterr().err
    cli.main(["table"])
    assert not (read / "7.md").exists() and cli.main(["table", "--check"]) == 0      # a reading of no recorded run goes


def test_the_job_builds_the_reading_and_puts_it_in_the_pull_request():
    text = (model.ROOT / ".github/workflows/drafter-live.yml").read_text(encoding="utf-8")
    assert text.index("python -m drafter run --live") < text.index("python -m evals table") < text.index("git checkout -b")
    assert 'git add "evals/read/${{ github.run_number }}.md"' in text and "git add evals/RESULTS.md" not in text and "git add -A" not in text
