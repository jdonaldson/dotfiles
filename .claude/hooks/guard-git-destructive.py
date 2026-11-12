#!/usr/bin/env python3
"""PreToolUse(Bash): make destructive git commands safe to run in a shared working tree.

Origin (2026-10-13): `git worktree add tmp/wt-x` failed halfway in the sandbox and left `tmp/wt-x/` with no
`.git`. Then `git -C tmp/wt-x reset --hard HEAD` searched upward, found ~/Projects/work, and reset MAIN, which
destroyed other threads' never-staged edits. Nothing in `git fsck` could bring them back.

For each git invocation that can discard working-tree state (reset --hard/--merge/--keep, checkout with paths,
-f or `.`, restore of the worktree, switch --discard-changes/-f, rm -f, stash push/save/drop/clear, worktree
remove --force, clean -f), the hook:

1. DENIES it if the directory the command targets is not a repo's top level AND that directory is ignored or
   holds no tracked files. That is the "stray dir inside the parent repo" case. A real tracked subdirectory
   (`git -C repo/src checkout -- f`) passes.
2. SNAPSHOTS the target repo's uncommitted tracked changes before allowing the command:
   `git stash create` (it leaves the tree alone), then `refs/safety/<timestamp>`. Recover with
   `git stash apply refs/safety/<ts>` and list with `git for-each-ref refs/safety`. If the snapshot fails, the
   command is DENIED (fail closed). Snapshots older than 14 days are pruned when a new one is made.
3. DENIES `git clean -f`, because untracked files can't be snapshotted. Move things to ~/.Trash instead.

Best-effort parsing: it follows `;`/`&&`/`||`/`|`, a leading `cd <dir>`, `-C` (cumulative), `--git-dir`,
`--work-tree`, `-c k=v`, env-assignment prefixes and `env`/`command` wrappers. It doesn't look inside
`bash -c "..."`, `xargs git ...` or `$(...)`. Anything it can't resolve is allowed.
"""
import json
import os
import re
import shlex
import subprocess
import sys
import time

KEEP_DAYS = 14
OPS = {";", "&&", "||", "|", "&", "(", ")", ";;", "|&"}


def out(decision=None, reason=None, message=None):
    payload = {}
    if decision:
        payload["hookSpecificOutput"] = {"hookEventName": "PreToolUse",
                                         "permissionDecision": decision,
                                         "permissionDecisionReason": reason}
    if message:
        payload["systemMessage"] = message
    if payload:
        print(json.dumps(payload))
    sys.exit(0)


def expand(p):
    home = os.path.expanduser("~")
    p = re.sub(r"^~(?=/|$)", home, p)
    return p.replace("${HOME}", home).replace("$HOME", home)


