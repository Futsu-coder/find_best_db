"""Usage (normally called by the scripts in run\\, not typed directly):

python -m bench prepare --size S [--rebuild]
python -m bench run --db clickhouse --size S --run-id clickhouse_S_20261222-120000 [--rounds T3,T4] [--no-handshake]
python -m bench summarize --run-id clickhouse_S_20261222-120000
python -m bench compare [--size S]
"""
import argparse
import os
import sys

from . import config


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bench")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("prepare")
    p.add_argument("--size", required=True, choices=list(config.SIZES))
    p.add_argument("--rebuild", action="store_true", help="sort the converted data again (after converting again)")

    r = sub.add_parser("run")
    r.add_argument("--db", required=True)
    r.add_argument("--size", required=True, choices=list(config.SIZES))
    r.add_argument("--run-id", required=True)
    r.add_argument("--rounds", help="e.g. T3,T4 (default: every round)")
    r.add_argument("--no-handshake", action="store_true", help="do not wait for the signal from PowerShell (for local testing)")

    s = sub.add_parser("summarize")
    s.add_argument("--run-id", required=True)

    c = sub.add_parser("compare")
    c.add_argument("--size", choices=list(config.SIZES))

    a = ap.parse_args(argv)

    if a.cmd == "prepare":
        from .prepare import generate
        generate(a.size, a.rebuild)
    elif a.cmd == "run":
        from .runner import Run
        rounds = [x.strip().upper() for x in a.rounds.split(",")] if a.rounds else None
        if rounds:
            # Every run starts with an empty DB, so any round that reads data needs T1 to load it first
            if "T1" not in rounds and any(x not in ("T12", "T11") for x in rounds):
                print("note: adding T1 - every run starts with an empty DB, so the data must be loaded first")
                rounds.append("T1")
            rounds = [x for x in config.ROUND_ORDER if x in rounds]
        run = Run(a.db, a.size, a.run_id, rounds)
        if a.no_handshake:
            os.makedirs(run.dir, exist_ok=True)
            open(os.path.join(run.dir, "started_at"), "w").close()
        run.execute()
        from .report import write_summary
        print("summary ->", write_summary(run.dir))
    elif a.cmd == "summarize":
        from .report import write_summary
        print("summary ->", write_summary(os.path.join(config.RESULTS_DIR, a.run_id)))
    elif a.cmd == "compare":
        from .report import compare
        for out in compare(a.size):
            print("scoreboard ->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
