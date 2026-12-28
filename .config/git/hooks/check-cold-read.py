#!/usr/bin/env python3
"""Block a post or manuscript with numbers in it until a cold reader has audited it.

A cold reader is a fresh agent given the document and its data but not the author's
reasoning (~/.claude/agents/cold-reader.md). Its report is recorded as a receipt under
<git dir>/cold-reads/, which is never committed: jjd.io is a public repo.

A staged document passes when any of these holds:
  * it is not under posts/ or manuscript(s)/, is marked `draft: true`, or has fewer than
    MIN_FIGURES figures in its prose (essays do not need a data audit)
  * the edit since HEAD is small and touches no sentence containing a figure
  * a receipt covers it: at most MAX_DRIFT of its words changed since the audited text,
    which leaves room to fix what the reader found but not to rewrite the piece

What this does NOT prove: that the report is any good, or that its findings were handled.
It makes skipping the read a visible act instead of an oversight.

Usage:  check-cold-read.py FILE [FILE ...]                 pre-commit check of STAGED content
        check-cold-read.py record DOC REPORT               record a report; run BEFORE fixing DOC
        check-cold-read.py status DOC                      judge the worktree copy
Skip once, with a reason that is logged:  SKIP_COLD_READ="why" git commit ...
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

FOLDERS = {"posts", "_posts", "manuscript", "manuscripts"}
SUFFIXES = {".qmd", ".md", ".Rmd"}
MIN_FIGURES = 5
MAX_DRIFT = 0.20     # share of words changed since the audited text
SMALL_EDIT = 0.03    # share of words changed since HEAD
FIGURE = re.compile(r"\d")
YEAR = re.compile(r"\b(?:1[89]|20)\d\d\b")


def git(*args: str) -> str | None:
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def split_front(text: str) -> tuple[str, str]:
    m = re.match(r"---\n(.*?)\n---\n", text, flags=re.S)
    return (m.group(1), text[m.end():]) if m else ("", text)


def sentences(text: str) -> list[str]:
    """Reader-visible sentences, including title, subtitle and description: claims live there too."""
    front, body = split_front(text)
    head = re.findall(r"^(?:title|subtitle|description):\s*(.+)$", front, flags=re.M)
    body = re.sub(r"<!--.*?-->", " ", body, flags=re.S)
    body = re.sub(r"^```.*?^```", " ", body, flags=re.S | re.M)
    body = re.sub(r"\]\([^)]*\)(\{[^}]*\})?", "] ", body)     # link and image targets
    body = re.sub(r"https?://\S+|<[^>]+>|^:::.*$", " ", body, flags=re.M)
    out = []
    for para in ["\n\n".join(head)] + re.split(r"\n\s*\n|\n(?=[|#*-])", body):
        para = re.sub(r"\s+", " ", para).strip()
        out += [s.strip() for s in re.split(r"(?<=[.!?])\s+", para) if re.search(r"\w", s)]
    return out


def has_figure(s: str) -> bool:
    return bool(FIGURE.search(YEAR.sub(" ", s)))


def changed(old: list[str], new: list[str]) -> tuple[float, list[str]]:
    """Share of words in sentences added or removed (whichever is larger), and those sentences.

    Removals count: dropping an inconvenient sentence is exactly what a cold read looks for.
    """
    a, b = Counter(old), Counter(new)
    gone, come = list((a - b).elements()), list((b - a).elements())
    words = lambda ss: sum(len(s.split()) for s in ss)
    total = max(words(old), words(new), 1)
    return max(words(gone), words(come)) / total, gone + come


def store() -> Path:
    d = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    if d is None:
        sys.exit("cold-read: not inside a git repository")
    return Path(d.strip()) / "cold-reads"


def in_scope(path: str) -> bool:
    p = Path(path)
    return p.suffix in SUFFIXES and bool(FOLDERS & set(p.parts[:-1]))


def judge(text: str, head: str | None) -> tuple[bool, str]:
    front, _ = split_front(text)
    if re.search(r"^draft:\s*true\s*$", front, flags=re.M | re.I):
        return True, "draft"
    now = sentences(text)
    n = sum(map(has_figure, now))
    if n < MIN_FIGURES:
        return True, f"only {n} sentence(s) with figures"
    if head is not None:
        share, diff = changed(sentences(head), now)
        if share <= SMALL_EDIT and not any(map(has_figure, diff)):
            return True, "small edit, no figures touched"
    best = None
    for f in store().glob("*.json"):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
            share = changed(r["sentences"], now)[0]
        except (OSError, ValueError, KeyError):
            continue
        if best is None or share < best[0]:
            best = (share, r["when"])
    if best and best[0] <= MAX_DRIFT:
        return True, f"cold read {best[1]}, {best[0]:.0%} of words changed since"
    if best and best[0] < 0.6:
        return False, f"last cold read ({best[1]}) is out of date: {best[0]:.0%} of words changed since"
    return False, f"no cold read on record ({n} sentences with figures)"


def record(doc: str, report: str) -> int:
    text = Path(report).read_text(encoding="utf-8")
    missing = [h for h in ("Findings", "Not checked") if h.lower() not in text.lower()]
    if missing or len(text.split()) < 80:
        print(f"cold-read: {report} does not look like a cold-reader report "
              f"(missing: {', '.join(missing) or 'length'})")
        return 1
    body = Path(doc).read_text(encoding="utf-8")
    when = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    key = hashlib.sha256(body.encode()).hexdigest()[:12]
    d = store()
    d.mkdir(exist_ok=True)
    f = d / f"{Path(doc).stem}-{when[:10]}-{key}.json"
    f.write_text(json.dumps({"doc": doc, "when": when, "sentences": sentences(body), "report": text}, indent=1),
                 encoding="utf-8")
    print(f"cold-read: recorded {f}")
    return 0


def check(paths: list[str]) -> int:
    blocked = []
    for p in filter(in_scope, paths):
        text = git("show", f":{p}")
        if text is None:
            continue
        ok, why = judge(text, git("show", f"HEAD:{p}"))
        if not ok:
            blocked.append((p, why))
    if not blocked:
        return 0
    reason = os.environ.get("SKIP_COLD_READ", "").strip()
    if len(reason.split()) >= 2:
        d = store()
        d.mkdir(exist_ok=True)
        with open(d / "skipped.log", "a", encoding="utf-8") as f:
            for p, _ in blocked:
                f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M}\t{p}\t{reason}\n")
        print(f"cold-read: skipped, reason logged: {reason}")
        return 0
    print("BLOCKED: a post or manuscript with figures needs a cold read before it is committed.")
    for p, why in blocked:
        print(f"  {p}: {why}")
    print("  1. Run the cold-reader agent on the document and its data paths (not your conclusions).")
    print("  2. Save its report, then BEFORE editing the document:")
    print(f"     python3 {Path(__file__).resolve()} record DOC REPORT")
    print("  3. Verify and fix what it found, re-stage, commit.")
    print('  Skip once, logged:  SKIP_COLD_READ="the reason, in words" git commit ...')
    return 1


def main(argv: list[str]) -> int:
    if argv[:1] == ["record"] and len(argv) == 3:
        return record(argv[1], argv[2])
    if argv[:1] == ["status"] and len(argv) == 2:
        rel = git("ls-files", "--full-name", "--", argv[1])
        head = git("show", f"HEAD:{rel.strip()}") if rel and rel.strip() else None
        ok, why = judge(Path(argv[1]).read_text(encoding="utf-8"), head)
        print("PASS" if ok else "BLOCK", why)
        return 0 if ok else 1
    return check(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
