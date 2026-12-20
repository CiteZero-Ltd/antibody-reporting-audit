#!/usr/bin/env python3
"""Rule for every CSV this project writes: no comma inside a field.

SPSS and Excel text imports split on commas whatever the quoting, so a comma inside a
field shifts every later column. no_comma() cleans one value: a thousands separator in a
number is dropped (1,125 -> 1125), a list comma becomes a semicolon (a, b -> a; b).

    python scripts/csv_nocomma.py file.csv [file2.csv ...]   rewrites the files in place
"""
import csv, re, sys


def no_comma(v):
    if not isinstance(v, str):
        return v
    v = re.sub(r"(?<=\d),(?=\d{3}\b)", "", v)
    return v.replace(", ", "; ").replace(",", ";")


def clean_file(path):
    with open(path, newline="", encoding="utf-8") as h:
        rows = [[no_comma(x) for x in r] for r in csv.reader(h)]
    with open(path, "w", newline="", encoding="utf-8") as h:
        csv.writer(h, quoting=csv.QUOTE_MINIMAL).writerows(rows)
    return sum(1 for r in rows for x in r if "," in x)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(p, "fields still holding a comma:", clean_file(p))
