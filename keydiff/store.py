from contextlib import contextmanager, closing
import csv, json, sqlite3, os, tempfile, hashlib
from pathlib import Path


def pack(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


@contextmanager
def scratch():
    with tempfile.TemporaryDirectory(prefix="csvdiff-") as directory:
        with closing(sqlite3.connect(Path(directory) / "index.db")) as db:
            for table in ("old", "new"):
                db.execute(
                    f"CREATE TABLE {table}(k TEXT PRIMARY KEY, body TEXT NOT NULL) WITHOUT ROWID"
                )
            yield db


@contextmanager
def atomic(path, *inputs):
    path = Path(path)
    for source in inputs:
        if path.resolve() == Path(source).resolve() or (
            path.exists() and path.samefile(source)
        ):
            raise ValueError("output must be separate from inputs")
    with tempfile.NamedTemporaryFile(
        dir=path.parent, mode="w", encoding="utf-8", newline="", delete=False
    ) as out:
        tmp = Path(out.name)
        try:
            yield out
            out.flush()
            os.fsync(out.fileno())
            out.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def identity(row, keys):
    parts = [row[k] for k in keys]
    if not all(parts):
        raise ValueError("empty key component")
    return pack(parts)


def index(db, table, path, keys):
    if table not in ("old", "new"):
        raise ValueError("unknown table")
    if not keys or len(set(keys)) != len(keys):
        raise ValueError("expected distinct key columns")
    with open(path, encoding="utf-8-sig", newline="") as file:
        rows = csv.reader(file, strict=True)
        header = next(rows, [])
        if (
            not set(keys) <= set(header)
            or len(set(header)) != len(header)
            or not all(header)
        ):
            raise ValueError(f"{path}: invalid header or missing key")
        for cells in rows:
            try:
                row = dict(zip(header, cells, strict=True))
                db.execute(
                    f"INSERT INTO {table} VALUES (?,?)",
                    (identity(row, keys), pack(row)),
                )
            except (ValueError, sqlite3.IntegrityError) as e:
                raise ValueError(
                    f"{path}:{rows.line_num} invalid shape, empty or duplicate key"
                ) from e
    return header


def digest(db, table, header):
    """Hash canonical rows and schema, independent of input order and quoting."""
    if table not in ("old", "new"):
        raise ValueError("unknown table")
    h = hashlib.sha256(pack(sorted(header)).encode())
    for (body,) in db.execute(f"SELECT body FROM {table} ORDER BY k"):
        h.update(b"\n")
        h.update(body.encode())
    return h.hexdigest()


def differences(db):
    # Merge two primary-key scans. No array of keys or in-memory sort.
    a = iter(db.execute("SELECT k,body FROM old ORDER BY k"))
    b = iter(db.execute("SELECT k,body FROM new ORDER BY k"))
    left, right = next(a, None), next(b, None)
    while left or right:
        if not right or (left and left[0] < right[0]):
            yield left[0], json.loads(left[1]), None
            left = next(a, None)
        elif not left or right[0] < left[0]:
            yield right[0], None, json.loads(right[1])
            right = next(b, None)
        else:
            if left[1] != right[1]:
                yield left[0], json.loads(left[1]), json.loads(right[1])
            left, right = next(a, None), next(b, None)


def write_csv(db, header, file):
    writer = csv.DictWriter(file, fieldnames=header, lineterminator="\r\n")
    writer.writeheader()
    for (body,) in db.execute("SELECT body FROM old ORDER BY k"):
        writer.writerow(json.loads(body))
