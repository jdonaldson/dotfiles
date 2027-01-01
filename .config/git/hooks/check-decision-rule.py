#!/usr/bin/env python3
"""Keep an experiment's decision rule frozen: committed before its results, unchanged after.

Borrowed from the Lean "comparator" layout, where the claim sits in a small file apart from the
proof and a program checks that one meets the other. Opt in per experiment with a file
<project>/decision-rules/<experiment-slug>.toml. Paths in it are relative to <project>:

    question = "Should the tool offer method B as well as method A?"
    if_pass  = "add method B"
    if_fail  = "do not add it"
    results  = ["results/bakeoff-*.json"]             # every file the experiment writes
    summary  = "results/bakeoff-summary.json"         # the numbers the checks read
    frozen   = ["score.py", "summarize.py"]           # code that turns results into the summary
    # retrospective = true                            # only if results already exist

    [[checks]]                                        # all must hold
    metric = "filings.mean_gap"                       # dotted path into the summary
    op     = ">="                                     # one of > >= < <=
    value  = 0.05

The summary must also carry "decision": "pass" or "fail". A commit is blocked when:
  * a new rule's results already exist on disk (unless it admits `retrospective = true`)
  * results are added while their rule or its frozen code is not yet in HEAD, or is changing
  * a rule or its frozen code changes, or a result is deleted, once results are in HEAD
  * the summary's decision is not what the checks give

To change a rule after seeing results, write a second rule file; both stay on record.

What this does NOT prove: that the rule was a good test, that the summary describes the results,
or that nobody ran the experiment, looked, and deleted the output before committing the rule.

Usage:  check-decision-rule.py            pre-commit check of STAGED content
        check-decision-rule.py audit      re-check the order from history (finds --no-verify, squashes)
Skip once, with a reason that is logged:  SKIP_DECISION_RULE="why" git commit ...
"""
from __future__ import annotations

import datetime
import json
import operator
import os
import subprocess
import sys
from fnmatch import fnmatchcase
from pathlib import Path

FOLDER = "decision-rules"
OPS = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le}


def git(*args: str) -> str | None:
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def names(*args: str) -> set[str]:
    return set(filter(None, (git(*args) or "").split("\0")))


def is_rule(path: str) -> bool:
    return path.endswith(".toml") and Path(path).parent.name == FOLDER


class Rule:
    def __init__(self, path: str, text: str):
        import tomllib  # Python 3.11+; imported here so repos without rules never need it

        self.path = path
        self.base = Path(path).parent.parent
        d = tomllib.loads(text)
        missing = [k for k in ("question", "if_pass", "if_fail", "results", "summary", "checks") if not d.get(k)]
        if missing:
            raise ValueError(f"missing {', '.join(missing)}")
        for k in ("results", "frozen"):
            if not isinstance(d.get(k, []), list):
                raise ValueError(f"{k} must be a list")
        for c in d["checks"]:
            if not {"metric", "op", "value"} <= set(c) or c["op"] not in OPS or not number(c["value"]):
                raise ValueError(f"bad check: {c}")
        self.checks = d["checks"]
        self.retrospective = d.get("retrospective") is True
        self.summary = self.full(d["summary"])
        self.patterns = [self.full(p) for p in d["results"]] + [self.summary]
        self.frozen = {path} | {self.full(p) for p in d.get("frozen", [])}

    def full(self, p: str) -> str:
        return (self.base / p).as_posix()

    def owns(self, paths: set[str]) -> set[str]:
        return {p for p in paths if any(fnmatchcase(p, q) for q in self.patterns)} - self.frozen

    def decide(self, text: str) -> tuple[str, list[str]]:
        """Apply the checks to a summary; returns the decision and one line per check."""
        data, lines, held = json.loads(text), [], []
        for c in self.checks:
            got = data
            for key in c["metric"].split("."):
                if not isinstance(got, dict) or key not in got:
                    raise ValueError(f"summary has no {c['metric']}")
                got = got[key]
            if not number(got):
                raise ValueError(f"{c['metric']} is not a number: {got!r}")
            held.append(OPS[c["op"]](got, c["value"]))
            lines.append(f"{'PASS' if held[-1] else 'FAIL'}  {c['metric']} = {got:.4g}, needs {c['op']} {c['value']}")
        decision = "pass" if all(held) else "fail"
        if data.get("decision") != decision:
            raise ValueError(f"summary says decision = {data.get('decision')!r}, the checks give {decision!r}")
        return decision, lines


