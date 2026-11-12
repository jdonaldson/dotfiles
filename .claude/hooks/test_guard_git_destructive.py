"""Tests for guard-git-destructive.py against scratch repos. Run: python3 tools/safety/test_guard_git_destructive.py

Case 1 replays 2026-10-13: an ignored stray dir with no .git inside a repo whose main has uncommitted edits.
"""
import json
import os
import subprocess
import sys
import tempfile

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard-git-destructive.py")


def sh(*args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=True).stdout


def make_repo(root):
    repo = os.path.join(root, "work")
    os.makedirs(os.path.join(repo, "src"))
    os.makedirs(os.path.join(repo, "tmp", "wt-x", "detectors"))  # the stray, half-made worktree
    sh("git", "init", "-q", "-b", "main", cwd=repo)
    sh("git", "config", "user.email", "t@t", cwd=repo)
    sh("git", "config", "user.name", "t", cwd=repo)
    with open(os.path.join(repo, ".gitignore"), "w") as f:
        f.write("/tmp/\n")
    for p in ("board_side.py", "src/lib.py"):
        with open(os.path.join(repo, p), "w") as f:
            f.write("original\n")
    sh("git", "add", "-A", cwd=repo)
    sh("git", "commit", "-q", "-m", "init", cwd=repo)
    return repo


def dirty(repo):
    with open(os.path.join(repo, "board_side.py"), "w") as f:
        f.write("ANOTHER THREAD'S UNSTAGED EDIT\n")


def run_hook(cmd, cwd):
    r = subprocess.run([sys.executable, HOOK], input=json.dumps({"tool_input": {"command": cmd}, "cwd": cwd}),
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout) if r.stdout.strip() else {}


def decision(res):
    return (res.get("hookSpecificOutput") or {}).get("permissionDecision")


def safety_refs(repo):
    return sh("git", "for-each-ref", "--format=%(refname)", "refs/safety/", cwd=repo).split()


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def replay_2026_10_13_stray_dir_is_denied(repo):
    dirty(repo)
    res = run_hook(f"git -C {repo}/tmp/wt-x reset --hard -q HEAD && git -C {repo}/tmp/wt-x status", cwd=repo)
    assert decision(res) == "deny", res
    assert "PARENT repo" in res["hookSpecificOutput"]["permissionDecisionReason"]


@case
def cd_into_stray_dir_is_denied(repo):
    dirty(repo)
    assert decision(run_hook("cd tmp/wt-x && git reset --hard", cwd=repo)) == "deny"


@case
def stray_cwd_is_denied(repo):
    assert decision(run_hook("git checkout -- .", cwd=f"{repo}/tmp/wt-x")) == "deny"


@case
def toplevel_reset_on_dirty_tree_snapshots_and_is_recoverable(repo):
    dirty(repo)
    cmd = f"git -C {repo} reset --hard HEAD"
    res = run_hook(cmd, cwd="/")
    assert decision(res) is None and "refs/safety/" in res.get("systemMessage", ""), res
    refs = safety_refs(repo)
    assert len(refs) == 1
    sh("git", "reset", "--hard", "-q", "HEAD", cwd=repo)  # the command the hook allowed
    sh("git", "stash", "apply", "-q", refs[0], cwd=repo)
    assert open(os.path.join(repo, "board_side.py")).read() == "ANOTHER THREAD'S UNSTAGED EDIT\n"


@case
def clean_tree_allows_without_snapshot(repo):
    res = run_hook(f"git -C {repo} reset --hard", cwd="/")
    assert res == {} and safety_refs(repo) == []


@case
def tracked_subdir_is_allowed_with_snapshot(repo):
    dirty(repo)
    res = run_hook(f"git -C {repo}/src checkout -- lib.py", cwd="/")
    assert decision(res) is None and len(safety_refs(repo)) == 1, res


@case
def non_destructive_commands_pass_untouched(repo):
    dirty(repo)
    for cmd in ("git status", "git diff --stat", "git stash list", "git reset HEAD board_side.py",
                "git checkout main", "git restore --staged board_side.py", "git clean -n", "echo git reset --hard"):
        res = run_hook(cmd, cwd=repo)
        assert res == {}, (cmd, res)
    assert safety_refs(repo) == []


@case
def clean_force_is_denied(repo):
    for cmd in ("git clean -fd", "git clean -xdf", f"git -C {repo} clean --force"):
        assert decision(run_hook(cmd, cwd=repo)) == "deny", cmd


@case
def stash_push_snapshots(repo):
    dirty(repo)
    res = run_hook("git stash", cwd=repo)
    assert decision(res) is None and len(safety_refs(repo)) == 1


@case
def explicit_git_dir_skips_stray_check_but_snapshots(repo):
    dirty(repo)
    res = run_hook(f"git --git-dir={repo}/.git --work-tree={repo} checkout -- board_side.py",
                   cwd=f"{repo}/tmp/wt-x")
    assert decision(res) is None and len(safety_refs(repo)) == 1, res


def main():
    failed = 0
    for fn in CASES:
        with tempfile.TemporaryDirectory() as root:
            try:
                fn(make_repo(root))
                print(f"ok   {fn.__name__}")
            except AssertionError as e:
                failed += 1
                print(f"FAIL {fn.__name__}: {e}")
    print(f"{len(CASES) - failed}/{len(CASES)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