def segments(cmd):
    lex = shlex.shlex(cmd.replace("\n", " ; "), posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    seg = []
    for tok in lex:
        if tok in OPS:
            if seg:
                yield seg
            seg = []
        else:
            seg.append(tok)
    if seg:
        yield seg


def is_destructive(sub, args):
    flags = [a for a in args if a.startswith("-")]
    short = "".join(a[1:] for a in flags if not a.startswith("--"))
    if sub == "reset":
        return any(a in ("--hard", "--merge", "--keep") for a in args)
    if sub == "checkout":
        return "--" in args or "." in args or "-f" in args or "--force" in args
    if sub == "restore":
        staged_only = ("--staged" in args or "-S" in args) and not ("--worktree" in args or "-W" in args)
        return not staged_only
    if sub == "switch":
        return "--discard-changes" in args or "-f" in args or "--force" in args
    if sub == "rm":
        return "f" in short or "--force" in args
    if sub == "stash":
        verb = next((a for a in args if not a.startswith("-")), "push")
        return verb in ("push", "save", "drop", "clear")
    if sub == "worktree":
        return args[:1] == ["remove"] and ("--force" in args or "-f" in args)
    return False


def is_clean_force(sub, args):
    if sub != "clean":
        return False
    short = "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))
    dry = "n" in short or "--dry-run" in args
    return ("f" in short or "--force" in args) and not dry


def parse_git(seg, cwd):
    """Return (target_dir, git_prefix_args, explicit_repo, sub, args), or None if seg is not a git call."""
    i = 0
    while i < len(seg) and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", seg[i]) or seg[i] in ("env", "command")):
        i += 1
    if i >= len(seg) or os.path.basename(seg[i]) != "git":
        return None
    i += 1
    target, prefix, explicit = cwd, [], any(t.startswith(("GIT_DIR=", "GIT_WORK_TREE=")) for t in seg[:i])
    while i < len(seg) and seg[i].startswith("-"):
        t = seg[i]
        if t == "-C" and i + 1 < len(seg):
            target = os.path.normpath(os.path.join(target, expand(seg[i + 1])))
            i += 2
        elif t == "-c" and i + 1 < len(seg):
            i += 2
        elif t in ("--git-dir", "--work-tree") and i + 1 < len(seg):
            prefix += [t + "=" + expand(seg[i + 1])]
            explicit = True
            i += 2
        elif t.startswith(("--git-dir=", "--work-tree=")):
            k, v = t.split("=", 1)
            prefix.append(k + "=" + expand(v))
            explicit = True
            i += 1
        else:
            i += 1
    if i >= len(seg):
        return None
    return target, prefix, explicit, seg[i], seg[i + 1:]


def git(target, prefix, *args):
    return subprocess.run(["git", "-C", target, *prefix, *args], capture_output=True, text=True, timeout=4)


def stray_reason(target, prefix):
    top = git(target, prefix, "rev-parse", "--show-toplevel")
    if top.returncode != 0:
        return None  # not inside any repo: git itself will refuse
    toplevel = os.path.realpath(top.stdout.strip())
    if os.path.realpath(target) == toplevel:
        return None
    ignored = git(target, prefix, "check-ignore", "-q", ".").returncode == 0
    tracked = git(target, prefix, "ls-files").stdout.strip() != ""
    if ignored or not tracked:
        why = "is gitignored" if ignored else "holds no tracked files"
        return (f"Blocked: `{target}` has no .git of its own and {why}, so git would act on the PARENT repo "
                f"`{toplevel}`. This is how main got reset on 2026-10-13. If a worktree add failed, run "
                f"`git worktree list` first. If you do mean the parent, pass `-C {toplevel}` explicitly.")
    return None


def prune(target, prefix):
    cutoff = time.time() - KEEP_DAYS * 86400
    refs = git(target, prefix, "for-each-ref", "--format=%(refname) %(creatordate:unix)", "refs/safety/")
    for line in refs.stdout.splitlines():
        name, _, ts = line.partition(" ")
        if ts.isdigit() and int(ts) < cutoff:
            git(target, prefix, "update-ref", "-d", name)


def snapshot(target, prefix, label):
    """Return (ref or None, error or None)."""
    dirty = git(target, prefix, "status", "--porcelain", "--untracked-files=no")
    if dirty.returncode != 0:
        return None, None  # status failed (e.g. not a repo); git will report it
    if not dirty.stdout.strip():
        return None, None
    msg = f"guard-git-destructive before: {label}"[:200]
    sha = git(target, prefix, "stash", "create", msg)
    if sha.returncode != 0 or not sha.stdout.strip():
        return None, f"`git stash create` failed: {sha.stderr.strip()[:200]}"
    ref = f"refs/safety/{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
    upd = git(target, prefix, "update-ref", "-m", msg, ref, sha.stdout.strip())
    if upd.returncode != 0:
        return None, f"`git update-ref` failed: {upd.stderr.strip()[:200]}"
    prune(target, prefix)
    return ref, None


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    cmd = (data.get("tool_input") or {}).get("command") or ""
    cwd = data.get("cwd") or os.getcwd()
    if "git" not in cmd:
        sys.exit(0)
    try:
        segs = list(segments(cmd))
    except ValueError:
        sys.exit(0)  # unbalanced quotes: let the shell complain

    snaps, eff_cwd = [], cwd
    for seg in segs:
        if seg[0] == "cd" and len(seg) > 1:
            eff_cwd = os.path.normpath(os.path.join(eff_cwd, expand(seg[1])))
            continue
        parsed = parse_git(seg, eff_cwd)
        if not parsed:
            continue
        target, prefix, explicit, sub, args = parsed
        if is_clean_force(sub, args):
            out("deny", "Blocked: `git clean -f` deletes untracked files, which no snapshot can bring back. "
                        "Run `git clean -n` to see what would go, then `mv <path> ~/.Trash/`.")
        if not is_destructive(sub, args):
            continue
        if not explicit:
            reason = stray_reason(target, prefix)
            if reason:
                out("deny", reason)
        ref, err = snapshot(target, prefix, " ".join(seg))
        if err:
            out("deny", f"Blocked: could not snapshot uncommitted changes before `{' '.join(seg)}`: {err}")
        if ref:
            snaps.append(f"{ref} in {target}")

    if snaps:
        out(message="guard-git-destructive: uncommitted changes snapshotted to " + "; ".join(snaps)
                    + ". Undo with `git stash apply <ref>`.")
    sys.exit(0)


if __name__ == "__main__":
    main()
