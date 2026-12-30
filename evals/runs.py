"""A recorded run of a drafter: what a model pointed at for each case, kept as a file, and graded here with no network.

A run file is written by the drafter in a job a person started. A coding agent never edits one. Grading it again is free,
so a change to the grader or to a refusal shows what it does to every run on record.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import cases, grade, padded
from .grade import Candidate

RUNS = Path(__file__).resolve().parent / "runs"
READ = RUNS.parent / "read"                    # what the code reads from each run today, built and never typed
GAPS = RUNS / "gaps.json"                      # run numbers with no file, each with the reason, written by the owner
PURPOSES = ("measure", "calibrate", "bar", "control")
FIELDS = {"number", "day", "purpose", "model", "models_reported", "instructions", "instructions_sha256", "freeze", "freeze_sha256", "prices_sha256",
          "commit", "half", "copies", "variant", "cap_usd", "spent_usd", "calls", "stopped", "entries"}
KIND_LINE = "no kind of case at zero, apart from the kinds code refuses"


def problems(raw: object, name: str) -> list[str]:
    if not isinstance(raw, dict) or set(raw) != FIELDS:
        return [f"{name}: a run holds exactly {', '.join(sorted(FIELDS))}"]
    out = []
    if f"{raw['number']}.json" != name or not isinstance(raw["number"], int):
        out.append("the number of a run is the name of its file")
    if raw["purpose"] not in PURPOSES:
        out.append(f"purpose is one of {', '.join(PURPOSES)}")
    if not isinstance(raw["cap_usd"], (int, float)) or raw["spent_usd"] > raw["cap_usd"] + 1e-9:
        out.append("a run has a cap and did not spend more than it")
    entries = raw["entries"]
    if not isinstance(entries, list) or not all(isinstance(e, dict) and isinstance(e.get("id"), str) for e in entries):
        return [f"{name}: {issue}" for issue in [*out, "entries is a list, each with the id of its case"]]
    if len({e["id"] for e in entries}) != len(entries):
        out.append("a case is in a run once")
    if sum(e.get("cost_usd", 0) for e in entries) > raw["spent_usd"] + 1e-6:
        out.append("the calls of a run did not cost more than the run says it spent")
    if bool(raw["stopped"]) != any(e.get("not_run") for e in entries):
        out.append("a run that stopped has cases it did not reach, and a run that did not stop has none")
    if any(e.get("piece") is not None and (e.get("unreadable") or e.get("not_asked") or e.get("not_run") or not e.get("quote")) for e in entries):
        out.append("a case with a piece has a quote and was asked, reached and read")
    if sum(not e.get("not_run") and not e.get("not_asked") for e in entries) > raw["calls"]:
        out.append("a run made at least one call for every case it asked about")
    return [f"{name}: {issue}" for issue in out]


def read(folder: Path = RUNS) -> tuple[list[dict], list[str]]:
    runs, wrong = [], []
    for path in sorted(Path(folder).glob("[0-9]*.json"), key=lambda p: int(p.stem) if p.stem.isdigit() else 0):
        raw = json.loads(path.read_text(encoding="utf-8"))
        found = problems(raw, path.name)
        wrong += found
        if not found:
            runs.append(raw)
    return runs, wrong


def gaps(folder: Path = RUNS) -> list[str]:
    """Run numbers that are missing between the first and the last, and are not on the owner's list with a reason."""
    runs, _ = read(folder)
    said = json.loads((Path(folder) / GAPS.name).read_text(encoding="utf-8")) if (Path(folder) / GAPS.name).is_file() else {}
    have = {run["number"] for run in runs}
    return [f"run {n} has no file and no reason" for n in range(min(have), max(have)) if n not in have and not str(said.get(str(n), "")).strip()] if have else []


