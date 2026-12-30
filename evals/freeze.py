"""The freeze: a list of hashes of everything a paid run is judged with. A listed file that changes fails the build.

A change after a freeze is a new freeze, with the next number and a reason. The owner writes a freeze. A coding agent does not.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "evals" / "frozen.json"
LISTED = ("drafter/instructions.md", "drafter/minimal.md", "drafter/ask.py", "drafter/answer.py", "drafter/draft.py", "drafter/prices.json",
          "drafter/client.py", "drafter/run.py", "drafter/__main__.py", ".github/workflows/drafter-live.yml",
          "evals/bar.py", "evals/grade.py", "evals/cases.py", "evals/controls.py", "evals/padded.py", "evals/runs.py", "evals/__main__.py",
          "permeable/drafts.py", "permeable/find.py", "permeable/schema.py", "permeable/model.py", "permeable/walk.py")
FOLDERS = ("evals/cases", "evals/world")


def hashes(root: Path = ROOT) -> dict[str, str]:
    paths = [root / name for name in LISTED] + sorted(p for folder in FOLDERS for p in (root / folder).rglob("*") if p.is_file())
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()}


def sha(freeze: dict) -> str:
    return hashlib.sha256(json.dumps(freeze, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def read(file: Path = FILE) -> list[dict]:
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else []


def current(file: Path = FILE) -> dict | None:
    freezes = read(file)
    return freezes[-1] if freezes else None


def write(reason: str, day: str, models: dict, root: Path = ROOT, file: Path = FILE) -> dict:
    freezes = read(file)
    freeze = {"number": len(freezes) + 1, "day": day, "reason": reason, "models": models, "files": hashes(root)}
    file.write_text(json.dumps([*freezes, freeze], indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return freeze


def problems(root: Path = ROOT, file: Path = FILE) -> list[str]:
    """What no longer matches the last freeze. Nothing when there is no freeze yet."""
    freeze = current(file)
    if freeze is None:
        return []
    now, then = hashes(root), freeze["files"]
    out = [f"{name} changed since freeze {freeze['number']}" for name in sorted(then) if name in now and now[name] != then[name]]
    out += [f"{name} is gone since freeze {freeze['number']}" for name in sorted(then) if name not in now]
    out += [f"{name} was added after freeze {freeze['number']}" for name in sorted(now) if name not in then]
    for at, one in enumerate(read(file), 1):
        if one.get("number") != at or not str(one.get("reason", "")).strip():
            out.append(f"freeze {at} needs its number and a reason")
    return out
