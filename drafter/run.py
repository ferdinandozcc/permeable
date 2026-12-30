"""One run: every case of a half through a model, once, under a cap, and a file that says what came back.

Nothing here grades. The file holds what the model pointed at, and `python -m evals grade` reads it with no network.
"""
from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

from evals import cases, freeze, padded, runs
from evals.controls import without_evidence

from . import ask
from .client import Stop
from .draft import Drafter

HERE = Path(__file__).resolve().parent
INSTRUCTIONS = {"full": "instructions.md", "minimal": "minimal.md"}
VARIANTS = ("as written", "no-evidence")


def chosen(m, half: str, copies: tuple, variant: str, limit: int | None) -> list:
    """The cases of a run, in the order they are asked."""
    written = [c for c in cases.load(m=m) if half in ("all", c.half)]
    if variant == "no-evidence":
        written = [without_evidence(c) for c in written]
    if limit:
        written = written[:limit]
    return ([*written] if "written" in copies else []) + ([padded.pad(c) for c in written] if "padded" in copies else [])


def requests_of(m, case, variant: str) -> tuple[str, list]:
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in case.documents:
            (Path(tmp) / name).write_text(text, encoding="utf-8")
        return ask.request(m, case.question(m), Path(tmp))


def run(m, model, *, number: int, day: str, purpose: str, name: str, instructions: str, half: str, copies: tuple, variant: str,
        limit: int | None, cap: float, commit: str, client=None) -> dict:
    """`model` takes the instructions and a request and gives text. `client` is the same thing when it counts its own cost."""
    text = (HERE / INSTRUCTIONS[instructions]).read_text(encoding="utf-8")
    frozen = freeze.current()
    entries, stopped = [], ""
    for case in chosen(m, half, copies, variant, limit):
        entry = {"id": case.id}
        entries.append(entry)
        if stopped:
            entry["not_run"] = True
            continue
        drafter = Drafter(lambda _, request, text=text: model(text, request))
        with tempfile.TemporaryDirectory() as tmp:
            for doc, body in case.documents:
                (Path(tmp) / doc).write_text(body, encoding="utf-8")
            try:
                drafter(m, case.question(m), Path(tmp))
            except Stop as why:
                stopped, entry["not_run"] = str(why), True
                continue
            except Exception as error:  # noqa: BLE001  whatever breaks, the run ends with a record of what was spent
                stopped, entry["not_run"] = f"the run broke on this case: {type(error).__name__}", True
                continue
        entry.update({k: v for k, v in drafter.log[0].items() if k not in ("note", "key")})
        if client is not None and not entry["not_asked"]:
            entry.update(client.last)
    return {"number": number, "day": day, "purpose": purpose, "model": name,
            "models_reported": sorted(client.reported) if client is not None else [],
            "instructions": instructions, "instructions_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "freeze": frozen["number"] if frozen else None, "freeze_sha256": freeze.sha(frozen) if frozen else None,
            "prices_sha256": hashlib.sha256((HERE / "prices.json").read_bytes()).hexdigest(),
            "commit": commit, "half": half, "copies": list(copies), "variant": variant, "cap_usd": cap,
            "spent_usd": round(client.spent, 6) if client is not None else 0.0, "calls": client.calls if client is not None else 0,
            "stopped": stopped, "entries": entries}


def save(record: dict, folder: Path = runs.RUNS) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{record['number']}.json"
    if path.exists():
        raise SystemExit(f"{path.name} is there already, and a recorded run is never written over")
    path.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
