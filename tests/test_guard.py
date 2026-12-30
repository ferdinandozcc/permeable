"""The hook that keeps a coding agent off what is not its to change."""
import importlib.util
import json
import subprocess
import sys

from permeable import model

GUARD = model.ROOT / "tools" / "guard.py"
spec = importlib.util.spec_from_file_location("guard", GUARD)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

NOTE = "---\ntype: work\nrag: amber\nconfirmed_by: Team A lead\nconfirmed_on: 2026-10-01\n---\nText.\n"


def call(tool, **inp):
    return guard.check({"tool_name": tool, "tool_input": inp})


def test_a_confirmation_is_not_written_by_a_coding_agent(tmp_path):
    path = tmp_path / "map" / "Work" / "Selling.md"
    path.parent.mkdir(parents=True)
    path.write_text(NOTE, encoding="utf-8")
    assert "confirmation" in call("Edit", file_path=str(path), old_string="rag: amber", new_string="rag: amber\nconfirmed_by: Me")
    assert "confirmation" in call("Edit", file_path=str(path), old_string="confirmed_on: 2026-10-01", new_string="confirmed_on: 2026-12-01")
    assert "confirmation" in call("Write", file_path=str(path.with_name("New.md")), content=NOTE)
    assert "confirmation" in call("Write", file_path=str(path), content=NOTE.replace("Team A lead", "Somebody else"))
    assert "confirmation" in call("MultiEdit", file_path=str(path), edits=[{"old_string": "Text.", "new_string": "confirmed_by: Me"}])
    assert "confirmation" in call("Bash", command=f"sed -i 's/rag: amber/confirmed_by: Me/' '{path}'")
    assert "confirmation" in call("Bash", command=f"echo 'confirmed_on: 2026-12-01' >> '{path}'")
    # what stays allowed: a change that leaves the confirmation as it was, taking one away, and reading
    assert call("Edit", file_path=str(path), old_string="rag: amber", new_string="rag: red") is None
    assert call("Write", file_path=str(path), content=NOTE.replace("Text.", "Better text.")) is None
    assert call("Edit", file_path=str(path), old_string="confirmed_by: Team A lead\nconfirmed_on: 2026-10-01\n", new_string="") is None
    assert call("Bash", command=f"grep -r confirmed_by '{path.parent}'") is None
    assert call("Write", file_path=str(tmp_path / "notes.md"), content="confirmed_by: this is not a note in a map") is None


def test_built_files_and_the_rules_are_not_changed_by_hand():
    for path in ("docs/index.html", "/repo/map/Canvases/Net revenue retention.canvas", "CLAUDE.md", "/repo/tools/guard.py",
                 ".claude/settings.json"):
        assert call("Edit", file_path=path, old_string="a", new_string="b"), path
        assert call("Write", file_path=path, content="x"), path
    assert call("Bash", command="rm docs/index.html") and call("Bash", command="echo x > CLAUDE.md")
    assert call("Bash", command="sed -i s/a/b/ tools/guard.py") and call("Bash", command="cp x 'map/Canvases/a.canvas'")
    for fine in ("python -m permeable build", "python -m permeable build --check", "git add docs/index.html map/Canvases",
                 "cat CLAUDE.md", "git diff -- tools/guard.py", "python -m pytest -q"):
        assert call("Bash", command=fine) is None, fine
    assert call("Edit", file_path="README.md", old_string="a", new_string="b") is None
    assert call("Write", file_path="permeable/walk.py", content="x") is None


