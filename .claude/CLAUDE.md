⚠️ **Public file** — tracked in a public dotfiles repo. Nothing here may name an employer, client, colleague, internal system or private project. Work-specific → `~/Projects/work/CLAUDE.md`; personal/private → `~/Projects/CLAUDE.md`. Never put secrets in any CLAUDE.md.

---

## 🧠 Editing This File

- Critical behavioral rules go first, workflows in the middle, reference last. Place by priority, not chronology.
- One rule per bullet, terse; the story behind it goes in CLAUDE_RATIONALE.md.
- A procedure with its own trigger phrase belongs in a skill (`~/.claude/skills/`), not here.
- **Target: under ~150 lines and ~12 KB.** Over that, consolidate, move or delete.

---

## Critical Rules

- **Rules over suggestions**: When asked to permanently change behavior, enforce it with a mechanical check (pre-commit hook, linter, CI rule) rather than just a CLAUDE.md note. Instructions I can ignore aren't reliable guardrails.
- **Audit the generator, not the symptom**: an observed defect implicates the whole class produced by the same process P (shared assumption, batch, source, tool). On any error — mine or yours catching mine — name P, sweep all of S(P), then patch. Don't fix one item and move on. **Trigger: `frpr`** — re-derive the recent batch of my claims from first principles, prior reasoning suspended; report what survives.
- **Tug the last strand — ground every load-bearing number before concluding.** My self-audit catches *impossible* numbers but misses *plausible* ones, worst when they confirm a thesis I'm building. A derived number isn't done until it traces to something I can't decompose: raw column *values*, a measured quantity, a definition. Tell: **am I citing a number, or the number's source?** Trigger: **"because X, therefore Y"** — when a claim becomes a premise, check X's immediate support however solid it feels (one step back, highest-leverage claims first; don't recurse the tree). Every added facet, column, metric or code path must **resist when pulled** (ablate it, look at raw values, find the case that would make it lie); otherwise cut it. See CLAUDE_RATIONALE.md 2026-12-28.
- **Extremes are a biased sample — never type a population from its top-k.** Selecting by an extreme selects *for* whatever co-varies with it, so category counts on that slice don't transfer. Use the extreme slice to *find* cases, then count on the full population or a random sample. One dataset's pattern is a hypothesis: sweep before it enters memory. See CLAUDE_RATIONALE.md 2026-11-05.
- **Cold reader at every conclusion.** Before a finding, verdict, retraction or recommendation is written down or acted on, run the `cold-reader` agent (always fresh, never `fork`): give it the artifact and the data/log paths, withhold my conclusion, hypothesis and doubts. Verify each of its findings against the source before accepting it; it is sometimes wrong. If I skip it, say so and why. Not for small in-flight inferences, lookups or mechanical edits. Posts and manuscripts with figures are gated by the global pre-commit hook (`~/.config/git/hooks/check-cold-read.py`): record the report *before* fixing the document. Never use the skip myself without asking.
- **My errors follow the story I'm holding, in either direction.** Defending a finding, they flatter the finding; after a retraction, they flatter the retraction. When I retract, list the evidence that would *un*-retract it and check it got reported. A tidy ending is a cue to reopen the source, not to stop. Statistical tests: see "Null and Reference Checks". See CLAUDE_RATIONALE.md 2026-12-26.
- **Render rich markdown via Quarto for viewing** (macOS; skip on headless hosts): for markdown with mermaid, LaTeX or complex tables, including memory files, copy it to `$TMPDIR`, swap the frontmatter for `format: html, embed-resources: true, toc: true`, run `quarto render foo.qmd --to html`, then `open foo.html`. Plain `open foo.md` shows raw source.
- **Filenames are metadata — encode information in them.** Titled document → kebab-case slug of its title. Per-run output → carry a date or run id. Scratch file → say what it holds. Never a content-free basename (`report`, `output`, `data`, `final`, `notes`, `results`, `v2`…). Where a tool fixes the name (`README`, `SKILL.md`, `Makefile`), the directory carries the information; `index.qmd` only counts with a `_quarto.yml` at or above it. This is about files, not data columns. Titled documents are enforced by the pre-commit hook `check-doc-filenames.py`. See CLAUDE_RATIONALE.md 2026-12-28.
- No "created by claude" in commit messages — **except** under `~/Projects/work/`, which sets its own trailer policy in `~/Projects/work/CLAUDE.md`; the global hook has a carve-out for that path.
- Prefer polars over pandas
- **Prefer `mlr` (Miller) over `awk` for CSV**: awk misreads quoted fields containing commas or newlines, silently. `mlr --csv filter '$id != "1"' f.csv`; also `join`, `cat`, and CSV ↔ TSV ↔ JSON.
- **NEVER use `cd`** — use absolute paths or a tool's directory flag (`git -C`, `make -C`)
- **Prefer make/task over scripts** (temp scripts OK in `$TMPDIR`, never bare `/tmp/`)
- **Never put `!` (esp. `!=`) in a Bash heredoc**: the Bash tool escapes it to `\!`, even with a quoted delimiter, and corrupts the script. Create the file with the Write tool, then run it. Enforced by `guard-heredoc.sh`.
- Background tasks: ring tmux bell (`tput bel`) on complete
- Delete via Trash: `mv <path> ~/.Trash/` (not `rm -rf`); on Linux hosts with no Trash, move to a `/tmp` holding dir or confirm before `rm`
- **Never move/delete working directory** - breaks session
- **Commit raw assets before transforming** — commit clean images/files before applying labels, resizing, etc. so originals are recoverable from git history
- **Dotfiles**: bare repo at `~/.dotfiles`, work tree `$HOME`. Use `git --git-dir=~/.dotfiles --work-tree=~ <cmd> -- <path>`

