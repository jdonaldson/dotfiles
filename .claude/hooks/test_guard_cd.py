"""Tests for guard-cd.py. Run: python3 ~/.claude/hooks/test_guard_cd.py"""
import json
import os
import subprocess
import sys

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard-cd.py")

DENY = [
    "cd /Users/x/Projects/dyf && make test",
    "cd dyf",
    "cd",
    "pushd /tmp; ls; popd",
    "ls && cd foo",
    "ls || cd foo",
    "ls; cd foo",
    "ls;cd foo",
    "ls&&cd foo",
    "(cd foo && make)",
    "true | cd foo",
    "echo hi\ncd foo\nls",
    "if cd foo; then ls; fi",
    "for d in a b; do cd $d; done",
    "builtin cd foo",
    "command cd foo",
    "{ cd foo; ls; }",
    "ls & cd foo",
    "echo 'unbalanced && cd foo",
]

ALLOW = [
    "ls /Users/x/Projects/dyf",
    "git -C /Users/x/Projects/dyf status",
    "make -C /Users/x/Projects/dyf test",
    'echo "cd foo"',
    "echo 'cd foo && bar'",
    'git commit -m "fix: cd into dir"',
    "abcd foo",
    "cdk deploy",
    "ls cd",
    "grep -n cd file.txt",
    "echo hi # then cd later",
    "rg 'cd /tmp' ~/.claude",
    "python3 -c 'import os; os.chdir(\"/tmp\")'",
    "",
]


def decision(cmd):
    out = subprocess.run(
        [sys.executable, HOOK],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}),
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out.strip() else "allow"


def main():
    fails = []
    for cmd in DENY:
        if decision(cmd) != "deny":
            fails.append(("should deny", cmd))
    for cmd in ALLOW:
        if decision(cmd) != "allow":
            fails.append(("should allow", cmd))
    for why, cmd in fails:
        print(f"FAIL {why}: {cmd!r}")
    print(f"{len(DENY) + len(ALLOW) - len(fails)}/{len(DENY) + len(ALLOW)} passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
