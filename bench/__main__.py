"""Usage (normally called by the scripts in run\\, not typed directly):

python -m bench generate --size S [--products synthetic|amazon] [--amazon-file /data/raw/meta_X.jsonl] [--fake-embeddings]
python -m bench run --db sqlite --size S --run-id sqlite_S_20261220-120000 [--rounds B1,B2] [--no-handshake]
python -m bench summarize --run-id sqlite_S_20261220-120000
python -m bench compare [--size S]
"""
import argparse
import os
import sys

from . import config


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bench")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate")
    g.add_argument("--size", required=True, choices=list(config.SIZES))
    g.add_argument("--products", default="synthetic", choices=["synthetic", "amazon"])
    g.add_argument("--amazon-file")
    g.add_argument("--fake-embeddings", action="store_true", help="random vectors (for testing the code only)")

    r = sub.add_parser("run")
    r.add_argument("--db", required=True)
    r.add_argument("--size", required=True, choices=list(config.SIZES))
    r.add_argument("--run-id", required=True)
    r.add_argument("--rounds", help="e.g. B1,B2 (default: every round)")
    r.add_argument("--no-handshake", action="store_true", help="do not wait for the signal from PowerShell (for local testing)")

    s = sub.add_parser("summarize")
    s.add_argument("--run-id", required=True)

    c = sub.add_parser("compare")
    c.add_argument("--size", choices=list(config.SIZES))

    a = ap.parse_args(argv)

    if a.cmd == "generate":
        from .datagen import generate
        generate(a.size, a.products, a.amazon_file, a.fake_embeddings)
    elif a.cmd == "run":
        from .runner import Run
        rounds = [x.strip().upper() for x in a.rounds.split(",")] if a.rounds else None
        if rounds:
            # Every run starts with an empty DB, so any round other than E3 needs A1 to load the data first
            if "A1" not in rounds and any(x != "E3" for x in rounds):
                print("note: adding A1 - every run starts with an empty DB, so the data must be loaded first")
                rounds.append("A1")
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
        for p in compare(a.size):
            print("scoreboard ->", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
