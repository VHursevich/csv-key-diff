import json
from .store import (
    pack,
    index,
    digest,
    identity,
    differences,
    atomic,
    write_csv,
    scratch,
)

FORMAT = "keydiff/1"


def make_patch(before, after, keys, target):
    with scratch() as db:
        h = index(db, "old", before, keys)
        j = index(db, "new", after, keys)
        if set(h) != set(j):
            raise ValueError("columns changed")
        meta = dict(
            format=FORMAT,
            keys=keys,
            before=h,
            after=j,
            source=digest(db, "old", h),
            target=digest(db, "new", j),
        )
        count = 0
        with atomic(target, before, after) as out:
            print(pack(meta), file=out)
            for k, a, b in differences(db):
                print(pack(dict(key=json.loads(k), old=a, new=b)), file=out)
                count += 1
    return count


def valid_names(values):
    return (
        isinstance(values, list)
        and bool(values)
        and all(isinstance(v, str) and v for v in values)
        and len(set(values)) == len(values)
    )


def apply(source, patch, target, reverse=False):
    with open(patch, encoding="utf-8") as file, scratch() as db:
        meta = json.loads(file.readline())
        if (
            not isinstance(meta, dict)
            or meta.get("format") != FORMAT
            or not all(valid_names(meta.get(n)) for n in ["keys", "before", "after"])
        ):
            raise ValueError("invalid patch header")
        keys = meta["keys"]
        h = index(db, "old", source, keys)
        if set(h) != set(meta["before"]) or set(h) != set(meta["after"]):
            raise ValueError("schema mismatch")
        expected, result = ("target", "source") if reverse else ("source", "target")
        if digest(db, "old", h) != meta.get(expected):
            raise ValueError("input does not match patch")
        previous = None
        for line_no, line in enumerate(file, 2):
            entry = json.loads(line)
            if not isinstance(entry, dict) or set(entry) != {"key", "old", "new"}:
                raise ValueError(f"invalid record at {line_no}")
            key = pack(entry["key"])
            if previous is not None and key <= previous:
                raise ValueError("patch keys must increase")
            previous = key
            a, b = entry["old"], entry["new"]
            if reverse:
                a, b = b, a
            if a == b:
                raise ValueError("redundant change")
            for row in (a, b):
                if row is not None and (
                    not isinstance(row, dict)
                    or set(row) != set(h)
                    or not all(isinstance(v, str) for v in row.values())
                    or identity(row, keys) != key
                ):
                    raise ValueError(f"invalid row at {line_no}")
            old = db.execute("SELECT body FROM old WHERE k=?", (key,)).fetchone()
            if old != ((pack(a),) if a is not None else None):
                raise ValueError(f"old value mismatch at {line_no}")
            if b is None:
                db.execute("DELETE FROM old WHERE k=?", (key,))
            else:
                db.execute("INSERT OR REPLACE INTO old VALUES(?,?)", (key, pack(b)))
        if digest(db, "old", h) != meta.get(result):
            raise ValueError("incomplete or inconsistent patch")
        with atomic(target, source, patch) as output:
            write_csv(db, meta["before" if reverse else "after"], output)
