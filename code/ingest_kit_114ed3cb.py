#!/usr/bin/env python3
"""Validate → normalise → append one manuscript record to the corpus.

This is the ONLY writer for research_corpus/papers.jsonl. Everything it does is
deterministic, so two sessions months apart produce comparable rows.

Guarantees:
  * DOI is the primary key — re-ingesting the same paper is refused (use --replace)
  * every parameter slot is present, absent recorded as {"stated": false}
  * units normalised (min / °C / % / pH), raw text always preserved
  * coverage derived here, never taken from the model
  * unmapped vocabulary logged to derived/unmapped.txt so the vocabulary grows from data

stdlib only.

CLI:
    python3 ingest.py record.json                 # append
    python3 ingest.py record.json --replace       # overwrite an existing DOI
    python3 ingest.py record.json --dry-run       # validate + show, write nothing
    python3 ingest.py --validate-corpus           # re-check every row already stored
"""
from __future__ import annotations
import json, sys, os, re, csv, argparse, datetime, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import normalize as N
import target_class

CORPUS_DIR = os.environ.get("CORPUS_DIR", "research_corpus")
PAPERS = os.path.join(CORPUS_DIR, "papers.jsonl")
DERIVED = os.path.join(CORPUS_DIR, "derived")
ROSTER = os.path.join(CORPUS_DIR, "labs.csv")
REVIEW = os.path.join(CORPUS_DIR, "domain_review.csv")

# v15, 2026-09-22 (B7). `vendor_kit` for a boxed kit run to the manufacturer's
# instructions, whose composition the vendor does not publish. It stays in the coverage
# denominator: the composition is unavailable to a replicator, so the protocol genuinely
# cannot be repeated from the paper, and that the fault is the vendor's is a point for the
# discussion rather than a reason to stop counting.
#
# `clinical_routine` was added the same day and DELETED 2026-09-24 by Rami's ruling. A stain
# abstracted from a hospital pathology report and performed before the study began is not the
# authors' experiment, so it is not an application at all - recording it and then excluding
# it from every denominator was a way of having it both ways. A reader who meets one now
# records the paper as `uses_antibody: "no"` with the reason in `extraction.gaps`.
OUTSOURCE_KINDS = {"core_facility", "cro", "automated_platform", "vendor_kit"}

APPS = {"WB", "IHC", "IF", "ICC", "FACS"}
SLOTS = N.COVERAGE_SLOTS