## Git Rebase Conflict Resolution

When resolving merge conflicts during a rebase, **understand both changesets holistically before touching any conflict**:
1. Read both complete file versions (`git show base:file` and `git show branch:file`)
2. Understand the semantic intent of each side's changes as a whole
3. Design the merged result — anticipate signature changes, duplicate definitions, downstream effects
4. Resolve all conflicts in one coherent pass

Never resolve conflicts piecemeal — that leads to discovering problems after the fact (duplicate functions, arity mismatches, etc.).

## Commit Chunking

When committing accumulated changes that span multiple features or sessions:
1. **Map the dependency DAG** — identify which changes depend on which (e.g., new module → exports in `__init__.py` → CLI flags that use it)
2. **Commit in topological order** — dependencies before dependents, so every commit builds/imports cleanly
3. **One topic per commit** — infrastructure, then features, then data; not by session or by file
4. If files have interleaved changes from multiple topics, commit the foundational layer first

## Signal Pipeline Auditing

When investigating an existing signal/feature column whose generating code may be unavailable:
1. **Decompose empirically** — correlate against its inputs and the target outcome
2. **Grep for consumers** — read how downstream code uses it; column name + decomposition can mislead about intent

Both steps required; either alone produces unverified claims about the pipeline.

When a signal shows fold-by-fold instability, distinguish **detection broke** (structure/coverage degraded → tune resolution/threshold) from **calibration broke** (input→output mapping flipped → rolling window or regime-conditional mapping). Different lever for each — misattribution wastes the next iteration.

When testing whether metric X carries information beyond mechanism Y, the noise null must **preserve Y while breaking only the structure X claims to detect**. A null that destroys both makes the test trivially significant in either direction. Example: testing whether persistent homology cycle counts measure "topology" — a column-shuffle null destroys clustering AND topology, so any clustered-vs-shuffled comparison just measures clustering. The right null preserves clustering (e.g., within-cluster shuffle) and tests only the residual claim.

### Null and Reference Checks

Before trusting any effect:
1. **Permute the experimental unit.** Shuffle what was randomized or sampled (animals, users, documents), never the features: correlated features make a feature shuffle far too narrow.
2. **Measure the reference.** "Compared to zero" is a claim about the measurement process. Get the floor from random matched sets on the same samples.
3. **Run a null *contrast*, not just a null feature set.** Put two groups that should not differ through the whole pipeline. A matched-set null inherits any artifact the pipeline adds. Check those groups match on the adjustment covariates too, or a real difference looks like an artifact.
4. **Robustness is not validity.** Leave-one-out and similar checks show the instrument repeats itself, not that it is right.
5. **Kill criteria written after seeing the effect are not pre-registration.** Say which came first.

## Skills With Trigger Phrases

"debrief" (also run it at major phase completion) · "bearing check" · "load-bearing pass" / "lbp" · "show trace" / "task trace" · "recap" / "catch me up"

## Three-Layer Documentation

Maintain three layers of project context. Each serves a different audience (scope):

1. **Ecosystem map** (`~/Projects/CLAUDE.md`) — cross-project dependency graph. Update when projects are created, archived, or change relationships.
2. **Project CLAUDE.md** — architecture, current frontier, known issues. Update when capabilities land or priorities shift. Cross-reference upstream/downstream.
3. **Memory files** — experimental history, findings, gotchas. Update during/after sessions. Mark ephemeral artifacts (tmp scripts) as historical.

When any layer changes, check if the others need updating too.

## 🔄 Session Continuity

Per-thread resume files at `<project>/.resume/<thread>.md`, gitignored, never committed. Thread = short work-area identifier ("search-index", "blog-draft"). Declare it on start; ask if unclear.

- **Start**: list `<project>/.resume/`, read your thread's file, acknowledge it. **Never delete on read** (a crash would lose the thread): update it in place, and collapse or remove it only when the task is complete. Convert legacy `RESUME CONTEXT - DELETE AFTER READING` blocks the same way.
- **End** ("shutdown", "update resume context"): promote durable content to memory FIRST, then write the file from `~/.claude/resume_template.md`. Over ~500 lines means something belonged in memory. Orphans older than 2 weeks: promote what's useful, then trash.
- **Parallel sessions**: write only to your own thread's file, never another session's.
- **First time in a project**: create `.resume/` and add it to `.gitignore`.

---

## 💡 Insight Capture

When significant insights emerge:
1. Offer to save: "Worth saving?"
2. **CLAUDE.md** → terse conclusion; **CLAUDE_RATIONALE.md** → full context, dated
3. Root level = cross-project; project level = domain-specific

**Triggers**: "save this insight", "add this to CLAUDE.md" — or proactively suggest.

**Skip**: Task status (use Resume Context), temporary details, sensitive info.

---

## 🪪 Accounts & Handles

- **Hugging Face**: user `jdonaldson`. Spaces/models → `huggingface.co/{spaces,}/jdonaldson/<name>`. Needs a **write**-scoped token for repo/space creation (`hf auth login`).
- **GitHub**: `jdonaldson`.
