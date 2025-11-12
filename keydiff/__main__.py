import argparse, csv, sqlite3
from decimal import DecimalException
from .patch import make_patch, apply
from .report import report, tolerance
from .store import pack


def main():
    parser = argparse.ArgumentParser(
        description="Compare, replay or reverse changes between keyed CSV files."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("diff", "patch"):
        p = commands.add_parser(name)
        p.add_argument("-k", "--key", action="append", required=True)
        p.add_argument("before")
        p.add_argument("after")
        if name == "diff":
            p.add_argument("--abs", action="append", default=[], metavar="COLUMN=LIMIT")
            p.add_argument("--summary", action="store_true")
            p.add_argument(
                "--check", action="store_true", help="exit 1 for any reported change"
            )
        else:
            p.add_argument("output")
    p = commands.add_parser("apply")
    p.add_argument("source")
    p.add_argument("patch")
    p.add_argument("output")
    p.add_argument("--reverse", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "diff":
            for event in report(args.before, args.after, args.key, tolerance(args.abs)):
                if not args.summary or event["op"] == "summary":
                    print(pack(event))
            if args.check and any(event[f] for f in ("changed", "added", "removed")):
                return 1
        elif args.command == "patch":
            print(make_patch(args.before, args.after, args.key, args.output), "rows")
        else:
            apply(args.source, args.patch, args.output, args.reverse)
    except (OSError, ValueError, csv.Error, DecimalException, sqlite3.Error) as e:
        parser.error(str(e))


if __name__ == "__main__":
    raise SystemExit(main())