# --------------------------------------------------------------- validation
def validate(rec: dict) -> list[str]:
    """Errors that must block the write. Returns [] when the record is usable."""
    e: list[str] = []
    ids = rec.get("ids") or {}
    if not ids.get("doi"):
        e.append("ids.doi is required — it is the primary key")
    if not ids.get("journal"):
        e.append("ids.journal is required (coverage is reported with journal as covariate)")
    if not ids.get("year"):
        e.append("ids.year is required")

    lab = rec.get("lab") or {}
    if not lab.get("last_author_raw") and not lab.get("orcid"):
        e.append("lab.last_author_raw (or an ORCID) is required — the lab is the cluster")

    src = rec.get("source") or {}
    if src.get("kind") not in {"pmc_xml", "pdf", "docx"}:
        e.append("source.kind must be pmc_xml | pdf | docx")

    apps = rec.get("applications") or []
    # A record for a paper that turns out to use no antibody is a REAL record - the prompt
    # requires it, the exclusion denominator is built from it, and wave-2 readers found two
    # such papers among fifty. Refusing it for having no applications made the denominator
    # the prompt asks for impossible to assemble.
    # The extraction prompt writes `uses_antibody: no`, and readers follow the prompt; the
    # schema stores a boolean. Every immunology record carries the string, so the two have
    # been out of step since the field was added and only the `no` records ever noticed -
    # they were refused for having no applications, which is the exact denominator v13 set
    # out to make assemblable. Coerce, do not refuse. 2026-09-20.
    _ua = rec.get("uses_antibody")
    if isinstance(_ua, str) and _ua.strip().lower() in {"yes", "no", "true", "false"}:
        _ua = _ua.strip().lower() in {"yes", "true"}
        rec["uses_antibody"] = _ua
    if not apps and rec.get("uses_antibody") is not False:
        e.append("at least one applications[] entry is required, unless the record sets "
                 "uses_antibody: false")
    for i, a in enumerate(apps):
        if a.get("app") not in APPS:
            e.append(f"applications[{i}].app must be one of {sorted(APPS)}")
        for s in SLOTS:
            v = a.get(s)
            # v13: `fixation` and `permeabilization` may be a LIST, in protocol order - a
            # phospho-flow protocol fixes, stains, refixes and repermeabilises. This validator
            # demanded a single dict, so a reader who followed the prompt was refused and the
            # obvious way out was to collapse the list, which is the exact loss v13 exists to
            # stop. Two wave-2 readers hit it.
            vs = v if isinstance(v, list) else [v]
            # v15, Rami's ruling 2026-09-20: `washes` joins them. v6 rule 2 told readers to
            # keep the POST-PRIMARY wash and discard the rest, and v14 then gave the slot a
            # `stage` field - which named the loss without preventing it. In 100 applications
            # across 76 papers the kept wash specifies nothing while the discarded one names
            # its buffer and its repeat count, so a paper that wrote "washed 3x in PBS-T"
            # scores as having described a wash and specified nothing about it.
            if isinstance(v, list) and s not in ("fixation", "permeabilization",
                                                 "primary_incubation", "secondary_incubation",
                                                 "washes"):
                e.append(f"applications[{i}].{s} may not be a list - only fixation, "
                         "permeabilization, washes and the two incubations can repeat "
                         "within one protocol")
                continue
            if isinstance(v, list) and not v:
                e.append(f"applications[{i}].{s} is an empty list - record {{'stated': false}}")
                continue
            for k, vv in enumerate(vs):
                where = (f"applications[{i}].{s}[{k}]" if isinstance(v, list)
                         else f"applications[{i}].{s}")
                if not isinstance(vv, dict) or "stated" not in vv:
                    e.append(f"{where} must exist as {{'stated': bool}} — "
                             "absence is recorded, never omitted")
                elif vv.get("stated"):
                    err = _evidence_error(vv, where)
                    if err:
                        e.append(err)

        o = a.get("outsourced")
        if o is not None:
            if not isinstance(o, dict) or "stated" not in o:
                e.append(f"applications[{i}].outsourced must be {{'stated': bool}} when present")
            elif o.get("stated"):
                err = _evidence_error(o, f"applications[{i}].outsourced")
                if err:
                    e.append(err)
                kinds = o.get("kind")
                kinds = kinds if isinstance(kinds, list) else [kinds]
                if not kinds or any(k not in OUTSOURCE_KINDS for k in kinds):
                    e.append(f"applications[{i}].outsourced.kind must be one of "
                             f"{sorted(OUTSOURCE_KINDS)} (or a list of them - a stain "
                             "run by a core facility ON a Ventana is both) - an automated "
                             "vendor platform "
                             "(Ventana, Leica Bond, Dako Omnis) is automated_platform, and "
                             "counts: the conditions live in the instrument, not the paper")
        cs = a.get("companion_stains")
        if cs is not None:
            if not isinstance(cs, list):
                e.append(f"applications[{i}].companion_stains must be a list")
            else:
                for j, cc in enumerate(cs):
                    if not isinstance(cc, dict) or not (cc.get("raw") or cc.get("value")):
                        e.append(f"applications[{i}].companion_stains[{j}] needs `raw` "
                                 "(the paper's own words) or `value` (a token)")
                    elif not _evidence(cc):
                        e.append(f"applications[{i}].companion_stains[{j}] needs a "
                                 "source_sentence - a companion stain is recorded on the "
                                 "same evidence standard as everything else, even though "
                                 "it is counted for nothing")
        vs = a.get("variants")
        if vs is not None:
            if not isinstance(vs, list):
                e.append(f"applications[{i}].variants must be a list")
            else:
                for j, vv in enumerate(vs):
                    if not isinstance(vv, dict) or not vv.get("label"):
                        e.append(f"applications[{i}].variants[{j}] needs a label naming what "
                                 "differs (the antibody, substrate or platform)")
                    elif not any(k in vv for k in list(SLOTS) + ["sample", "antibodies",
                                                                    "note"]):
                        e.append(f"applications[{i}].variants[{j}] carries nothing that "
                                 "differs from the main entry - drop it, or give it a "
                                 "`note` saying the second protocol exists but reports "
                                 "no conditions, which is itself the finding")

    for i, ab in enumerate(rec.get("antibodies") or []):
        # Secondaries legitimately have no named target: "Alexa Fluor-conjugated secondary
        # antibodies (Invitrogen), 1:400" is how most papers report them. Demanding one
        # refused a whole real paper on 2026-09-14.
        # v13 widened antibodies[] to hold the PANEL, not only the immunoglobulins in it.
        # A viability dye, a tracking dye or an oligo hashtag has no target and never will;
        # demanding one refused 11 wave-1/2/3 records outright, and the only way past it is
        # to invent a target, which is the information loss reagent_class exists to stop.
        # The rule is right for antibodies and is now scoped to them. 2026-09-20.
        # v15, 2026-09-22. Rami's thumb rule: record what the paper gives, count what it
        # does not. PMC11283548 names a TotalSeq-C hashtag by its conjugate alone, no
        # vendor, no catalogue, no clone; TotalSeq-C is a family of a dozen catalogued
        # products, so it is NOT deterministically findable and the paper HAS failed to
        # identify it. Refusing the record hid exactly the failure the study counts.
        # PMC8675107 has three primaries identified by nothing at all, the same shape Rami
        # accepted for a SECONDARY on 2026-09-16.
        #
        # The requirement stays, so an absent-minded omission is still refused. What is
        # admitted is a DELIBERATE absence: the reader writes `target_not_stated: true`,
        # which is a claim about the paper rather than a blank.
        if (ab.get("role") == "primary" and not ab.get("target")
                and ab.get("target_not_stated") is not True
                and (ab.get("reagent_class") or "antibody") == "antibody"):
            e.append(f"antibodies[{i}].target is required for a primary, or set "
                     "target_not_stated: true if the paper genuinely never names it")
        # A secondary that the paper identifies with NOTHING — "membranes were incubated
        # with secondary antibody for 1 hour" — used to be refused, so "a secondary was
        # used and nothing identifies it" was indistinguishable from "no secondary was
        # mentioned". That is a countable reporting failure and it now has somewhere to
        # live: the row is accepted provided it carries a source_sentence, which is what
        # stops it being an invention. Rami's ruling, 2026-09-16.
        if (ab.get("role") == "secondary"
                and not (ab.get("target") or ab.get("vendor") or ab.get("catalogue")
                         or ab.get("host"))
                and not (ab.get("source_sentence") or ab.get("table_row"))):
            e.append(f"antibodies[{i}] is a secondary with no target, vendor, catalogue or "
                     "host AND no source_sentence or table_row — nothing identifies it and "
                     "nothing evidences it")
        # Evidence, of one kind or the other. A row lifted from a table goes in `table_row`
        # and is checked token by token; a real sentence goes in `source_sentence` and is
        # checked verbatim. Putting a reassembled row in `source_sentence` is what made 410
        # rows across 23 papers look fabricated in the 2026-09-18 audit, so the two are kept
        # apart and a row carrying both is refused rather than quietly checked twice.
        if ab.get("source_sentence") and ab.get("table_row"):
            e.append(f"antibodies[{i}] carries BOTH source_sentence and table_row — use "
                     "source_sentence for a sentence the paper contains, table_row for a "
                     "row reassembled from a table, never both")
        if not (ab.get("source_sentence") or ab.get("table_row")):
            e.append(f"antibodies[{i}] has no source_sentence and no table_row — nothing "
                     "evidences this antibody")
        # `blocking` is a third role: an Fc block or an isotype control is a real antibody,
        # usually fully identified, and hiding it in blocking.agent loses a reagent. It is
        # excluded from the MDAR primary denominator, which scores detection reagents.
        # v13: `antibodies[]` holds the panel. A row with no class is read as an antibody, for
        # records written before the field existed, but a row with an UNKNOWN class is refused -
        # a typo must not quietly become an antibody and land in the MDAR denominator.
        rc = ab.get("reagent_class")
        if rc is not None and rc not in N.REAGENT_CLASSES:
            e.append(f"antibodies[{i}].reagent_class '{rc}' is not one of "
                     f"{sorted(N.REAGENT_CLASSES)}")
        # Same scoping: `role` describes a place in a detection stack, and a DNA dye or a
        # counting bead occupies none. A null role is accepted for a non-antibody row and
        # still refused for an antibody. 2026-09-20.
        if ab.get("role") not in {"primary", "secondary", "blocking"} and not (
                ab.get("role") is None
                and (ab.get("reagent_class") or "antibody") != "antibody"):
            e.append(f"antibodies[{i}].role must be primary|secondary|blocking")
        r = ab.get("rrid")
        if r and not str(r).upper().startswith("AB_"):
            e.append(f"antibodies[{i}].rrid '{r}' is not a valid AB_####### — "
                     "RRIDs come from regex over the source, never from the model")
        v = ab.get("validation")
        if v is not None:
            if not isinstance(v, dict) or "stated" not in v:
                e.append(f"antibodies[{i}].validation must be {{'stated': bool}} when present")
            elif v.get("stated"):
                err = _evidence_error(v, f"antibodies[{i}].validation")
                if err:
                    e.append(err)
    e += ocr_provenance_errors(rec)
    e += alternative_condition_errors(rec)
    e += v15_errors(rec)

    return e


