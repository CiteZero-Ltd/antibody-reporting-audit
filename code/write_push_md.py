# -*- coding: utf-8 -*-
"""A-0227 item 3: repo_release/PUSH.md, the exact commands Amit runs. Deposit-relative."""
import io, os, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
DEPOSIT = os.path.dirname(HERE) if os.path.basename(HERE) == "code" else HERE
REL = os.path.join(DEPOSIT, "repo_release")
MAN = os.path.join(REL, "RELEASE_SHA256SUMS.txt")
lines = io.open(MAN, encoding="utf-8").read().splitlines()
n = len(lines)
man_sha = hashlib.sha256(io.open(MAN, "rb").read()).hexdigest()
txt = """# Pushing the release. Amit runs these; this session does not push.

`repo_release/` is what the repository should hold at tag `v1.0.0`: `README.md`, `LICENSE`,
`CITATION.cff` and `code/`. That is {n} files, listed with their SHA-256 in
`RELEASE_SHA256SUMS.txt`.

`RELEASE_SHA256SUMS.txt` and this `PUSH.md` are **not** part of the release: one is the checklist
for verifying the tag, the other is these instructions. The commands below leave both out, and the
manifest lists neither, so after the push the tag's tree should match the manifest exactly.

## One thing to change first

`CITATION.cff` carries `date-released: 9999-01-01`. That is deliberate, so the placeholder fails
loudly rather than passing as a real date (A-0226 item 3). **Replace it with the publication date
before committing.**

## The commands

Run from a directory where you want a fresh clone. Replace `/path/to` with the path to this
`repo_release` folder.

```sh
git clone https://github.com/CiteZero-Ltd/antibody-reporting-audit.git
cd antibody-reporting-audit
git switch main

# take out everything that is tracked, so the release is exactly this folder and nothing else
git rm -r --quiet .

# copy the release in, leaving out the verification manifest
rsync -a --exclude RELEASE_SHA256SUMS.txt --exclude PUSH.md /path/to/repo_release/ .

# set the real release date in CITATION.cff, then check it took
#   (edit the file, then:)
grep '^date-released:' CITATION.cff

git add -A
git status            # expect README.md, LICENSE, CITATION.cff and code/ only
git commit -m "Release v1.0.0: analysis code for the antibody-reporting audit"
git tag -a v1.0.0 -m "v1.0.0: analysis code accompanying the article"
git push origin main
git push origin v1.0.0
```

If `rsync` is not available, use `cp -a /path/to/repo_release/. .` and then
`rm RELEASE_SHA256SUMS.txt PUSH.md`.

## Verifying the tag afterwards

From a clone checked out at the tag:

```sh
git checkout v1.0.0
sha256sum -c RELEASE_SHA256SUMS.txt      # with the manifest copied in beside the files
```

Or let this session do it: once the tag is on GitHub, it will fetch the tag's tree and compare every
file's SHA-256 against the manifest, and report any file that differs, is missing, or is present but
unlisted. That check replaces the tag check in A-0225 item 2.

The manifest's own SHA-256 is {man_sha}.

## Note on the repository as it stands

Before this release the repository has no root `LICENSE`, no `LICENSE.md` and no `COPYING`, and its
GitHub `license` field is null, so nothing there states terms. It also has no tags. Both are fixed
by the commands above: the root `LICENSE` arrives with the three-point header, and `v1.0.0` becomes
the first tag.
""".format(n=n, man_sha=man_sha)
with io.open(os.path.join(REL, "PUSH.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write(txt)
print("repo_release/PUSH.md written; manifest lists %d files" % n)
