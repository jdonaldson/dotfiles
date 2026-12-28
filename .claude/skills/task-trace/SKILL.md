---
name: task-trace
description: Live tmux side panel listing the session's actions, plus per-pane label overrides for parallel Claude sessions. Use when the user says "show trace", "track progress" or "task trace", asks to label or name a tmux pane, or at shutdown when a trace is open.
---

# Tmux Task Trace

A live side panel showing a series of actions taken during a session.

On user request ("show trace", "track progress", "task trace", etc.):
1. **Choose a short project name** based on what we're working on (e.g., `dyf`, `api-audit`, `blog`)
2. Write to `/tmp/tasktrace_<project>.md` (keep lines <45 chars)
3. Open split **beside your OWN pane** and name it (a bare `split-window` / `select-pane -T` hits the ACTIVE pane, often another thread's; where the `guard-tmux-target.py` hook is enabled it blocks this):
   ```
   NEW=$(tmux split-window -h -l 50 -d -P -F '#{pane_id}' -t "$TMUX_PANE" "nvim -R -c 'set autoread norelativenumber nonumber noruler noshowcmd noshowmode laststatus=0 signcolumn=no | hi Normal guibg=NONE ctermbg=NONE | call timer_start(1000, {-> execute(\"checktime\")}, {\"repeat\": -1})' /tmp/tasktrace_<project>.md")
   tmux select-pane -t "$NEW" -T "trace:<project>"
   ```
   Any other split: same `-t "$TMUX_PANE"` + `select-pane -t "$NEW" -T <title>` pattern. tmux needs the sandbox off (socket).
4. Update file as actions complete; notify: `tmux display-message "Task trace updated"`

**Format**: chronological list of actions with status
```
# Project Name — Task Trace

## Actions
- [x] Ported embedding_metrics into train.py
- [x] Copied catalog_lookup.py + CSV
- [x] Refactored train.py for variants
- [x] Fixed stale BATCH_ID in .envrc
- [ ] Run multi-variant training
- [ ] Fix broken test_label_format.py

## Decisions
- vespa.toml is sole BATCH_ID source
- Config gate: [training.pretrained]

## Blocked
- (none)
```

- Multiple sessions safe: each gets a unique project name, no file collisions
- If project scope changes, pick a new name and reopen the split
- **On shutdown**: append Debrief to trace file, then close the pane: `tmux list-panes -a -F '#{pane_id} #{pane_title}' | grep "trace:<project>" | cut -d' ' -f1 | xargs -I{} tmux kill-pane -t {}`
- Traces accumulate as `/tmp/tasktrace_*.md` for periodic theme review

## Tmux Pane Labels (multi-session disambiguation)

`~/.claude/popups/update_labels.sh` computes per-pane status labels from `pane_title` + cwd. When multiple Claude sessions share a cwd basename, they all collapse to one label. Two features:

- **Path-deepening fallback**: generic titles fall back to `parent/dirbase` (so `~/Projects/foo/api` shows as `foo/api`, not bare `api`). Falls back to bare basename when parent is `$HOME` or `/`.
- **Override**: write `~/.claude/popups/labels/<pid>.override` to pin a label. Survives the Claude spinner's `pane_title` race that defeats `tmux select-pane -T`.

```bash
echo 'workstream-name' > ~/.claude/popups/labels/$(tmux display-message -p '#{pane_pid}').override
```

Cleanup loop removes `<pid>` and `<pid>.override` when the pane dies. Set early in a session when running parallel Claude panes; bare `tmux select-pane -T` won't stick.