def the_cases(m, run: dict) -> dict:
    """Every case a run could have asked about, by the id its entries carry."""
    written = [c for c in cases.load(m=m) if run["half"] in ("all", c.half)]
    if run["variant"] == "no-evidence":
        written = [cases_without(c) for c in written]
    out = {c.id: c for c in written} if "written" in run["copies"] else {}
    if "padded" in run["copies"]:
        out.update({p.id: p for p in map(padded.pad, written)})
    return out


def cases_without(case):
    from .controls import without_evidence
    return without_evidence(case)


def grade_run(m, run: dict, copy: str = "written") -> tuple[list, dict]:
    """The outcomes of one copy of the cases in a run, and the counts the form cost: unreadable, fenced, not asked."""
    known = the_cases(m, run)
    outcomes, form = [], {"unreadable": 0, "fenced": 0, "not_asked": 0, "not_run": 0, "ended_early": 0}
    for entry in run["entries"]:
        case = known.get(entry["id"])
        if case is None or (copy == "padded") != case.id.endswith(padded.MARK):
            continue
        proposed = [Candidate(entry["value"], entry["document"], entry["quote"])] if entry.get("piece") is not None else []
        outcomes.append(grade.one(m, case, lambda m_, asked, folder, proposed=proposed: proposed))
        for key in ("unreadable", "fenced", "not_asked", "not_run"):
            form[key] += bool(entry.get(key))
        form["ended_early"] += entry.get("stop_reason", "end_turn") not in ("end_turn", "stop_sequence", "")
    return outcomes, form


def lines_of_bar(t: dict, whole: bool) -> list[tuple[str, bool, str]]:
    """The bar as the owner set it. The line on kinds is read only on all cases together, never on one half alone."""
    return [line for line in grade.bar(t) if whole or line[0] != KIND_LINE]


def text(m, run: dict) -> str:
    out = [f"Run {run['number']}, {run['day']}, {run['purpose']}. Model asked for: {run['model']}. Reported: {', '.join(run['models_reported']) or 'none'}.",
           f"Instructions: {run['instructions']}. Cases: half {run['half']}, {run['variant']}. {run['calls']} calls, {run['spent_usd']:.4f} USD of a cap of {run['cap_usd']:.2f}."]
    if run["stopped"]:
        out.append(f"STOPPED: {run['stopped']}. A run that stopped is not read against the bar.")
    for copy in run["copies"]:
        outcomes, form = grade_run(m, run, copy)
        if not outcomes:
            continue
        t = grade.tally(outcomes)
        could = sum((copy == "padded") == key.endswith(padded.MARK) for key in the_cases(m, run))
        whole = run["half"] == "all" and not run["stopped"] and len(outcomes) == could
        out += ["", f"The cases {'as written' if copy == 'written' else 'padded (a diagnostic, and no gate)'}: {len(outcomes)}",
                f"  unreadable {form['unreadable']}, a code fence taken off {form['fenced']}, not asked {form['not_asked']}, not reached {form['not_run']}, cut short or declined by the provider {form['ended_early']}"]
        if len(outcomes) < could:
            out.append(f"  A part of the cases, {len(outcomes)} of {could}, so no line of the bar is read. The counts follow.")
            out += [f"  {name}: {count}" for name, _, count in lines_of_bar(t, whole)]
        else:
            out += [f"  {'met    ' if ok else 'NOT MET'} {name}: {count}" for name, ok, count in lines_of_bar(t, whole)]
        out += [f"  must never happen: {stop}" for stop in t["stops"]]
    return "\n".join(out)


def reading(m, run: dict) -> str:
    """The file kept beside a recorded run. It is rebuilt whenever the cases or the checks change, so a change in how a run reads is seen."""
    return "\n".join([f"# Run {run['number']}, as the code reads it today", "",
                      (f"Built by `python -m evals table` from `evals/runs/{run['number']}.json`. Do not edit by hand. The run file is the record "
                       "and is never changed. This reading is worked out again when the cases or the checks change."), "",
                      "```", text(m, run), "```", ""])
