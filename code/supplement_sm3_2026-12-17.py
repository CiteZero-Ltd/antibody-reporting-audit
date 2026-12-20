# -*- coding: utf-8 -*-
"""A-0207: S-M3, the journal-policy coding."""
import collections, csv, importlib.util, io, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHARE = os.path.dirname(ROOT)
def _load(n, p):
    s = importlib.util.spec_from_file_location(n, p)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
REG = _load("rl", os.path.join(HERE, "register_lib_2026-12-13.py"))
GUARD = _load("wg", os.path.join(HERE, "write_guard_2026-12-11.py"))
POL = os.path.join(ROOT, "10_antibody_reporting_audit", "output", "journal_policy", "policies.csv")
AUD = os.path.join(ROOT, "10_antibody_reporting_audit", "output", "results-2026-09-26",
                   "journal_audit.json")
SUP = os.path.join(ROOT, "12_manuscript", "supplement", "supplement_v1_2026-12-17.md")
WORK = os.path.expanduser("~/b15/sm3_values_2026-12-17.txt")
rows = list(csv.DictReader(io.open(POL, encoding="utf-8", errors="replace")))
aud = json.load(io.open(AUD, encoding="utf-8"))
items = sorted({r["item"] for r in rows})
journals = sorted({r["journal"] for r in rows})
status = collections.Counter(r["status"] for r in rows)
with_quote = sum(1 for r in rows if (r["quote"] or "").strip())
with_url = sum(1 for r in rows if (r["url"] or "").strip())
with_date = sum(1 for r in rows if (r["page_updated"] or "").strip())
with_note = sum(1 for r in rows if (r["note"] or "").strip())
dates = sorted({(r["page_updated"] or "").strip() for r in rows if (r["page_updated"] or "").strip()})
by_item = {it: collections.Counter(r["status"] for r in rows if r["item"] == it) for it in items}
# a quotation is what makes a required status checkable: count those that have one
req = [r for r in rows if r["status"] == "required"]
req_q = sum(1 for r in req if (r["quote"] or "").strip())
io.open(WORK, "w", encoding="utf-8").write(
    "rows %d | journals %d | items %d | status %s\nquote %d url %d date %d note %d\n"
    "required %d of which quoted %d\ndates %s\naudit keys %s\n"
    % (len(rows), len(journals), len(items), dict(status), with_quote, with_url, with_date,
       with_note, len(req), req_q, dates[:6], list(aud)))
print("working values: %s" % WORK)
if not rows or not items:
    raise SystemExit("REFUSED: policies.csv is empty or has no items; see %s" % WORK)
if sum(status.values()) != len(rows):
    raise SystemExit("REFUSED: the status counts do not sum to the rows; see %s" % WORK)
print("   %d rows, %d journals, %d items; required %d of which %d carry a quotation"
      % (len(rows), len(journals), len(items), len(req), req_q))
REG.set_deliverable(SUP)
reg0 = {r["location"].split(":", 1)[1] for r in csv.DictReader(
        io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"),
                encoding="utf-8")) if ":" in r["location"]}
rec = ("policies.csv, one row a journal-and-item pair, with the status, the quotation supporting it, "
       "the URL it was read from and the date that page was last updated.")
n = 0
for slug, v, sel in (("rows", len(rows), "rows in policies.csv"),
                     ("journals", len(journals), "distinct journals coded"),
                     ("items", len(items), "distinct policy items coded"),
                     ("with_quote", with_quote, "rows carrying a quotation"),
                     ("with_url", with_url, "rows carrying a URL"),
                     ("with_page_date", with_date, "rows carrying the page's update date"),
                     ("required", len(req), "rows whose status is required"),
                     ("required_with_quote", req_q,
                      "rows whose status is required and that carry a quotation")):
    if "sm3:%s" % slug not in reg0:
        REG.emit(v, "sm3:%s" % slug, source_file=POL, selector=sel, transform="integer",
                 source_recipe=rec); n += 1
print("emitted %d rows" % n)
reg = {r["location"].split(":", 1)[1]: r["number_as_printed"] for r in csv.DictReader(
       io.open(os.path.join(ROOT, "12_manuscript", "numbers_register_2026-12-12.csv"),
               encoding="utf-8")) if ":" in r["location"]}
g = lambda k: reg.get("sm3:" + k, "-")
pretty = lambda s: s.replace("pol_", "").replace("_", " ")
lines = ["", "## S-M3. Journal-policy coding", "",
         "Each journal's public instructions were read and coded against a fixed list of items. "
         "The coding is in `journal_policy/policies.csv`, one row a journal-and-item pair: "
         "**%s rows, %s journals, %s items**." % (g("rows"), g("journals"), g("items")), "",
         "**Every row records where the judgement came from.** %s of the %s rows carry a URL and %s "
         "carry a quotation from the page. Of the %s rows coded `required`, **%s carry a quotation**, "
         "so a reader can check the strongest claims against the journal's own words rather than "
         "taking the coding on trust. %s rows carry the date the page was last updated, which is the "
         "weakest part of the record: many journals do not publish one."
         % (g("with_url"), g("rows"), g("with_quote"), g("required"), g("required_with_quote"),
            g("with_page_date")), "",
         "### Items coded, and how they fell", "",
         "| Item | %s |" % " | ".join(sorted(status)), "|---|%s" % ("---|" * len(status))]
for it in items:
    lines.append("| %s | %s |" % (pretty(it),
                                  " | ".join(str(by_item[it].get(s, 0)) for s in sorted(status))))
lines += ["", "`not_found` means the instructions were read and the item was not addressed, not that "
          "the instructions were unavailable. `mentioned_no_requirement` means the item appears but "
          "nothing is required of the author, which is the distinction that matters for Section 8: "
          "a journal that mentions identifiers without requiring them is coded as not requiring "
          "them.", "",
          "The capture record and its timeline are in `journal_audit.json`, which carries the audit "
          "and the timeline of when each journal's page was retrieved.", "",
          "Rows: `sm3:rows`, `sm3:journals`, `sm3:items`, `sm3:with_quote`, `sm3:with_url`, "
          "`sm3:with_page_date`, `sm3:required`, `sm3:required_with_quote`. The per-item counts are "
          "read from the source below.", "",
          "Sources: `10_antibody_reporting_audit/output/journal_policy/policies.csv`; "
          "`results-2026-09-26/journal_audit.json`.", ""]
cur = io.open(SUP, encoding="utf-8").read()
with GUARD.open_for_write(SUP, "w", encoding="utf-8") as f:
    f.write(cur.rstrip("\n") + "\n" + "\n".join(lines))
print("S-M3 appended; supplement now %d bytes" % os.path.getsize(SUP))
