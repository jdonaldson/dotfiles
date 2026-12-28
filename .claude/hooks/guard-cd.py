#!/usr/bin/env python3
"""Block `cd` / `pushd` in Bash tool commands.

The harness carries a `cd` into the next Bash call only when it succeeds AND lands
inside the session's working directories; otherwise the shell snaps back. Claude
loses track of which happened and runs later commands with relative paths against
the wrong directory -- silently. Rule (~/.claude/CLAUDE.md): NEVER use cd, use
absolute paths. This hook makes the rule mechanical.

Detection: shlex-tokenize the command and deny when `cd`/`pushd` appears in
command position (start, after an operator like && || ; | & ( ), after a shell
keyword like `then`/`do`, or after `builtin`/`command`). Quoted text such as
`echo "cd foo"` or `git commit -m "cd fix"` is a single token and does not match.
Subshell `(cd x && ...)` is denied too: simpler rule, and absolute paths always work.
"""
import json
import re
import shlex
import sys

CD_WORDS = {"cd", "pushd", "popd"}
OPERATORS = {"&&", "||", ";", "|", "&", "(", ")", ";;", "|&", "{", "}", "!"}
KEYWORDS = {"then", "do", "else", "elif", "if", "while", "until", "time", "builtin", "command", "exec"}

REASON = (
    "Blocked: `cd`/`pushd` in a Bash command. The cwd persists across calls only "
    "when it lands inside the working directories, so later relative paths silently "
    "resolve against the wrong directory. Use absolute paths instead, or a tool's "
    "own directory flag: `git -C <dir>`, `make -C <dir>`, `uv --directory <dir>`, "
    "`npm --prefix <dir>`, `cargo --manifest-path <dir>/Cargo.toml`, `pytest <abs path>`."
)


def tokens(cmd):
    # Newlines separate commands; turn them into ';' so the lexer sees a boundary.
    lex = shlex.shlex(cmd.replace("\n", " ; "), posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = "#"
    return list(lex)


def has_cd(cmd):
    try:
        toks = tokens(cmd)
    except ValueError:  # unbalanced quotes etc. -> conservative regex fallback
        return bool(re.search(r"(^|[;&|(\n]|\bthen|\bdo)\s*(cd|pushd|popd)(\s|$)", cmd))
    prev_is_boundary = True
    for tok in toks:
        if tok in CD_WORDS and prev_is_boundary:
            return True
        # punctuation_chars may glue operators together, e.g. ';(' -> treat any
        # all-punctuation token as a boundary.
        prev_is_boundary = (
            tok in OPERATORS
            or tok in KEYWORDS
            or bool(re.fullmatch(r"[;&|()!{}]+", tok))
        )
    return False


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    cmd = (data.get("tool_input") or {}).get("command")
    if not isinstance(cmd, str) or not cmd:
        return 0
    if has_cd(cmd):
        json.dump(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": REASON,
                }
            },
            sys.stdout,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
