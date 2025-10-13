# CSV key diff

```sh
printf 'id,city\n1,Riga\n2,Oslo\n' > before.csv
printf 'city,id\nBern,2\nRiga,1\n' > after.csv
python3 compare.py id before.csv after.csv
```

The example emits one JSON line for the move from Oslo to Bern. Row and column order do not matter. Values are compared as strings, including whitespace and leading zeros.

Each input needs a unique nonempty key, unique column headers and rectangular records. Schema changes stop the comparison. Both snapshots are indexed in memory. Exit 2 indicates invalid input, while a successful comparison returns 0 even if rows differ.

`python3 -m unittest`
