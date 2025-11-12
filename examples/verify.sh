#!/bin/sh
set -eu
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
python3 -m keydiff patch -k station -k day examples/first.csv examples/revised.csv "$d/patch"
python3 -m keydiff apply examples/first.csv "$d/patch" "$d/new"
python3 -m keydiff diff --check -k station -k day "$d/new" examples/revised.csv
python3 -m keydiff apply --reverse "$d/new" "$d/patch" "$d/old"
python3 -m keydiff diff --check -k station -k day "$d/old" examples/first.csv
