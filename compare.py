import argparse, csv, json


def read(stream, key):
    rows = csv.reader(stream)
    fields = next(rows, [])
    if not all(fields) or len(set(fields)) != len(fields) or key not in fields:
        raise ValueError("invalid header or missing key")
    data = {}
    for values in rows:
        row = dict(zip(fields, values, strict=True))
        k = row[key]
        if not k or k in data:
            raise ValueError(f"duplicate or empty key at line {rows.line_num}")
        data[k] = row
    return set(fields), data


def diff(before, after, key):
    h, a = read(before, key)
    columns, b = read(after, key)
    if h != columns:
        raise ValueError("columns changed")
    for k in sorted(a.keys() | b.keys()):
        if k not in a:
            yield {"key": k, "added": b[k]}
        elif k not in b:
            yield {"key": k, "removed": a[k]}
        else:
            for field in sorted(h):
                if a[k][field] != b[k][field]:
                    yield {
                        "key": k,
                        "column": field,
                        "before": a[k][field],
                        "after": b[k][field],
                    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("key", "before", "after"):
        p.add_argument(name)
    args = p.parse_args()
    try:
        with (
            open(args.before, encoding="utf-8-sig", newline="") as a,
            open(args.after, encoding="utf-8-sig", newline="") as b,
        ):
            for record in diff(a, b, args.key):
                print(json.dumps(record, ensure_ascii=False))
    except (ValueError, OSError, csv.Error) as e:
        p.error(str(e))
