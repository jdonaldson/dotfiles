"""End-to-end tests: real commits in throwaway repos, through the real global pre-commit hook.

Run:  python3 test_check_decision_rule.py
"""
import json
import os
import subprocess
import tempfile
from pathlib import Path

HOOKS = Path(__file__).resolve().parent
GATE = HOOKS / "check-decision-rule.py"
RULE = """question = "Is B better than A?"
if_pass = "switch to B"
if_fail = "keep A"
results = ["results/ab-*.json"]
summary = "results/ab-summary.json"
frozen = ["score.py"]
[[checks]]
metric = "mice.gap"
op = ">="
value = 0.05
"""
PATH = "decision-rules/b-against-a.toml"
passed = []


def expect(name, got, want):
    passed.append(got == want)
    print("ok  " if got == want else "FAIL", name)


def summary(gap, decision):
    return json.dumps({"mice": {"gap": gap}, "decision": decision})


class Repo:
    def __init__(self, tmp):
        self.root = Path(tmp)
        who = {f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "t"), ("EMAIL", "t@example.invalid"))}
        self.env = {**os.environ, **who}
        self.env.pop("SKIP_DECISION_RULE", None)
        r = subprocess.run(["git", "init", "-q", "--template=", tmp], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr

    def git(self, *a, **extra):
        return subprocess.run(["git", "-C", str(self.root), "-c", f"core.hooksPath={HOOKS}", "-c", "commit.gpgsign=false", *a],
                              capture_output=True, text=True, env={**self.env, **extra})

    def write(self, files):
        for path, text in files.items():
            f = self.root / path
            if text is None:
                f.unlink()
                continue
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text)

    def commit(self, files, *flags, **extra):
        """Write (None deletes), stage and commit; on a block, unstage and restore tracked files."""
        self.write(files)
        self.git("add", "-A", "--", *files)
        r = self.git("commit", "-m", "test commit", *flags, **extra)
        self.out = r.stdout + r.stderr
        if r.returncode:
            assert "BLOCKED: a decision rule" in self.out, f"failed for another reason: {self.out}"
            if self.git("rev-parse", "HEAD").returncode == 0:
                self.git("reset", "-q")
                self.git("checkout", "-q", "--", ".")
            else:
                self.git("rm", "-rq", "--cached", ".")
        return r.returncode == 0

    def audit(self):
        r = subprocess.run(["python3", str(GATE), "audit"], cwd=self.root, capture_output=True, text=True, env=self.env)
        return r.returncode, r.stdout


def main():
    with tempfile.TemporaryDirectory() as tmp:
        r = Repo(tmp)
        expect("a repo without rules is left alone", r.commit({"results/other.json": "{}"}), True)
        expect("a malformed rule is blocked", r.commit({PATH: RULE.replace(">=", "about")}), False)
        (r.root / PATH).unlink()
        r.write({"results/ab-1.json": "{}"})
        expect("a rule written after results is blocked", r.commit({PATH: RULE, "score.py": "1"}), False)
        for f in ("results/ab-1.json", PATH, "score.py"):
            (r.root / f).unlink()
        expect("a rule before results passes", r.commit({PATH: RULE}), True)
        expect("the rule can still change before results", r.commit({PATH: RULE.replace("0.05", "0.04")}), True)
        r.commit({PATH: RULE})
        expect("results before the frozen code are blocked", r.commit({"results/ab-1.json": "{}"}), False)
        r.commit({"score.py": "1"})
        expect("results with a rule edit are blocked", r.commit({"results/ab-1.json": "{}", PATH: RULE.replace("0.05", "0.01")}), False)
        r.write({"results/ab-9.json": "{}"})
        expect("loosening a rule while results sit on disk is blocked", r.commit({PATH: RULE.replace("0.05", "0.01")}), False)
        for f in ("results/ab-9.json", "results/ab-1.json"):  # ab-1 is left over from the blocked commits
            (r.root / f).unlink()
        r.commit({PATH: "question = 1"}, "--no-verify")
        expect("a malformed rule in HEAD can be repaired", r.commit({PATH: RULE}), True)
        expect("results after the rule pass", r.commit({"results/ab-1.json": "{}"}), True)
        expect("a summary claiming a false pass is blocked", r.commit({"results/ab-summary.json": summary(0.03, "pass")}), False)
        (r.root / "results/ab-summary.json").unlink(missing_ok=True)
        expect("a summary missing the metric is blocked", r.commit({"results/ab-summary.json": '{"decision": "pass"}'}), False)
        expect("an honest fail passes the hook", r.commit({"results/ab-summary.json": summary(0.03, "fail")}), True)
        expect("the verdict is printed", "FAIL  mice.gap = 0.03" in r.out, True)
        expect("loosening the rule afterwards is blocked", r.commit({PATH: RULE.replace("0.05", "0.01")}), False)
        expect("changing frozen code afterwards is blocked", r.commit({"score.py": "2"}), False)
        expect("deleting the rule is blocked", r.commit({PATH: None}), False)
        expect("deleting a result is blocked", r.commit({"results/ab-1.json": None}), False)
        expect("unrelated work passes", r.commit({"notes.txt": "hello"}), True)
        expect("audit accepts this history", r.audit()[0], 0)
        expect("one-word skip reason is refused", r.commit({"score.py": "2"}, SKIP_DECISION_RULE="1"), False)
        expect("skip with a reason passes", r.commit({"score.py": "2"}, SKIP_DECISION_RULE="fixed a crash on empty input"), True)
        expect("the reason is logged", "fixed a crash" in (r.root / ".git/decision-rule-skipped.log").read_text(), True)
        expect("audit still reports the late change", r.audit()[0], 1)

    with tempfile.TemporaryDirectory() as tmp:
        r = Repo(tmp)
        everything = {PATH: RULE, "score.py": "1", "results/ab-summary.json": summary(0.09, "pass")}
        expect("rule and results in one first commit are blocked", r.commit(everything), False)
        r.commit(everything, "--no-verify")
        expect("audit catches --no-verify", r.audit()[0], 1)

    with tempfile.TemporaryDirectory() as tmp:
        r = Repo(tmp)
        everything = {f"sub/{k}": v for k, v in everything.items()}
        everything[f"sub/{PATH}"] = "retrospective = true\n" + RULE
        expect("an admitted retrospective passes, in a subfolder", r.commit(everything), True)
        expect("and is labelled as one", "retrospective" in r.out and "RETRO" in r.audit()[1], True)
        expect("but is frozen from then on", r.commit({f"sub/{PATH}": "retrospective = true\n" + RULE.replace("0.05", "0.01")}), False)

    print(f"{sum(passed)}/{len(passed)} passed")
    raise SystemExit(not all(passed))


main()