# --------------------------------------------------------------- lab roster
def load_roster() -> dict[str, dict]:
    """Human-confirmed lab identities: research_corpus/labs.csv, authoritative over parsing.

    The name parser is a convenience for names it can read unambiguously. It cannot settle
    a double surname ("Maria-Jose Garcia Ruiz"), co-last authorship, or a PI who changed
    institution — and guessing splits one lab into two clusters, the one error the ICC
    cannot survive. When a name is on this roster the parser is not consulted at all.

    Columns (header row required, order free, extra columns ignored):
        last_author_raw   exactly as printed on the paper
        lab_id            the identity YOU assign; papers sharing it are one lab
        orcid             optional
        affiliation       optional, recorded only
    Rows may repeat a lab_id — that is how you merge two spellings of one PI.
    """
    if not os.path.exists(ROSTER):
        return {}
    out: dict[str, dict] = {}
    with open(ROSTER, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            key = (row.get("last_author_raw") or "").strip().lower()
            lid = (row.get("lab_id") or "").strip()
            if not key or not lid:
                continue
            out[key] = {"lab_id": lid, "orcid": (row.get("orcid") or "").strip() or None,
                        "affiliation": (row.get("affiliation") or "").strip() or None}
    return out


# --------------------------------------------------------------- domain review queue
def queue_for_review(rec: dict) -> bool:
    """Append this paper to domain_review.csv so it can be checked later.

    A printed warning is not a flag: over 150 ingests it scrolls off the screen and nobody
    ever sees it again. This writes a row to a file the reviewer opens in a spreadsheet,
    fills in one column, and saves. An existing row is never overwritten — a verdict
    already given must survive a re-ingest.
    """
    doi = (rec["ids"].get("doi") or "").strip().lower()
    if not doi:
        return False
    if doi in N.read_domain_verdicts(REVIEW):
        return False
    os.makedirs(CORPUS_DIR, exist_ok=True)
    new = not os.path.exists(REVIEW)
    try:
        with open(REVIEW, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(N.REVIEW_HEADER)
            ids = rec["ids"]
            w.writerow([doi, "", ids.get("title") or "", ids.get("journal") or "",
                        ids.get("year") or "", "; ".join(ids.get("mesh_terms") or []), ""])
    except OSError as exc:                                  # noqa: BLE001
        # The reviewer has the file open in a spreadsheet, which locks it. Losing one
        # queue row must never abort an ingest of 200 records — the row is recoverable by
        # re-running, the ingest is not. Say so and carry on. 2026-09-16.
        print(f"  (could not write {REVIEW}: {exc}; is it open in a spreadsheet? "
              "re-run this ingest once it is closed)")
        return False
    return True


# --------------------------------------------------------------- normalisation
def _slot(d, *keys):
    for k in keys:
        if isinstance(d, dict) and d.get(k) is not None:
            return d[k]
    return None


_SLOT_WORDS = {
    "fixation": r"fix|pfa|paraformaldehyde|formalin|formaldehyde|methanol|acetone|glutaraldehyde",
    "retrieval": r"retriev|citrate|\bedta\b|autoclave|microwave|pressure cook|tris-edta|unmask|epitope",
    "permeabilization": r"permeabil|triton|saponin|tween|digitonin|nonidet|np-?40",
    "blocking": r"block|\bbsa\b|serum|\bfbs\b|\bmilk\b|casein|normal goat|normal donkey",
    "primary_incubation": r"primary",
    "secondary_incubation": r"secondary",
    "washes": r"wash|rins|\bpbst\b|\btbst\b",
    "detection": r"detect|\bdab\b|\babc\b|streptavidin|\bhrp\b|\becl\b|chromogen|peroxidase|avidin|\btsa\b",
}
_CLAUSE_BOUND = re.compile(
    r"(?:;|\.\s+|,\s*(?:then|followed by|and then)\b|\bthen\b|\bfollowed by\b|\bafter which\b)",
    re.I,
)


def _clause_split(raw: str) -> list[str]:
    """Split on clause boundaries, ignoring any boundary inside () or []. A-0085 fix 10.
    The bracket rule is not cosmetic: `Fc Block (clone KT1632; BD) for 10 min at 20-25 °C`
    splits on that semicolon without it, and the blocking step loses its own temperature."""
    depth, parts, buf, i = 0, [], "", 0
    while i < len(raw):
        c = raw[i]
        if c in "([":
            depth += 1
        elif c in ")]":
            depth = max(0, depth - 1)
        if depth == 0:
            m = _CLAUSE_BOUND.match(raw, i)
            if m:
                parts.append(buf)
                buf = ""
                i = m.end()
                continue
        buf += c
        i += 1
    parts.append(buf)
    return [p for p in parts if p and p.strip()]


def _clause_for(raw: str, slot: str | None) -> str:
    """The clause or clauses of `raw` that name this step. The whole string when the slot is
    unknown, when there is only one clause, or when no clause names the step - so a
    single-clause raw behaves exactly as before the fix."""
    pat = _SLOT_WORDS.get(slot or "")
    if not pat or not raw:
        return raw
    parts = _clause_split(raw)
    if len(parts) < 2:
        return raw
    keep = [p for p in parts if re.search(pat, p, re.I)]
    return " ".join(keep) if keep else raw


def _fill_numbers(d: dict, raw: str, slot: str | None = None, percent: bool = True) -> None:
    """Numeric fields from `raw`, filled only where empty. 2026-09-26:
    - an entry carrying author-stated `alternatives` is never given scalars: the branches
      ARE the specification, and a scalar drawn from the whole sentence mixes them
      ("overnight or 72 h" became 960 min; "4% PFA ... or Bouin's 5 min" became 4% for 5 min);
    - a stated range goes to `*_range`, never to a midpoint;
    - the percentage is the one attached to this slot's agent, not the first in the sentence.
    2026-11-26 (A-0085 fix 10, measured in L206): the numbers are read only from the clause
    that names this step, so a neighbouring clause's time, temperature or percentage cannot
    land here. Cost measured across all 202 records before the change: 5 derived values in
    3 papers, all `washes`."""
    if d.get("alternatives"):
        return
    raw = _clause_for(raw, slot)
    if percent:
        if d.get("percent") is None and d.get("percent_range") is None:
            pr = N.percent_range(raw)
            if pr:
                d["percent_range"] = pr
            else:
                d["percent"] = N.to_percent(raw, slot)
    if d.get("time_min") is None and d.get("time_min_range") is None:
        tr = N.minutes_range(raw)
        if tr:
            d["time_min_range"] = tr
        else:
            d["time_min"] = N.to_minutes(raw)
    if d.get("temp_c") is None:
        d["temp_c"] = N.to_celsius(raw)


def _normalise_slot(a: dict, slot: str, field: str, d) -> None:
    """Map one slot dict's vocabulary and units. Split out of `normalise()` for v13, because
    `fixation` and `permeabilization` may now be LISTS and each entry needs this treatment."""
    if not isinstance(d, dict) or not d.get("stated"):
        return
    raw = d.get("raw") or ""
    if slot == "retrieval":
        if d.get("temp_c") is None:
            d["temp_c"] = N.to_celsius(raw)              # needed before the method call
        m, inferred = N.settle_retrieval_method(raw, d.get("temp_c"))
        d["method"] = _fill(d, "method", m, "retrieval_method")
        d["method_inferred"] = inferred
        d["buffer"] = _fill(d, "buffer", N.token("retrieval_buffer", raw), "retrieval_buffer")
        d["ph"] = d.get("ph") if d.get("ph") is not None else N.to_ph(raw)
    elif slot == "washes":
        d["buffer"] = _fill(d, "buffer", N.token("wash_buffer", raw), "wash_buffer")
    else:
        d["agent"] = _fill(d, "agent", N.token(field, raw), field)
    if slot == "blocking" and d.get("serum_host"):
        d["serum_host"] = N.norm_host(d["serum_host"])
    _fill_numbers(d, raw, slot)


def normalise(rec: dict) -> dict:
    rec["schema_version"] = N.SCHEMA_VERSION

    lab = rec.setdefault("lab", {})
    lab["last_author_norm"] = N.norm_author(lab.get("last_author_raw"))
    roster = load_roster()
    entry = roster.get((lab.get("last_author_raw") or "").strip().lower())
    if entry:
        # confirmed by a human — the parser does not get a vote
        lab["lab_id"] = entry["lab_id"]
        lab["lab_id_source"] = "roster"
        lab["confidence"] = "confirmed"
        lab.pop("needs_confirm", None)
        if entry["orcid"] and not lab.get("orcid"):
            lab["orcid"] = entry["orcid"]
        if entry["affiliation"] and not lab.get("affiliation"):
            lab["affiliation"] = entry["affiliation"]
    else:
        lab["lab_id"] = N.lab_id(lab.get("last_author_raw"), lab.get("affiliation"), lab.get("orcid"))
        lab["lab_id_source"] = "orcid" if lab.get("orcid") else "parsed"
        lab.setdefault("confidence", "medium")
        unreadable = N.author_unreadable(lab.get("last_author_raw"))
        if lab.get("orcid"):
            lab["confidence"] = "high"
        elif unreadable:
            # Characters were DESTROYED on the way in, so the parser's answer is not a
            # guess about the surname boundary - it is a name that no longer exists.
            # Refuse it the same way, because the damage is identical and invisible.
            lab["confidence"] = "low"
            lab["needs_confirm"] = unreadable
        elif N.author_ambiguous(lab.get("last_author_raw")):
            lab["confidence"] = "low"      # given/surname split undecidable — confirm by hand
            lab["needs_confirm"] = "author name has no initial and no particle: the surname " \
                                   "boundary is a guess. Add a labs.csv row to settle it."

    for a in rec.get("applications", []):
        sample = a.setdefault("sample", {})
        pt = sample.get("prep_type") or {}
        if pt.get("stated"):
            # Through `_fill` like every other vocabulary slot. This was the one
            # unconditional overwrite left, and it is the slot where it costs most:
            # `prep_type` decides `ids.stratum`, so an unmapped raw turning a reader's
            # correct `ffpe` into `other` files a tissue-microarray paper as `cell_based`
            # and it then counts toward neither lab target. Reported by three readers in
            # one round, 2026-09-16 (PMC11440692 "baking sheet, dewaxing" — the word
            # paraffin never appears; PMC10126109 collagenase digestion with no
            # "suspension"; PMC9007504 PBMC-derived cultures).
            pt["value"] = _fill(pt, "value",
                                N.token("prep_type", pt.get("raw") or pt.get("value")),
                                "prep_type")
            pt["value"] = N.settle_frozen(pt, a)

        for slot, field in (("retrieval", "retrieval_buffer"), ("fixation", "fixation_agent"),
                            ("permeabilization", "perm_agent"), ("blocking", "blocking_agent"),
                            ("washes", "wash_buffer")):
            # v13: fixation and permeabilization may repeat within one protocol, so normalise
            # each entry of the list rather than the list itself - passing a list to
            # `_fill` would have written the token onto the list object and thrown.
            got = a.setdefault(slot, {"stated": False})
            for d in (got if isinstance(got, list) else [got]):
                _normalise_slot(a, slot, field, d)


        for slot in ("primary_incubation", "secondary_incubation"):
            # v14: a flow protocol may state a tetramer incubation, a surface incubation and
            # an intracellular incubation at three temperatures. One slot kept one of them.
            got = a.setdefault(slot, {"stated": False})
            for d in (got if isinstance(got, list) else [got]):
                if isinstance(d, dict) and d.get("stated"):
                    _fill_numbers(d, d.get("raw") or "", slot, percent=False)

        det = a.setdefault("detection", {"stated": False})
        if det.get("stated"):
            det["value"] = _fill(det, "value",
                                 N.token("detection", det.get("raw") or det.get("value")),
                                 "detection")

        # Absence is recorded, never omitted — same rule as every slot.
        a.setdefault("outsourced", {"stated": False})
        a.setdefault("variants", [])
        # Non-antibody stains run alongside the antibody work (H&E, lectin histochemistry,
        # trichrome, TUNEL, RNAscope). RECORDED, COUNTED FOR NOTHING: they never enter a
        # coverage slot, an MDAR denominator or an antibody count. Ruling by Rami,
        # 2026-09-17 — cheap to capture now, impossible to recover later.
        a.setdefault("companion_stains", [])
        for c in a["companion_stains"]:
            if isinstance(c, dict):
                c["value"] = _fill(c, "value",
                                   N.token("companion_stain",
                                           c.get("raw") or c.get("value")),
                                   "companion_stain")
        # Variants get their vocabulary mapped like any slot, so the detail is comparable,
        # but they are NEVER given a coverage block: the analysis unit is one application
        # per paper and a second protocol must not become a second record.
        for v in a["variants"]:
            for slot, field in (("retrieval", "retrieval_buffer"), ("fixation", "fixation_agent"),
                                ("permeabilization", "perm_agent"), ("blocking", "blocking_agent"),
                                ("washes", "wash_buffer")):
                d = v.get(slot)
                if not isinstance(d, dict) or not d.get("stated"):
                    continue
                raw = d.get("raw") or ""
                if slot == "retrieval":
                    if d.get("temp_c") is None:
                        d["temp_c"] = N.to_celsius(raw)
                    m, inferred = N.settle_retrieval_method(raw, d.get("temp_c"))
                    d["method"] = _fill(d, "method", m, "retrieval_method")
                    d["method_inferred"] = inferred
                    d["buffer"] = _fill(d, "buffer", N.token("retrieval_buffer", raw),
                                    "retrieval_buffer")
                    d["ph"] = d.get("ph") if d.get("ph") is not None else N.to_ph(raw)
                elif slot == "washes":
                    d["buffer"] = _fill(d, "buffer", N.token("wash_buffer", raw), "wash_buffer")
                else:
                    d["agent"] = _fill(d, "agent", N.token(field, raw), field)
                _fill_numbers(d, raw, slot)
            # A variant's sample prep and detection were never mapped at all, unlike the
            # main entry's — so a variant's vocabulary was not comparable across readers,
            # which is the whole point of mapping it. 2026-09-16.
            vpt = (v.get("sample") or {}).get("prep_type") or {}
            if vpt.get("stated"):
                vpt["value"] = _fill(vpt, "value",
                                     N.token("prep_type", vpt.get("raw") or vpt.get("value")),
                                     "prep_type")
            vdet = v.get("detection") or {}
            if vdet.get("stated"):
                vdet["value"] = _fill(vdet, "value",
                                      N.token("detection", vdet.get("raw") or vdet.get("value")),
                                      "detection")

        # Where does this application's antigen live? Permeabilisation is a property of the
        # TARGET, not of the technique — you open the cell when the epitope is inside it.
        # Recorded on the application so the statistic can be reported both ways while the
        # unclear targets are still being adjudicated. Rami's framing, 2026-09-16.
        try:
            import target_class as _TC
            kind, detail = _TC.application_class(a, rec.get("antibodies"))
            a["permeabilization_applicability"] = kind
            a["target_localisation"] = [{"target": d[0], "class": d[1], "why": d[2]}
                                        for d in detail]
        except Exception:                                    # noqa: BLE001
            a["permeabilization_applicability"] = "unclear"
        # Two readings of the same slots, both stored, because Rami's ruling of 2026-09-18
        # made "described without detail" a covered step AND a counted one. `coverage` is
        # the covered reading, `coverage_parameterised` the strict one, and `bare_slots`
        # names the difference for this application.
        perm = a.get("permeabilization_applicability")
        a["coverage"] = N.derive_coverage(a, rec.get("antibodies"), perm)
        a["coverage_parameterised"] = N.derive_coverage_parameterised(
            a, rec.get("antibodies"), perm)
        a["bare_slots"] = N.bare_slots(a, rec.get("antibodies"), perm)
        a["coverage_fraction"] = N.coverage_fraction(a)
        a["coverage_fraction_parameterised"] = N.coverage_fraction_parameterised(a)

    for ab in rec.get("antibodies", []):
        # A-0094 item 3. 29 primary rows in the corpus carry no `reagent_class` at all - all
        # of them in PMC11873721, all of them real Abcam and BioLegend antibodies. The
        # `normalize.reagent_class()` function has always read a missing class as `antibody`,
        # so every figure derived through it is right. But the FIELD stayed empty, so a
        # filter written against the stored field dropped those 29 and returned 4,229 where
        # the function returned 4,258. Two sessions spent two days reconciling that gap, and
        # it was never a disagreement about a row: it was one filter reading a field and the
        # other calling a function.
        #
        # So the class is written onto the row here, and marked derived, which is what makes
        # the two routes agree from now on. A class the reader stated is never touched -
        # including a non-antibody class, which is the entire purpose of the field - and the
        # rule is scoped to primaries, because a secondary with no class is a different
        # question. No count changes: this writes down what was already being computed.
        if (ab.get("role") or "primary") == "primary" and not str(
                ab.get("reagent_class") or "").strip():
            ab["reagent_class"] = N.reagent_class(ab)
            ab.setdefault("derived", {})["reagent_class"] = True
        ab["target_norm"] = N.norm_target(ab.get("target"))
        if ab.get("host"):
            ab["host"] = N.norm_host(ab["host"])
        # Absence is recorded, never omitted — the same rule as every application slot, so
        # "no validation statement" and "field not collected yet" can never be confused.
        v = ab.setdefault("validation", {"stated": False})
        if v.get("stated"):
            v["kind"] = _fill(v, "kind",
                              N.token("ab_validation", v.get("raw") or v.get("kind")),
                              "ab_validation")
        d = ab.setdefault("dilution", {"stated": False})
        if d.get("stated") and not d.get("alternatives"):
            # a raw naming several applications' dilutions is read for THIS row's app
            parsed = (N.dilution_for_app(d.get("raw"), ab.get("app"))
                      or N.dilution_for_target(d.get("raw"), ab.get("target"))
                      or N.to_dilution(d.get("raw")))
            # The ratio pair is either/or: a stated range is not also a single number, so
            # these two are filled together and only when the reader stated neither.
            if d.get("ratio") is None and d.get("ratio_range") is None:
                if parsed.get("ratio_range"):
                    d["ratio_range"] = parsed["ratio_range"]
                else:
                    d["ratio"] = parsed["ratio"]
            # A-0085 fix 6. Every other parsed form is carried through, not just `ug_ml`.
            # `to_dilution` has recognised nine forms since Rami's B8 ruling of 2026-09-22,
            # but this block copied three, so micrograms per million cells, microlitres per
            # test, nanomolar, a microgram RANGE, ready-to-use and titrated-not-reported were
            # parsed and then dropped. `dilution_specified` reads the stored dict, so each of
            # those rows was counted as stating no dilution and the ruling never reached the
            # figures. `mg_ml` (fix 3) is carried for the same reason. A reader-stated value
            # is never overwritten: a field is filled only where the reader left it empty.
            for _f in N._DIL_FIELDS:
                if _f in ("ratio", "ratio_range"):
                    continue
                if d.get(_f) is None and parsed.get(_f) is not None:
                    d[_f] = parsed[_f]

    # Stratum is derived, not asserted — an operator's judgement of "is this a tissue
    # paper" would drift, and the strata are counted against separate lab targets.
    rec["ids"]["stratum"] = rec["ids"].get("stratum") or N.derive_stratum(rec)
    # Which sampling arm this paper belongs to. It cannot be derived — it is a fact about
    # HOW the paper was chosen, and only the collector knows it. Default `random`, because
    # the coverage headline is the first deliverable and a paper mislabelled as random
    # weakens that claim, whereas one mislabelled as clustered merely wastes it.
    rec["ids"]["arm"] = rec["ids"].get("arm") or "random"
    # How this paper became readable. Not derivable — only the collector knows whether they
    # opened a version of record or a PMC author manuscript. Left unset it is "unrecorded",
    # and the by-route comparison in `analyse.py reporting` says so loudly rather than
    # quietly pooling three different selection mechanisms.
    rec["ids"]["access_route"] = rec["ids"].get("access_route") or "unrecorded"
    # MDAR materials block. Always present, always with the same shape — same reason as the
    # staining slots: a missing key cannot be told from "the paper didn't say".
    mats = rec.setdefault("materials", {})
    mats.setdefault("protocol_citation", {"stated": False})
    mats.setdefault("cell_lines", [])
    # A-0085 fix 2. 50 of the 202 records carry `primary_cultures` entries that the readers
    # collected, and the key was neither defaulted, nor species-normalised, nor walked for
    # source sentences, nor scored anywhere. Defaulted here for the same reason as the other
    # material blocks: a missing key cannot be told from "the paper didn't say". The MDAR
    # cell-materials item in `normalize.mdar_compliance` now scores these entries on whether
    # the culture's SOURCE is stated, per the fix note of 2026-11-26. They carry species and
    # tissue and never an accession, because a primary culture is not catalogued, so the
    # cell-line criterion would be the wrong test for them.
    mats.setdefault("primary_cultures", [])
    mats.setdefault("animals", [])
    mats.setdefault("replicates", {"stated": False})
    for c in mats["cell_lines"]:
        if c.get("species"):
            c["species"] = N.norm_species(c["species"]) or c["species"]
    for c in mats["primary_cultures"]:
        if c.get("species"):
            c["species"] = N.norm_species(c["species"]) or c["species"]
    for a in mats["animals"]:
        if a.get("species"):
            a["species"] = N.norm_species(a["species"]) or a["species"]
    rec["mdar"] = N.mdar_compliance(rec)

    hits = N.cancer_mesh_hits(rec["ids"].get("mesh_terms"))
    rec["ids"]["domain_evidence"] = hits
    rec["ids"]["domain_status"] = N.domain_status(rec["ids"].get("mesh_terms"), hits)

    rec.setdefault("extraction", {}).setdefault("ingested_at",
                                                datetime.datetime.now(datetime.timezone.utc).isoformat())
    return rec


# --------------------------------------------------------------- corpus io
def load_corpus() -> list[dict]:
    if not os.path.exists(PAPERS):
        return []
    out = []
    for line in open(PAPERS, encoding="utf-8"):
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def write_corpus(rows: list[dict]) -> None:
    os.makedirs(CORPUS_DIR, exist_ok=True)
    tmp = PAPERS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, PAPERS)


def flush_unmapped() -> None:
    if not N.UNMAPPED:
        return
    os.makedirs(DERIVED, exist_ok=True)
    with open(os.path.join(DERIVED, "unmapped.txt"), "a", encoding="utf-8") as f:
        for field, raw in N.UNMAPPED:
            f.write(f"{field}\t{raw}\n")


# A reassembled table row is acceptable evidence ANYWHERE, not only on an antibody.
# Rami's ruling, 2026-09-19. `dilution` and `detection` hold rows for exactly the same
# reason `antibodies[]` does - a PDF table whose columns the extractor detached from their
# rows - and demanding a SENTENCE there left 112 records failing a check they could not
# structurally pass. `table_row` is checked token-wise by verify_table_rows(), which is
# weaker than verbatim by design and is the right check for a row.
# Fields whose value may NEVER be taken from OCR, whatever anyone rules.
#
# Across 43 reporting summaries recovered by OCR on 2026-09-20, six readers independently
# reported the same split: the PROSE reads cleanly and the IDENTIFIERS do not. Catalogue
# numbers came through with letter-O for zero ("HPAO03324"), a trailing S for 5 ("AS441" for
# A5441, "14994S" for 149945), dropped characters ("300" for p300, "S818" for SS18), and two
# boxes on one form disagreeing with each other. A sentence that says "validated by the
# manufacturer" survives a wrong character; a catalogue number does not - it silently joins
# to nothing, or worse, to the wrong thing.
OCR_FORBIDDEN = {"catalogue", "rrid", "clone", "lot", "vendor"}


def _evidence(v):
    """The evidence on a node: a sentence, a table row, or nothing."""
    return v.get("source_sentence") or v.get("table_row")


def _evidence_error(v, where):
    if not _evidence(v):
        return f"{where} is stated but has no source_sentence and no table_row"
    if v.get("source_sentence") and v.get("table_row"):
        return (f"{where} carries BOTH source_sentence and table_row - use source_sentence "
                "for a sentence the paper contains, table_row for a row reassembled from a "
                "table")
    # v15, 2026-09-20: a value may be marked as coming from an OCR'd image-only PDF. Nothing
    # is admitted on that basis yet - the ruling is Rami's and Amit's - but a value that IS
    # admitted must SAY SO, permanently and per field, so that every figure the corpus
    # produces can be computed with it and without it. An unmarked OCR value would be
    # indistinguishable from an extracted one, which is the whole thing the `ocr/` quarantine
    # was built to prevent.
    ev = v.get("evidence")
    if ev is not None and ev not in ("extracted", "ocr"):
        return f"{where}.evidence must be 'extracted' or 'ocr' (omit it for extracted)"
    return None


# v16, 2026-09-21: an author's stated ALTERNATIVE must not be resolved into one value by
# two independent regexes. `normalize.duration_min` and `normalize.temperature_c` each scan
# the whole excerpt and each has its own precedence ("overnight" beats a bare number, "RT"
# beats a bare number). Given "for 2 h at RT or overnight at 4 C" the first returns 960 and
# the second returns 20, so the corpus stored 960 min at 20 C: a condition the paper never
# describes, assembled from one branch's clock and the other's thermometer. Six records in
# the cancer arm carried exactly that pair, and one in immunology stored an EDTA buffer at
# the citrate branch's pH.
#
# The check below fires only when the stored values match NO branch, which is the case that
# is wrong under every reading. Choosing a branch, or counting a stated alternative as
# specified at all, is a ruling for Rami and Amit; recording both branches under
# `alternatives` satisfies this check and leaves that ruling open.
_ALT_MARK = re.compile(r"(?i)\beither\b|\balternatively\b|\bor\b")
_ALT_TIME = re.compile(r"(?i)(\d+(?:\.\d+)?)\s*(min(?:ute)?s?|h(?:ours?|rs?|r)?\b|s(?:ec(?:onds?)?)?\b)")
_ALT_ON = re.compile(r"(?i)\b(overnight|o/n|o\.n\.)\b")
_ALT_TEMP = re.compile(r"(?i)(?:(-?\d+(?:\.\d+)?)\s*°?\s*C\b)|\b(room\s*temp(?:erature)?|RT|ambient)\b")
_ALT_SLOTS = ("fixation", "retrieval", "permeabilization", "blocking",
              "primary_incubation", "secondary_incubation", "washes")


def _alt_branch(part: str):
    t = c = None
    m = _ALT_TIME.search(part)
    if m:
        n, u = float(m.group(1)), m.group(2).lower()
        t = n * 60 if u.startswith("h") else (n / 60 if u.startswith("s") else n)
    elif _ALT_ON.search(part):
        t = 960.0
    m = _ALT_TEMP.search(part)
    if m:
        c = float(m.group(1)) if m.group(1) is not None else 20.0
    return t, c


def alternative_condition_errors(rec: dict) -> list:
    """A stored time/temperature pair that belongs to no branch the author offered."""
    out = []
    for i, app in enumerate(rec.get("applications") or []):
        for slot in _ALT_SLOTS:
            v = app.get(slot)
            items = v if isinstance(v, list) else ([v] if isinstance(v, dict) else [])
            for node in items:
                if not isinstance(node, dict) or node.get("stated") is not True:
                    continue
                if node.get("alternatives"):
                    continue
                t, c = node.get("time_min"), node.get("temp_c")
                if t is None or c is None:
                    continue
                raw = node.get("raw") or ""
                if not _ALT_MARK.search(raw):
                    continue
                parts = [p for p in re.split(r"(?i)\s*,?\s*\bor\b\s*", raw) if p.strip()]
                if len(parts) < 2:
                    continue
                br = [_alt_branch(p) for p in parts]
                if sum(1 for bt, bc in br if bt is not None and bc is not None) < 2:
                    continue          # one side names no condition: not an alternative
                if any(abs(bt - t) < 1e-6 and abs(bc - c) < 1e-6 for bt, bc in br):
                    continue          # the stored pair is one of the branches
                out.append(
                    f"applications[{i}].{slot} stores time_min={t} with temp_c={c}, which "
                    f"matches neither condition the author offered ({raw!r}). Record both "
                    "under `alternatives` rather than resolving them into one value.")
    return out


# v15, 2026-09-22. The new fields are OPTIONAL, so nothing already in the corpus becomes
# invalid, but a reader who writes one must write it correctly. An optional field with no
# validation is a field that silently fills with junk: `excluded_reason` spent 429 rows as
# free text before anyone noticed.
ENRICH_METHODS = {"magnetic_beads", "facs_sort", "density_gradient", "rbc_lysis", "other"}
STIM_ROLES = {"stimulus", "costimulus", "secretion_block"}
SPILLOVER_CONTROLS = {"compensation_beads", "single_stained_cells", "unmixing_reference",
                      "not_stated"}
STAINING_CONTROLS = {"unstained", "isotype", "fmo", "biological_negative", "not_stated"}


def v15_errors(rec: dict) -> list:
    out = []
    n_ab = len(rec.get("antibodies") or [])
    for i, ab in enumerate(rec.get("antibodies") or []):
        sr = ab.get("same_reagent_as")
        if sr is not None:
            if not isinstance(sr, int) or not (0 <= sr < n_ab):
                out.append(f"antibodies[{i}].same_reagent_as must be an index into "
                           f"antibodies[] (0..{n_ab - 1})")
            elif sr == i:
                out.append(f"antibodies[{i}].same_reagent_as points at itself")
        if ab.get("target_not_stated") is True and ab.get("target"):
            out.append(f"antibodies[{i}] sets target_not_stated but also gives a target")
    for i, app in enumerate(rec.get("applications") or []):
        en = app.get("enrichment")
        if isinstance(en, dict) and en.get("stated") is True:
            m = en.get("method")
            if m is not None and m not in ENRICH_METHODS:
                out.append(f"applications[{i}].enrichment.method must be one of "
                           f"{sorted(ENRICH_METHODS)}")
            if not (en.get("source_sentence") or en.get("table_row")):
                out.append(f"applications[{i}].enrichment is stated but has no evidence")
        st = app.get("stimulation")
        if isinstance(st, dict):
            for j, ag in enumerate(st.get("agents") or []):
                if not isinstance(ag, dict) or ag.get("role") not in STIM_ROLES:
                    out.append(f"applications[{i}].stimulation.agents[{j}].role must be "
                               f"one of {sorted(STIM_ROLES)}")
        cy = app.get("cytometry")
        if isinstance(cy, dict):
            for field, vocab in (("spillover_controls", SPILLOVER_CONTROLS),
                                 ("staining_controls", STAINING_CONTROLS)):
                v = cy.get(field)
                if v is None:
                    continue
                vs = v if isinstance(v, list) else [v]
                bad = [x for x in vs if x not in vocab]
                if bad:
                    out.append(f"applications[{i}].cytometry.{field}: {bad} not in "
                               f"{sorted(vocab)}")
    return out


def ocr_provenance_errors(rec: dict) -> list:
    """Nothing identifying may carry evidence: ocr, and an OCR value must name its file."""
    out = []

    def walk(o, path=""):
        if isinstance(o, dict):
            if o.get("evidence") == "ocr":
                if not o.get("evidence_file"):
                    out.append(f"{path} is marked evidence: ocr but names no evidence_file - "
                               "an OCR claim must point at the sidecar it came from")
                leaf = path.rsplit(".", 1)[-1].split("[")[0]
                if leaf in OCR_FORBIDDEN:
                    out.append(f"{path} may not come from OCR: an identifier read off a scan "
                               "joins to nothing, or to the wrong thing")
            for k, v in o.items():
                if k in OCR_FORBIDDEN and isinstance(v, dict) and v.get("evidence") == "ocr":
                    out.append(f"{path}.{k} may not come from OCR")
                walk(v, f"{path}.{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{path}[{i}]")

    walk(rec)
    return out


def verify_source_sentences(rec: dict, paths) -> dict:
    """Every source_sentence must appear VERBATIM in the paper. Nothing checked this.

    The schema's whole auditability claim is that any stored value can be traced back to a
    sentence the paper actually contains. Until 2026-09-16 nothing enforced it, so a
    paraphrase, a a sentence stitched from two places, or a hallucinated quote would pass
    validation and sit in the corpus indistinguishable from a real one.

    Whitespace is normalised on both sides before comparing, because supplementary text
    extracted from a PDF breaks sentences across lines mid-phrase and a literally verbatim
    quote would then contain newlines. Nothing else is normalised: case, punctuation and
    wording must match.
    """
    blob = " ".join(open(p, encoding="utf-8", errors="replace").read() for p in paths)
    norm = lambda t: re.sub(r"\s+", " ", t or "").strip()
    hay = norm(blob)
    found = missing = 0
    misses = []

    def walk(node, where):
        nonlocal found, missing
        if isinstance(node, dict):
            ss = node.get("source_sentence")
            if isinstance(ss, str) and ss.strip():
                if norm(ss) in hay:
                    found += 1
                else:
                    missing += 1
                    misses.append((where, norm(ss)[:110]))
            for k, v in node.items():
                if k != "source_sentence":
                    walk(v, f"{where}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{where}[{i}]")

    walk(rec, "")
    return {"checked": found + missing, "verified": found, "missing": missing,
            "misses": misses}


def verify_table_rows(rec: dict, paths) -> dict:
    """A reconstructed table row is evidence, but it is not a quotation, and it must not be
    checked as one.

    The retroactive audit of 2026-09-18 found 434 source sentences that appear nowhere in
    the paper at any level of looseness. 410 of them sit in `antibodies[]`, and they are not
    inventions: they are rows a reader reassembled from a PDF table whose columns the text
    extractor had detached from their rows. "CD117-APC-Cy7 105826; RRID: AB_1626278" is
    faithful to the table and is not a sentence anyone wrote, so the verbatim check can
    never pass it, and dressing it as a `source_sentence` made 2.6% of the corpus look
    fabricated when it was merely re-tabulated.

    So such evidence goes in `table_row` instead, and is checked differently: every
    distinctive token - catalogue numbers, RRIDs, clone codes, any word over six letters -
    must appear somewhere in the source. That is weaker than verbatim by design. It cannot
    confirm the row was assembled correctly; it can only confirm every piece of it came from
    the paper. A row where a token is missing is reported as WEAK and needs a human.
    """
    blob = " ".join(open(p, encoding="utf-8", errors="replace").read() for p in paths).lower()
    checked = verified = 0
    misses = []

    def toks(t):
        # A hyphen left on the outside of a token is a line break, not part of the token:
        # a PDF that wraps "29766-1-AP 20UL" mid-cell yields "29766-1-AP-", and checking that
        # against the paper fails on a character the paper never had. Strip it before
        # comparing. Inner hyphens are untouched, so 29766-1-AP still has to match in full.
        out = set()
        for x in re.findall(r"[A-Za-z0-9#_\-]{5,}", t or ""):
            x = x.strip("-")
            if len(x) >= 5 and (re.search(r"\d", x) or len(x) > 6):
                out.add(x.lower())
        return out

    def walk(node, where):
        nonlocal checked, verified
        if isinstance(node, dict):
            tr = node.get("table_row")
            if isinstance(tr, str) and tr.strip():
                checked += 1
                k = toks(tr)
                absent = [t for t in k if t not in blob]
                if not absent:
                    verified += 1
                else:
                    misses.append((where, "missing %s in: %s"
                                   % (", ".join(sorted(absent)[:3]), tr[:80])))
            for kk, v in node.items():
                if kk != "table_row":
                    walk(v, f"{where}.{kk}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{where}[{i}]")

    walk(rec, "")
    return {"checked": checked, "verified": verified, "weak": checked - verified,
            "misses": misses}


def _fill(d: dict, key: str, mapped, field: str | None = None):
    """Map a token from `raw`, but NEVER overwrite a deliberate null.

    The old line was `d[key] = token(field, raw) or d.get(key)`. Because `token()` returns
    "other" for any non-empty raw it cannot map, a slot the reader had deliberately marked
    as carrying nothing analysable came back with a value — and `slot_usable` then counted
    it as COVERED. Two shapes hit this constantly:

        detection {"stated": true, "value": null, "raw": "HRP-conjugated secondary"}
        retrieval {"stated": true, "buffer": null, "raw": "after antigen retrieval"}

    Both are the honest "the paper mentioned the step and said nothing usable" that the
    extraction prompt's rule 4 exists to record. Back-filling `other` reversed that rule and
    inflated the coverage headline in our own favour — the exact error the schema warns
    about. Reported independently by four readers on 2026-09-17.

    A key the reader did not write at all is still filled, because that is a genuine
    omission rather than a statement. An explicit null is a statement.

    `field` closes the mirror-image hole. `token()` returns "other" whenever it cannot map
    `raw`, and "other" is truthy, so a reader who correctly named a token the regexes do
    not yet cover had it overwritten by "other" every time — meaning a reader proposal
    could never rescue a slot, only lose to one. With `field` given, a reader value that is
    already in that field's controlled vocabulary survives an unmapped "other"; anything
    the reader invented still does not, so the vocabulary stays closed. Reported on
    2026-09-16 (PMC9203519 validation `supplier` -> `other`)."""
    if key in d and d.get(key) is None:
        return None
    cur = d.get(key)
    if mapped == "other" and field and cur and cur != "other":
        if cur in {tok for _, tok in N.VOCAB.get(field, ())}:
            return cur
    return mapped or cur


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("record", nargs="?", help="JSON file holding one record")
    ap.add_argument("--replace", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--validate-corpus", action="store_true")
    ap.add_argument("--access-route",
                    choices=["fully_oa_journal", "hybrid_oa", "author_manuscript"],
                    help="how the full text was reachable; author_manuscript deposits often "
                         "LACK supplementary files, which mimics poor reporting")
    ap.add_argument("--arm", choices=["random", "clustered"],
                    help="sampling arm: random = drawn at random for the reporting "
                         "statistic; clustered = chosen because of its lab, for the ICC")
    ap.add_argument("--source", nargs="*", default=None, metavar="FILE",
                    help="Methods and supplementary text this record was read from. Every "
                         "source_sentence is checked to appear verbatim in them.")
    ap.add_argument("--strict-source", action="store_true",
                    help="with --source, REFUSE the record if any source_sentence is "
                         "not found rather than warning")
    ap.add_argument("--no-source-check", action="store_true",
                    help="ingest WITHOUT verifying the source sentences. Requires a reason "
                         "and is recorded in the record, because 213 of the first 250 "
                         "records were ingested before this check existed and nobody could "
                         "tell afterwards which ones")
    ap.add_argument("--no-source-check-reason", default="",
                    help="why the check is being skipped; stored in source.source_sentences")
    ap.add_argument("--allow-unconfirmed", action="store_true",
                    help="accept a parsed lab identity the parser flagged as unreliable")
    args = ap.parse_args()

    if args.validate_corpus:
        rows = load_corpus()
        bad = 0
        for r in rows:
            errs = validate(r)
            if errs:
                bad += 1
                print(f"✗ {r.get('ids',{}).get('doi','?')}")
                for e in errs:
                    print(f"    {e}")
        print(f"\n{len(rows)} records, {bad} invalid")
        return 1 if bad else 0

    if not args.record:
        ap.error("a record file is required")
    rec = json.load(open(args.record, encoding="utf-8"))
    if args.arm:
        rec.setdefault("ids", {})["arm"] = args.arm
    if args.access_route:
        rec.setdefault("ids", {})["access_route"] = args.access_route

    errs = validate(rec)
    if errs:
        print("REFUSED — record is not valid:\n")
        for e in errs:
            print("  •", e)
        return 1

    # The check is no longer opt-in. A retroactive audit on 2026-09-18 found that 213 of
    # the first 250 records had never been verified at all - not because they failed, but
    # because --source was optional and early waves predated it, and nothing in the record
    # said so. An unverified record is indistinguishable from a verified one at rest, which
    # is the property that made the gap invisible for two weeks.
    if not args.source and not args.no_source_check:
        print("REFUSED — no --source given.\n")
        print("  Every source_sentence must be checked against the text the record was read")
        print("  from. Pass --source <bundle.txt>, or --no-source-check with")
        print("  --no-source-check-reason '<why>' if there is genuinely no text to check")
        print("  against; the reason is stored in the record so it stays visible.")
        return 1

    if args.source:
        v = verify_source_sentences(rec, args.source)
        rec.setdefault("source", {})["source_sentences"] = {
            k: v[k] for k in ("checked", "verified", "missing")}
        mark = "✓" if not v["missing"] else "✗"
        print(f"{mark} source_sentence {v['verified']}/{v['checked']} found verbatim")
        for where, txt in v["misses"][:12]:
            print(f"    NOT FOUND {where}: {txt}…")
        if v["missing"] and args.strict_source:
            print("REFUSED — --strict-source and a source_sentence is not in the paper")
            return 1
        tr = verify_table_rows(rec, args.source)
        if tr["checked"]:
            rec["source"]["table_rows"] = {k: tr[k] for k in ("checked", "verified", "weak")}
            m2 = "✓" if not tr["weak"] else "✗"
            print(f"{m2} table_row {tr['verified']}/{tr['checked']} with every "
                  f"distinctive token present")
            for where, txt in tr["misses"][:8]:
                print(f"    WEAK {where}: {txt}…")
    elif args.no_source_check:
        if not args.no_source_check_reason.strip():
            print("REFUSED — --no-source-check requires --no-source-check-reason")
            return 1
        rec.setdefault("source", {})["source_sentences"] = {
            "checked": 0, "verified": 0, "missing": 0,
            "skipped_reason": args.no_source_check_reason.strip()}
        print("⚠ source sentences NOT verified: " + args.no_source_check_reason.strip())

    rec = normalise(rec)

    # A lab the parser could not read is REFUSED, not guessed. One wrong cluster
    # contaminates every ICC the corpus will ever produce, and the fix is one CSV line.
    lab = rec["lab"]
    if lab.get("confidence") == "low" and not args.allow_unconfirmed:
        raw = lab.get("last_author_raw")
        print(f"REFUSED — cannot settle the lab identity for {raw!r}.\n")
        print("  " + lab.get("needs_confirm", ""))
        print(f"\n  Add a row to {ROSTER} (create it with this header if absent):\n")
        print("      last_author_raw,lab_id,orcid,affiliation")
        print(f'      "{raw}",<lab-id-you-assign>,,\n')
        print("  Use the SAME lab_id for every spelling of this PI, and a different one")
        print("  for a different PI who happens to share a surname.")
        print("  --allow-unconfirmed proceeds with the parser's guess (records it as low).")
        return 1

    # Domain gate. Warn, don't refuse: MeSH indexing lags publication by months, so a
    # recent paper can be genuinely in-domain with no terms assigned yet. A refusal there
    # would block real data; a warning that names what it checked does not.
    ids = rec["ids"]
    if ids["domain_status"] != "confirmed" and not args.dry_run:
        # ONLY `needs_check` goes to the reviewer. `unscreened` means PubMed has not
        # indexed the paper yet, so the gate had nothing to run on — that is a fact about
        # PubMed's backlog, not a doubt about the paper, and mixing the two put fifteen
        # obviously-cancer papers ("Type I interferon response in astrocytes promotes brain
        # metastasis", "Antitumor CD4+ T Helper 1 Cells...") in front of a human as though
        # their domain were in question. Rami, 2026-09-16: "These are clearly cancer, am I
        # missing something?" He was not. An unindexed paper is re-checked by re-running
        # fetch_mesh later, which is a job for the pipeline, not for a person.
        queued = ids["domain_status"] != "unscreened" and queue_for_review(rec)
        if ids["domain_status"] == "unscreened":
            print("⚠ NOT YET INDEXED — PubMed returned no MeSH terms, so the domain gate "
                  "had nothing to run on.")
            print("  This is not a domain doubt. Re-run fetch_mesh.py once PubMed catches "
                  "up.\n")
        else:
            print(f"⚠ FLAGGED FOR YOUR REVIEW — {len(ids['mesh_terms'])} MeSH terms, "
                  "none of them a neoplasm term:")
            print(f"    {', '.join(ids['mesh_terms'][:9])}")
            print("  A cancer-sounding title or affiliation is NOT evidence: the paper that")
            print("  prompted this check said 'tumor suppressor' in its title and came from")
            print("  a cancer centre, and was developmental biology.")
        print(f"  {'queued in' if queued else 'already listed in'} {REVIEW}"
              " — open it, put keep or exclude in the verdict column.\n")

    doi = rec["ids"]["doi"].strip().lower()
    rec["ids"]["doi"] = doi

    rows = load_corpus()
    existing = next((i for i, r in enumerate(rows) if (r.get("ids", {}).get("doi") or "").lower() == doi), None)
    if existing is not None and not args.replace:
        print(f"REFUSED — {doi} is already in the corpus. Use --replace to overwrite.")
        return 1

    apps = rec.get("applications", [])
    cov = [a.get("coverage_fraction", 0) for a in apps]
    print(f"title      {(rec['ids'].get('title') or '(not recorded)')[:66]}")
    print(f"DOI        {doi}")
    ev, st = rec["ids"]["domain_evidence"], rec["ids"]["domain_status"]
    verdict = N.read_domain_verdicts(REVIEW).get(rec["ids"]["doi"].strip().lower(), "")
    print("domain     " + (f"cancer — {', '.join(ev[:3])}" if ev else
                           f"{st.upper()}" + (f" → you marked it '{verdict}'" if verdict
                                              else " — NEEDS YOUR CHECK")))
    print(f"lab        {rec['lab']['lab_id']}  "
          f"({rec['lab'].get('confidence')}, from {rec['lab'].get('lab_id_source')})")
    print(f"source     {rec['source']['kind']}, route={rec['ids']['access_route']}")
    if (rec.get("source") or {}).get("supplementary_unread"):
        print("           ⚠ cites supplementary material that was NOT read — coverage is a "
              "floor")
    strat = rec["ids"]["stratum"]
    print(f"stratum    {strat}" + ("   ⚠ no prep_type stated — this paper counts toward "
                                   "neither lab target" if strat == "unclassified" else ""))
    print(f"apps       {', '.join(a['app'] for a in apps)}")
    cov_str = ", ".join("%s=%.0f%%" % (a["app"], 100 * a.get("coverage_fraction", 0)) for a in apps)
    print("coverage   " + cov_str)
    md = rec["mdar"]
    print("MDAR       " + "  ".join(
        # `review` needs its own glyph: it means "a human must look", and printing it as
        # ✗ made it indistinguishable from not_met — erasing the one distinction the state
        # was added for. Found 2026-09-17.
        f"{k}={'✓' if v == 'met' else '~' if v == 'partial' else '–' if v == 'na' else '?' if v == 'review' else '✗'}"
        for k, v in md.items()))
    print(f"antibodies {len(rec.get('antibodies', []))}"
          f" ({sum(1 for a in rec.get('antibodies',[]) if a.get('rrid'))} with RRID)")
    if N.UNMAPPED:
        print(f"unmapped   {len(N.UNMAPPED)} value(s) → other  (logged for vocabulary review)")

    if args.dry_run:
        print("\n[dry run] nothing written")
        return 0

    if existing is not None:
        rows[existing] = rec
    else:
        rows.append(rec)
    write_corpus(rows)
    flush_unmapped()
    print(f"\n✓ {'replaced' if existing is not None else 'appended'} — corpus now holds {len(rows)} papers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
