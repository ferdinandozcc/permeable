"""A Claude Code PreToolUse hook: what a coding agent does not do in this repository.

Claude Code sends the tool call as JSON on stdin. Exit 2 refuses it before it runs, and the reason on stderr goes back
to the model. Exit 0 lets it through. It refuses:
  - writing `confirmed_by` or `confirmed_on` into a note of a map: a confirmation is the team's to give;
  - editing by hand what the code builds (the page and the canvases);
  - editing these rules, this guard and its settings.
It is a seatbelt, not a security boundary: a script can get round it. CI and review are what stop a bad change.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PROTECTED = ("CLAUDE.md", "tools/guard.py", ".claude/settings.json", "sessions.json", "evals/bar.py", "evals/cases/", "evals/frozen.json", "evals/runs/")
BUILT = ("docs/index.html", "docs/peldry/index.html", "docs/quenmoor/index.html", "docs/tavrine/index.html", "/Canvases/", "FIRST_SESSION.md")
CONFIRMS = re.compile(r"^\s*(?:confirmed_(?:by|on)|disputed_(?:by|on)|dispute|drafted_from)\s*:[ \t]*\S.*$", re.MULTILINE)
WRITES = re.compile(r"(^|\s|;|&)(rm|mv|cp|tee|dd|truncate|touch|sed\s+-i|perl\s+-pi|python3?\s+-c)\b|>>?|git\s+(checkout|restore)\s+--?\s")
NOT_YOURS = "is not changed by a coding agent (CLAUDE.md). Propose the change in the pull request text."


def _confirms(text: str) -> set[str]:
    return {found.group(0).strip() for found in CONFIRMS.finditer(text)}


def _in_a_map(path: str, text: str = "") -> bool:
    """A note of a map: under map/, or any Markdown file that opens with properties and says its type."""
    path = path.replace("\\", "/")
    if not path.endswith(".md"):
        return False
    if "/map/" in path or path.startswith("map/"):
        return True
    have = text or (Path(path).read_text(encoding="utf-8") if Path(path).is_file() else "")
    return have.startswith("---") and re.search(r"^type\s*:", have, re.MULTILINE) is not None


def check(call: dict) -> str | None:
    """The reason to refuse this tool call, or None to let it run."""
    tool, inp = call.get("tool_name", ""), call.get("tool_input") or {}
    if tool == "Bash":
        cmd = inp.get("command", "")
        writes = bool(WRITES.search(cmd))
        hit = next((x for x in PROTECTED if x in cmd), None)
        if hit and writes:
            return f"Refused: {hit} {NOT_YOURS}"
        hit = next((x for x in BUILT if x in cmd), None)
        if hit and writes:
            return f"Refused: {hit} is built by `python -m permeable build`, never by hand (CLAUDE.md)."
        if writes and re.search(r"confirmed_(by|on)|disputed_(by|on)|\bdispute\s*:|\bdrafted_from\s*:", cmd):
            return "Refused: a confirmation or a dispute is the team's to give, a coding agent does not write one (CLAUDE.md)."
        if re.search(r"-m\s+permeable\b.*\ssession(\s|$)", cmd):
            return "Refused: a session is held by a person with the team in the room, never by a coding agent (CLAUDE.md)."
        if re.search(r"-m\s+drafter\b.*--live|-m\s+evals\s+freeze\b|\bgh\s+workflow\s+run\b", cmd):
            return "Refused: a run that spends, a freeze and a workflow are started by a person, never by a coding agent (CLAUDE.md)."
        return None
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        path = (inp.get("file_path") or inp.get("notebook_path") or "").replace("\\", "/")
        hit = next((x for x in PROTECTED if path.endswith(x) or (x.endswith("/") and x in path)), None)
        if hit:
            return f"Refused: {hit} {NOT_YOURS}"
        hit = next((x for x in BUILT if x in path), None)
        if hit:
            return f"Refused: {hit} is built by `python -m permeable build`, never by hand (CLAUDE.md)."
        if _in_a_map(path, inp.get("content", "") if tool == "Write" else ""):
            if tool == "Write":
                new = inp.get("content", "")
                old = Path(path).read_text(encoding="utf-8") if Path(path).is_file() else ""
            else:
                edits = inp.get("edits") or [inp]
                new = "\n".join(e.get("new_string", "") for e in edits)
                old = "\n".join(e.get("old_string", "") for e in edits)
            if _confirms(new) - _confirms(old):
                return ("Refused: a confirmation is the team's to give, a coding agent does not write one (CLAUDE.md). "
                        "Leave the note unconfirmed and say who should confirm it.")
    return None


def main() -> int:
    try:
        call = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    reason = check(call)
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
