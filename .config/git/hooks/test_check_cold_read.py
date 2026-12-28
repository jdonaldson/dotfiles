"""End-to-end tests: real commits in a throwaway repo, through the real global pre-commit hook.

Run:  python3 test_check_cold_read.py
"""
import os
import subprocess
import tempfile
from pathlib import Path

HOOKS = Path(__file__).resolve().parent
GATE = HOOKS / "check-cold-read.py"
FRONT = '---\ntitle: "Counting mice in orbit"\n---\n\n'
# distinct sentences, 30 of them carrying a figure
BODY = "\n\n".join(f"Group {w} of the mice had {i + 3} animals and lost {i * 7 + 1} percent of thymus weight."
                   for i, w in enumerate("abcdefghijklmnopqrstuvwxyzABCD")) + "\n\nThe rest is plain wording here.\n"
REPORT = "# Findings\n" + "One claim has no source in the record. " * 15 + "\n# Not checked\nNothing else.\n"


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
        env.pop("SKIP_COLD_READ", None)

        def git(*a, **extra):
            return subprocess.run(["git", "-C", tmp, "-c", f"core.hooksPath={HOOKS}", "-c", "commit.gpgsign=false", *a],
                                  capture_output=True, text=True, env={**env, **extra})

        def commit(path, text, **extra):
            f = root / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text)
            git("add", path)
            r = git("commit", "-m", "test commit", **extra)
            out = r.stdout + r.stderr
            if r.returncode:
                assert "BLOCKED" in out, f"failed for another reason: {out}"
                git("reset", "-q", "--", path)
            return r.returncode == 0

        def tool(*a):
            return subprocess.run(["python3", str(GATE), *a], cwd=tmp, capture_output=True, text=True, env=env)

        r = subprocess.run(["git", "init", "-q", "--template=", tmp], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        post, results = "posts/counting-mice-in-orbit.qmd", []

        def expect(name, got, want):
            results.append(got == want)
            print("ok  " if got == want else "FAIL", name)

        expect("figures outside posts/ pass", commit("docs/counting-mice.md", FRONT + BODY), True)
        expect("essay without figures passes", commit("posts/plain-mice.qmd", FRONT + "Just words, no data.\n"), True)
        expect("draft passes", commit("posts/draft-mice.qmd", FRONT.replace("title", "draft: true\ntitle", 1) + BODY), True)
        expect("new post with figures is blocked", commit(post, FRONT + BODY), False)
        expect("manuscript folder is covered", commit("x/manuscript/mice-paper.md", FRONT + BODY), False)
        expect("one-word skip reason is refused", commit(post, FRONT + BODY, SKIP_COLD_READ="1"), False)
        (root / "bad.txt").write_text("looks fine to me")
        expect("a non-report cannot be recorded", tool("record", post, "bad.txt").returncode == 0, False)
        (root / "report.txt").write_text(REPORT)
        (root / post).write_text(FRONT + BODY)
        expect("a report is recorded", tool("record", post, "report.txt").returncode == 0, True)
        fixed = BODY.replace("lost 1 percent", "lost 2 percent")
        expect("audited post with one fix passes", commit(post, FRONT + fixed), True)
        expect("wording edit passes", commit(post, FRONT + fixed.replace("plain wording", "simple wording")), True)
        rewritten = BODY.replace("lost", "gained")
        expect("rewritten claims are blocked", commit(post, FRONT + rewritten), False)
        cut = "\n\n".join(BODY.split("\n\n")[10:])
        expect("dropping a third of the claims is blocked", commit(post, FRONT + cut), False)
        expect("skip with a reason passes", commit(post, FRONT + rewritten, SKIP_COLD_READ="numbers audited elsewhere"), True)
        log = (root / ".git/cold-reads/skipped.log").read_text()
        expect("the reason is logged", "numbers audited elsewhere" in log, True)
        expect("receipts are not tracked", "cold-reads" in git("status", "--short").stdout, False)
        print(f"{sum(results)}/{len(results)} passed")
        raise SystemExit(not all(results))


main()
