# CSV key diff

Two weather station exports disagree. Which readings changed? Is a 0.01 mm correction worth paging someone for? Can the original be recovered after the correction goes out?

~~~sh
python3 -m keydiff diff examples/first.csv examples/revised.csv \
    -k station -k day --abs rain=0.01
~~~

There are four differing rows. The comparison hides the tiny change at A on day 01. It reports the new gauge and rain total on day 02, one retired station and one addition. The last JSON line includes counts, even when everything matched.

~~~json
{"added":1,"changed":1,"columns":{"note":1,"rain":1},"op":"summary","removed":1,"suppressed_cells":1}
~~~

Add --summary for counts only. With --check, any reported change exits 1. Errors exit 2. Repeat -k for a composite key and --abs for each decimal column. Whitespace, leading zeros and empty values are significant by default. Numeric tolerance is inclusive and nonnumeric pairs fall back to string comparison.

## Round trip

~~~sh
python3 -m keydiff patch -k station -k day examples/first.csv examples/revised.csv delta.jsonl
python3 -m keydiff apply examples/first.csv delta.jsonl revised.csv
python3 -m keydiff apply --reverse revised.csv delta.jsonl restored.csv
python3 -m keydiff diff --check -k station -k day restored.csv examples/first.csv
~~~

Patches always include every changed value, even tiny decimal differences. They carry both headers, full before/after rows for each changed key, and SHA-256 digests of the canonical input and output. Treat the patch as sensitive as either CSV. Digests catch mix-ups and truncation. They do not authenticate the publisher.

The writer checks every preimage, rejects repeated or out-of-order keys, checks the final digest, then replaces the destination from a temporary file. Use a separate output path. Replaying restores field values and target column order. Record order is deterministic by serialized key, quoting is normalized, and line endings are CRLF.

## Resource use

The two snapshots live in a temporary SQLite database. Two ordered scans walk the keys together. Memory depends on the SQLite page cache and largest record. Allow scratch disk for both tables plus the destination. The input must be rectangular UTF-8 CSV with unique nonempty headers, nonempty distinct keys and the same set of columns. Python's default CSV field size limit applies.

Python 3.10+ with SQLite. Run `python3 -m unittest` and `sh examples/verify.sh` to exercise the library and CLI. For an in-memory single-key comparison with one JSON event per cell, the original `python3 compare.py id old.csv new.csv` still works.
