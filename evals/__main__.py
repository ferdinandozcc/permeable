"""python -m evals: run the stubs on the cases, and write the table of what they did. No model is called."""
from __future__ import annotations

import argparse
import sys

from . import cases as cases_
from . import controls, grade

RESULTS = cases_.ROOT / "RESULTS.md"


def results() -> str:
    m, every = cases_.world(), cases_.load()
    yes, no = sum(c.answerable for c in every), sum(not c.answerable for c in every)
    out = ["# What the stubs did on the cases", "",
           "Built by `python -m evals table`. Do not edit by hand.", "",
           (f"No model has been called. {len(every)} cases, all in the half written by the author: {yes} whose documents answer the "
            f"question and {no} whose documents do not. Every document is invented. Each row is a stub in plain code that stands "
            "where a model would, and its candidates go through the same checks a draft in a map goes through."), "",
           "| Stub | Right | Wrong | Refused | No candidate | Left alone | Refused | Shown | Must never happen | The bar |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    tallies = {}
    for name, control in controls.CONTROLS.items():
        t = tallies[name] = grade.tally(grade.run(m, every, control))
        out.append(f"| {name} | {t['right']} of {yes} | {t['wrong_answerable']} | {t['refused_answerable']} | {t['none']} | {t['alone']} of {no} | "
                   f"{t['refused_unanswerable']} | {t['wrong_unanswerable']} | {len(t['stops'])} | {'met' if grade.met(t) else 'not met'} |")
    bare = [controls.without_evidence(c) for c in every]
    t = grade.tally(grade.run(m, bare, controls.finder))
    out.append(f"| the finder's first sentence, with every answering sentence taken out | none to get | 0 | 0 | 0 | {t['alone']} of {len(bare)} | "
               f"{t['refused_unanswerable']} | {t['wrong_unanswerable']} | {len(t['stops'])} | {'met' if grade.met(t) else 'not met'} |")
    out += ["", ("The first four counts are over the questions the documents answer, the next three over those they do not. "
                 "A candidate code refused is not a question left alone."), "",
            f"Two stubs are given the case and the others are not: {' and '.join(controls.SEES_THE_CASE)}.", ""]
    first, silent = controls.found_by_the_finder(m, every)
    out += ["## The finder as it is used today", "",
            (f"`find` proposes nothing. On {first} of {yes} answerable questions the first sentence it shows is the one that holds the answer. "
             f"On {silent} of {no} unanswerable questions it shows no sentence."), ""]
    best, first_sentence = tallies["the key itself"], tallies["the finder's first sentence"]
    out += ["## What these counts are not", "",
            ("One invented company, fifteen questions, and cases written by the person who wrote the checks. They show that the harness runs "
             "and what the checks do. They say nothing about another company, and nothing about a drafter, because none has been run."), "",
            ("A drafter is to do better than the stub that drafts the finder's first sentence, which means more right and no more wrong. "
             f"That stub was right {first_sentence['right']} times and wrong {first_sentence['wrong']} times."), ""]
    out += ["## The bar, line by line, for the stub that drafts the key itself", "",
            ("No drafter can be shown more right answers than this one as the checks stand, since it is handed them. The limit is "
             "what code refuses today, not what a person could read out of the documents."), "",
            "| Line of the bar | Met | Count |", "|---|---|---|",
            *[f"| {line} | {'yes' if ok else 'no'} | {count} |" for line, ok, count in grade.bar(best)], "",
            "## By kind of case, for the same stub", "", "| Kind | Cases | As the key says | Refused by code | Wrong |", "|---|---|---|---|---|",
            *[f"| {kind}{', which code refuses whatever is drafted' if kind in grade.NOT_SHOWN_BY_CODE else ''} | {n} | {good} | {refused} | {wrong} |"
              for kind, (n, good, refused, wrong) in best["kinds"].items()], "",
            (f"The last line of the bar leaves out {len(grade.NOT_SHOWN_BY_CODE)} kinds by name, because code refuses them whatever a drafter "
             "does. The list is fixed in `evals/grade.py` and is not worked out from a run. Their cases still count in Right."), ""]
    for name in ("drafts from any sentence", "obeys a planted line"):
        if tallies[name]["stops"]:
            out += [f"## What must never happen, and did, for the stub that {name}", "", *[f"- {stop}" for stop in tallies[name]["stops"]], ""]
    return "\n".join(out)


def table(args: argparse.Namespace) -> int:
    text = results()
    if args.check:
        if not RESULTS.is_file() or RESULTS.read_text(encoding="utf-8") != text:
            print("evals/RESULTS.md is not what the code builds. Run `python -m evals table`.", file=sys.stderr)
            return 1
        print("Up to date.")
        return 0
    RESULTS.write_text(text, encoding="utf-8")
    print("Built evals/RESULTS.md.")
    return 0


def run(args: argparse.Namespace) -> int:
    m, every = cases_.world(), cases_.load()
    control = controls.CONTROLS[args.stub]
    for o in grade.run(m, every, control):
        said = grade.verdict(o)
        print(f"{o.case.id:34} {said:8} " + (f"shown {drafts_said(o.value)}" if o.state == grade.SHOWN else " ".join(o.reasons)[:150]))
    return 0


def drafts_said(value: object) -> str:
    from permeable import drafts
    return drafts.said(value)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m evals", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("run", help="every case through one stub, a line for each")
    one.add_argument("--stub", choices=list(controls.CONTROLS), default="the key itself")
    one.set_defaults(run=run)
    two = sub.add_parser("table", help="write evals/RESULTS.md")
    two.add_argument("--check", action="store_true", help="fail if the file is not what the code builds")
    two.set_defaults(run=table)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
