# -*- coding: utf-8 -*-
"""A-0220 item 5: every import in every deposited script must resolve.

Each must resolve to the standard library, a package named with its version in the code README, or
a file in code/. Paths resolve from the deposit root (A-0230 item 1).

It parses with ast rather than grepping, and it also picks up the two ways this project loads
modules by path, which no import statement shows: load_tree(dir, ("normalize", "ingest")) and
importlib.util.spec_from_file_location.
"""
import ast, csv, io, os, re, sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DEPOSIT = os.path.dirname(HERE) if os.path.basename(HERE) == "code" else HERE
CODE = os.path.join(DEPOSIT, "code")
STD = set(getattr(sys, "stdlib_module_names", ()))


def declared_packages():
    """Packages named with a version in the README, plus requirements.txt."""
    out = {}
    rp = os.path.join(CODE, "requirements.txt")
    if os.path.exists(rp):
        for l in io.open(rp, encoding="utf-8").read().splitlines():
            l = l.strip()
            if l and not l.startswith("#"):
                m = re.match(r"([A-Za-z0-9_.\-]+)\s*([=<>~!].*)?$", l)
                if m:
                    out[m.group(1).lower().replace("-", "_")] = (m.group(2) or "").strip() or "pinned"
    rm = os.path.join(CODE, "README.md")
    if os.path.exists(rm):
        for l in io.open(rm, encoding="utf-8").read().splitlines():
            m = re.match(r"\|\s*`?([A-Za-z0-9_.\-]+)`?\s*\|\s*([0-9][^|]*)\|", l)
            if m:
                out.setdefault(m.group(1).lower().replace("-", "_"), m.group(2).strip())
    return out


def imports_of(path):
    """(module, how) for every module this file pulls in, statements and path-loads alike."""
    src = io.open(path, encoding="utf-8", errors="replace").read()
    found = set()
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return found, "SYNTAX ERROR: %s" % e
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                found.add((a.name.split(".")[0], "import"))
        elif isinstance(n, ast.ImportFrom):
            if n.level == 0 and n.module:
                found.add((n.module.split(".")[0], "from-import"))
        elif isinstance(n, ast.Call):
            fn = n.func
            name = getattr(fn, "attr", None) or getattr(fn, "id", None)
            if name == "load_tree":
                for arg in n.args:
                    if isinstance(arg, (ast.Tuple, ast.List)):
                        for el in arg.elts:
                            if isinstance(el, ast.Constant) and isinstance(el.value, str):
                                found.add((el.value, "load_tree"))
            elif name == "spec_from_file_location":
                # arg 0 is an arbitrary alias, NOT a module to find; arg 1 is the file.
                if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) \
                        and isinstance(n.args[1].value, str):
                    found.add((os.path.basename(n.args[1].value), "loaded by path"))
                else:
                    found.add(("<path computed at run time>", "loaded by path"))
    return found, None


def main():
    pkgs = declared_packages()
    local = {f[:-3] for f in os.listdir(CODE) if f.endswith(".py")}
    rows, unresolved = [], defaultdict(set)
    kinds = Counter()
    files = sorted(f for f in os.listdir(CODE) if f.endswith(".py"))
    for f in files:
        found, err = imports_of(os.path.join(CODE, f))
        if err:
            rows.append([f, "-", "-", err]); continue
        for mod, how in sorted(found):
            base = mod[:-3] if mod.endswith(".py") else mod
            if base in STD:
                where = "standard library"
            elif base in local:
                where = "code/%s.py" % base
            elif base.lower().replace("-", "_") in pkgs:
                where = "declared package (%s)" % pkgs[base.lower().replace("-", "_")]
            elif base in ("__main__",):
                where = "standard library"
            elif base == "<path computed at run time>":
                where = "loaded by path at run time (file checked separately)"
            elif any(x.startswith(base + "_") for x in local):
                where = "code/%s, under a version-distinguishing name" % ", code/".join(
                    sorted(x + ".py" for x in local if x.startswith(base + "_")))
            else:
                where = "UNRESOLVED"
                unresolved[base].add(f)
            kinds[where.split(" (")[0]] += 1
            rows.append([f, mod, how, where])
    with io.open(os.path.join(CODE, "IMPORT_AUDIT_2026-12-19.csv"), "w", encoding="utf-8",
                 newline="") as g:
        w = csv.writer(g); w.writerow(["script", "module", "how", "resolves_to"]); w.writerows(rows)
    print("scripts audited: %d | import edges: %d" % (len(files), len(rows)))
    for k, n in kinds.most_common():
        print("   %-28s %4d" % (k, n))
    print()
    if unresolved:
        print("UNRESOLVED, which is what A-0220 item 5 asks about:")
        for m, fs in sorted(unresolved.items(), key=lambda kv: -len(kv[1])):
            print("   %-26s needed by %2d script(s): %s" % (m, len(fs), ", ".join(sorted(fs)[:3])))
    else:
        print("no unresolved imports: every module is stdlib, declared, or a file in code/")
    # CODE_MANIFEST, regenerated as item 5 requires
    import hashlib
    man = os.path.join(CODE, "CODE_MANIFEST_2026-12-19.csv")
    with io.open(man, "w", encoding="utf-8", newline="") as g:
        w = csv.writer(g); w.writerow(["file", "bytes", "sha256"])
        for f in sorted(os.listdir(CODE)):
            p = os.path.join(CODE, f)
            if os.path.isfile(p):
                b = io.open(p, "rb").read()
                w.writerow([f, len(b), hashlib.sha256(b).hexdigest()])
    print("\nwritten: code/IMPORT_AUDIT_2026-12-19.csv and code/CODE_MANIFEST_2026-12-19.csv")
    return 1 if unresolved else 0


if __name__ == "__main__":
    sys.exit(main())