def test_the_hook_is_wired_and_answers_with_an_exit_code():
    settings = json.loads((model.ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    hook = settings["hooks"]["PreToolUse"][0]
    assert "tools/guard.py" in hook["hooks"][0]["command"] and "Edit" in hook["matcher"] and "Bash" in hook["matcher"]
    refused = subprocess.run([sys.executable, str(GUARD)], input=json.dumps({"tool_name": "Edit", "tool_input": {
        "file_path": "CLAUDE.md", "old_string": "a", "new_string": "b"}}), capture_output=True, text=True, check=False)
    assert refused.returncode == 2 and "Refused" in refused.stderr
    allowed = subprocess.run([sys.executable, str(GUARD)], input=json.dumps({"tool_name": "Bash", "tool_input": {
        "command": "python -m permeable check"}}), capture_output=True, text=True, check=False)
    assert allowed.returncode == 0 and allowed.stderr == ""
    assert subprocess.run([sys.executable, str(GUARD)], input="not json", capture_output=True, text=True, check=False).returncode == 0


def test_a_dispute_is_not_written_by_a_coding_agent_and_an_empty_line_is_let_through(tmp_path):
    path = tmp_path / "map" / "Work" / "Selling.md"
    path.parent.mkdir(parents=True)
    path.write_text(NOTE, encoding="utf-8")
    for line in ("disputed_by: Team A lead", "disputed_on: 2026-10-03", "dispute: It is wrong."):
        assert "confirmation" in call("Edit", file_path=str(path), old_string="rag: amber", new_string=f"rag: amber\n{line}"), line
        assert "dispute" in call("Bash", command=f"echo '{line}' >> '{path}'"), line
    assert "dispute" in call("Bash", command=f"python -c \"open('{path}','a').write('disputed_by: Me')\"")
    assert "dispute" in call("Bash", command=f"echo 'confirmed_by: Me' | dd of='{path}'")
    empty = "---\ntype: work\nrag:\nasked_on:\nconfirmed_by:\nconfirmed_on:\n---\nA new note from the template.\n"
    assert call("Write", file_path=str(path.with_name("New.md")), content=empty) is None       # nothing is confirmed by an empty line
    assert call("Edit", file_path=str(path), old_string="rag: amber", new_string="rag: amber\nasked_on: 2026-10-02") is None
    assert call("Edit", file_path=str(path), old_string="rag: amber", new_string="rag: amber\ncosts: No dispute: it is cheap.") is None


def test_a_map_kept_somewhere_else_is_covered_too(tmp_path):
    path = tmp_path / "acme" / "Work" / "Selling.md"
    path.parent.mkdir(parents=True)
    path.write_text(NOTE, encoding="utf-8")
    assert "confirmation" in call("Edit", file_path=str(path), old_string="rag: amber", new_string="rag: amber\nconfirmed_by: Me")
    assert "confirmation" in call("Write", file_path=str(path.with_name("New.md")), content=NOTE)
    assert call("Edit", file_path=str(path), old_string="rag: amber", new_string="rag: red") is None
    plain = tmp_path / "acme" / "notes.md"
    plain.write_text("Minutes.\n", encoding="utf-8")
    assert call("Edit", file_path=str(plain), old_string="Minutes.", new_string="confirmed_by: said in the meeting") is None


def test_a_session_is_not_run_by_a_coding_agent():
    for cmd in ("python -m permeable --map ../acme session", "python -m permeable --map ../acme session --team 'Field Service'",
                "echo 'Team A lead' | python3 -m permeable --map x session --team A"):
        assert "session" in call("Bash", command=cmd), cmd
    for fine in ("python -m permeable --map ../acme sheet --team 'Field Service'", "python -m permeable --map ../acme page",
                 "python -m permeable new ../acme --company Acme --as-of 2027-01-11", "python -m pytest tests/test_session.py -q",
                 "git add permeable/session.py"):
        assert call("Bash", command=fine) is None, fine


def test_the_second_example_the_session_page_and_the_counts_file_are_not_changed_by_hand():
    for path in ("docs/peldry/index.html", "/repo/examples/peldry/Canvases/Bot deflection rate.canvas", "FIRST_SESSION.md",
                 "sessions.json", "/repo/sessions.json"):
        assert call("Edit", file_path=path, old_string="a", new_string="b"), path
        assert call("Write", file_path=path, content="x"), path
    assert call("Bash", command="python -m permeable --map ../first-map counts >> sessions.json")     # a line is the owner's to paste
    assert call("Bash", command="cp page.html docs/peldry/index.html") and call("Bash", command="echo x > FIRST_SESSION.md")
    assert call("Bash", command="rm 'examples/peldry/Canvases/Bot deflection rate.canvas'")
    for fine in ("python -m permeable build", "python -m permeable --map ../first-map counts", "cat sessions.json",
                 "git add FIRST_SESSION.md sessions.json docs/peldry", "python -m permeable --map examples/peldry find --in examples/peldry-documents"):
        assert call("Bash", command=fine) is None, fine
    for path in ("permeable/real.py", "permeable/find.py", "examples/peldry-documents/Seller standards.md", "tests/test_first_session.py"):
        assert call("Edit", file_path=path, old_string="a", new_string="b") is None, path
    note = "examples/peldry/Work/Refund processing.md"                         # a note of the second example is a note of a map
    assert call("Edit", file_path=note, old_string="rag: green", new_string="rag: amber") is None
    assert call("Edit", file_path=note, old_string="rag: green", new_string="rag: green\nconfirmed_by: Payments lead")


def test_the_line_that_says_an_answer_was_drafted_is_not_written_by_a_coding_agent(tmp_path):
    """Only a session writes it, when a person types accept. An empty line of a template says nothing and is let through."""
    path = tmp_path / "map" / "Work" / "Selling.md"
    path.parent.mkdir(parents=True)
    path.write_text(NOTE, encoding="utf-8")
    line = "drafted_from: [written_in from Guide.md of 2026-10-01]"
    assert call("Edit", file_path=str(path), old_string="rag: amber", new_string=f"rag: amber\n{line}") is not None
    assert call("Write", file_path=str(path.with_name("New.md")), content=NOTE.replace("rag: amber", f"rag: amber\n{line}")) is not None
    assert call("Bash", command=f"echo '{line}' >> '{path}'") is not None
    assert call("Write", file_path=str(path.with_name("Empty.md")), content="---\ntype: work\ndrafted_from:\n---\nA new note.\n") is None
    assert call("Edit", file_path=str(path), old_string="rag: amber", new_string="rag: amber\ncosts: Nothing was drafted from it.") is None
    assert call("Bash", command="grep -rn drafted_from permeable/") is None        # reading is no writing


def test_the_bar_and_the_cases_are_not_changed_by_a_coding_agent():
    for path in ("evals/bar.py", "/repo/evals/bar.py", "evals/cases/a/a01-plain-days.json", "/repo/evals/cases/b/b01-new.json"):
        assert call("Edit", file_path=path, old_string="a", new_string="b"), path
        assert call("Write", file_path=path, content="x"), path
    assert call("Bash", command="sed -i 's/RIGHT = 0.70/RIGHT = 0.60/' evals/bar.py")          # the bar is not moved for a drafter
    assert call("Bash", command="echo '{}' > evals/cases/b/b01-new.json")                       # the second half is the owner's to add
    assert call("Bash", command="rm evals/cases/a/n25-planted-no-address.json") and call("Bash", command="mv x.json evals/cases/a/")
    for fine in ("python -m evals table --check", "python -m evals run --stub key", "cat evals/bar.py", "ls evals/cases/a",
                 "git add evals/cases/b", "git diff -- evals/bar.py", "python -m pytest -q tests/test_evals.py"):
        assert call("Bash", command=fine) is None, fine
    for path in ("evals/grade.py", "evals/cases.py", "evals/controls.py", "evals/__main__.py", "tests/test_evals.py"):   # the grader and the
        assert call("Edit", file_path=path, old_string="a", new_string="b") is None, path                              # loader stay open