def number(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def problems() -> tuple[list[str], list[str]]:
    """(reasons to block, notes to print) for what is staged."""
    bad, notes = [], []
    index = names("ls-files", "-z")
    head = names("ls-tree", "-r", "-z", "--name-only", "HEAD")
    if not any(map(is_rule, index | head)):
        return bad, notes
    against = "HEAD" if head else (git("hash-object", "-t", "tree", "/dev/null") or "").strip()
    changed = names("diff", "--cached", "--no-renames", "--name-only", "-z", against)

    for path in sorted(filter(is_rule, index | head)):
        staged = old = None
        try:
            if path in index:
                staged = Rule(path, git("show", f":{path}") or "")
        except ValueError as e:
            bad.append(f"{path}: {e}")
            continue
        try:
            if path in head:
                old = Rule(path, git("show", f"HEAD:{path}") or "")
        except ValueError:
            pass  # malformed in HEAD: the staged text is the repair
        rule = old or staged  # the committed text wins, so editing a rule cannot loosen it
        if rule is None:
            continue
        committed, touched = rule.owns(head), rule.owns(changed)
        if staged and path in changed and not committed and not staged.retrospective:
            present = staged.owns(index | names("ls-files", "-z", "--others", "--", rule.base.as_posix()))
            if present:
                bad.append(f"{path}: {len(present)} result file(s) already exist, e.g. {min(present)}. "
                           "A rule written now is not a prediction; say `retrospective = true`.")
                continue
        moving = sorted(rule.frozen & changed)
        if committed and moving and path in head:
            bad.append(f"{', '.join(moving)}: frozen by {path}, whose results are already committed. "
                       "Write a second rule file instead.")
        gone = sorted(committed - index)
        if gone:
            bad.append(f"{path}: committed result(s) deleted, e.g. {gone[0]}")
        if touched - set(gone) and not committed and not rule.retrospective:
            late = sorted(f for f in rule.frozen if f not in head or f in changed)
            if late:
                bad.append(f"{path}: results are staged, but {', '.join(late)} must be committed before them.")
        if rule.summary in touched and rule.summary in index:
            try:
                decision, lines = rule.decide(git("show", f":{rule.summary}") or "")
            except ValueError as e:
                bad.append(f"{rule.summary}: {e}")
                continue
            label = " (retrospective: rule recorded after the results)" if rule.retrospective else ""
            notes += [f"decision-rule: {path}: {decision.upper()}{label}"] + [f"  {line}" for line in lines]
    return bad, notes


def check() -> int:
    bad, notes = problems()
    print("\n".join(notes), end="\n" if notes else "")
    if not bad:
        return 0
    reason = os.environ.get("SKIP_DECISION_RULE", "").strip()
    if len(reason.split()) >= 2:
        common = git("rev-parse", "--path-format=absolute", "--git-common-dir") or ".git"
        log = Path(common.strip()) / "decision-rule-skipped.log"
        with open(log, "a", encoding="utf-8") as f:
            for b in bad:
                f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M}\t{reason}\t{b}\n")
        print(f"decision-rule: skipped, reason logged: {reason}")
        return 0
    print("BLOCKED: a decision rule must be committed before its results and stay as written.")
    for b in bad:
        print(f"  {b}")
    print('  Skip once, logged:  SKIP_DECISION_RULE="the reason, in words" git commit ...')
    return 1


def audit() -> int:
    """Read the order back from history rather than trusting that the hook ran."""
    top = git("rev-parse", "--show-toplevel")
    if top is None:
        sys.exit("decision-rule: not inside a git repository")
    os.chdir(top.strip())
    head, failed = names("ls-tree", "-r", "-z", "--name-only", "HEAD"), False
    for path in sorted(filter(is_rule, head)):
        try:
            rule = Rule(path, git("show", f"HEAD:{path}") or "")
        except ValueError as e:
            print(f"BAD   {path}: {e}")
            failed = True
            continue
        results = rule.owns(head)
        if rule.retrospective or not results:
            print(f"{'RETRO' if rule.retrospective else 'OPEN '} {path}: {len(results)} result file(s)")
            continue
        first = (git("log", "--reverse", "--format=%H", "--", *sorted(results)) or "").split()[0]
        late = [f for f in sorted(rule.frozen)
                for last in [(git("log", "-1", "--format=%H", "--", f) or "").strip()]
                if not last or last == first or git("merge-base", "--is-ancestor", last, first) is None]
        print(f"{'LATE ' if late else 'OK   '} {path}" + (f": not settled before the results: {', '.join(late)}" if late else ""))
        failed |= bool(late)
    return int(failed)


if __name__ == "__main__":
    sys.exit(audit() if sys.argv[1:] == ["audit"] else check())
