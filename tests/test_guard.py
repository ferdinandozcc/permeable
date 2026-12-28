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
