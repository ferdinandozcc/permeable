"""python -m drafter run ...  Without --live it calls nothing and says what a run would send and the most it could cost."""
from __future__ import annotations

import argparse
import os
import sys

from evals import cases, runs

from . import client
from . import run as run_


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m drafter")
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("run", help="every case of a half through a model, once, under a cap")
    one.add_argument("--model", required=True, choices=sorted(client.PRICES["models"]))
    one.add_argument("--max-cost-usd", required=True, type=float, help="the cap for the whole run. There is no default")
    one.add_argument("--on", required=True, help="the day of the run, as 2026-12-31")
    one.add_argument("--number", required=True, type=int)
    one.add_argument("--purpose", required=True, choices=runs.PURPOSES)
    one.add_argument("--half", default="a", choices=("a", "b", "all"))
    one.add_argument("--copies", default="written,padded")
    one.add_argument("--variant", default="as written", choices=run_.VARIANTS)
    one.add_argument("--instructions", default="full", choices=sorted(run_.INSTRUCTIONS))
    one.add_argument("--limit", type=int, help="only the first cases, to measure")
    one.add_argument("--commit", default="")
    one.add_argument("--live", action="store_true", help="call the provider. Only a workflow a person started passes this")
    args = parser.parse_args(argv)
    m = cases.world()
    copies = tuple(part for part in args.copies.split(",") if part in ("written", "padded"))
    asked = run_.chosen(m, args.half, copies, args.variant, args.limit)
    client.rates(args.model, args.on)
    text = (run_.HERE / run_.INSTRUCTIONS[args.instructions]).read_text(encoding="utf-8")
    probe = client.Client(args.model, "", args.max_cost_usd, args.on, most_calls=0)
    worst = sum(probe.worst(probe.body(text, run_.requests_of(m, case, args.variant)[0])) for case in asked)
    print(f"{len(asked)} requests, one for each case. At most {worst:.4f} USD if none is tried again, under a cap of {args.max_cost_usd:.2f} USD.")
    if args.max_cost_usd > client.CEILING:
        print(f"No run may have a cap over {client.CEILING:.2f} USD.", file=sys.stderr)
        return 2
    if not args.live:
        print("Nothing was sent. A run is started from the workflow, by a person.")
        return 0
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key:
        print("No key. The workflow passes it from the repository's secrets.", file=sys.stderr)
        return 2
    caller = client.Client(args.model, key, args.max_cost_usd, args.on, most_calls=len(asked) * 2)
    record = run_.run(m, caller, number=args.number, day=args.on, purpose=args.purpose, name=args.model, instructions=args.instructions,
                      half=args.half, copies=copies, variant=args.variant, limit=args.limit, cap=args.max_cost_usd, commit=args.commit, client=caller)
    path = run_.save(record)
    print(f"Wrote {path.name}. {record['calls']} calls, {record['spent_usd']:.4f} USD." + (f" STOPPED: {record['stopped']}" if record["stopped"] else ""))
    print(runs.text(m, record))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
