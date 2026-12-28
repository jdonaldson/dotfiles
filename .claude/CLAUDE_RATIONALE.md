# CLAUDE_RATIONALE.md

Rationale and context behind decisions in CLAUDE.md. Each entry links to a terse decision with the full story.

---

## 2025-01-06: File organization for retention

**Decision**: Add meta-instructions at top of CLAUDE.md about how to organize and read the file itself.

**Context**: Discussion about how Claude's attention works - "lost in the middle" phenomenon where middle of context gets less attention than beginning and end.

**Rationale**: If the file tells Claude how to read it (prioritize first section, scan headers, re-check critical rules), this compensates for uneven attention. Self-organizing instructions that make the file more effective at its own purpose.

---

## 2025-01-06: Insight Capture Pattern with decision/rationale split

**Decision**: Keep CLAUDE.md terse (decisions only), store rationale in sibling CLAUDE_RATIONALE.md files.

**Context**: Discussion about how to maintain continuity when working with Claude across sessions. The challenge: Claude starts fresh each time, so the user has to maintain context. Writing things down helps, but CLAUDE.md files were getting cluttered with explanations.

**Rationale**: Separating "what" from "why" keeps the main file scannable while preserving reasoning for when decisions need revisiting. The decision is what matters for day-to-day work; the rationale matters when questioning or updating past choices.

---

## Critical Rules - Details & Examples

### Never use `cd` in bash commands
**Rationale**: Changing directories causes confusion and makes it hard to track working directory state.

**Examples**:
- ❌ Bad: `cd exploration && quarto render file.qmd`
- ✅ Good: `quarto render /Users/jdonaldson/Projects/vespa/exploration/file.qmd`

### Prefer make/task over scripts
**Rationale**: Make targets are documented, repeatable, version-controlled, and discoverable.

**Examples**:
- ✅ Good: `make train`, `make deploy`, `make test`
- ⚠️ Acceptable: Temporary scratch scripts in `/tmp/` for exploration
- ❌ Bad: Creating scripts for training/deploying/testing instead of make targets

**Rule**: If a script is part of training, deploying, testing, building, or any repeatable workflow, it MUST be in a make/task command. Exception: Temporary exploration scripts in `/tmp/` are OK, but move to make if reused.

### Delete via Trash
**Rationale**: Allows recovery if something important was accidentally deleted.

**Command**: `mv <path> ~/.Trash/`

### Prefer polars over pandas
**Rationale**: [TBD - likely performance/memory on large datasets]

---

## 2026-04-28: Signal Pipeline Auditing pattern

**Decision**: When investigating a derived signal, do BOTH empirical decomposition AND grep for consumers. When a signal is fold-unstable, distinguish detection-broke from calibration-broke before redesigning.

**Context**: sec10quant arc applying dyf's diagnostic stack to SEC 10-Q text signals. The `composite_score` column in `prototype_signals.parquet` had Q5−Q1 spread of −2.67%/qtr across 9 walk-forward years (2017-2025). I declared "the strategy uses it directionally, so this is a bug" without ever reading sec10quant's strategy/portfolio code — that attribution was unverified. The grep for `composite_score` returned only an unrelated archive script with a different formula; I should have searched broader (`composite`, portfolio generation, trade signal logic) before claiming what the strategy *does* with it.

Separately, when 2022 was the weakest PH-cycle year (β=+0.31 vs +0.74 to +1.74 elsewhere), the H1-H5 stress test cleanly distinguished topology coverage (unchanged at 55.8%, detection intact) from cycle-direction calibration (51.7% flip rate vs 14-19% in neighbor years, calibration broken). The fixes for these two failure modes are entirely different — resolution/threshold tuning for detection failures, rolling-window or regime-conditional mapping for calibration failures. Misdiagnosing detection-broke as calibration-broke (or vice versa) sends the next experiment in the wrong direction.

**Rationale**: Code-deletion erodes signal documentation faster than column names rot, so empirical decomposition is necessary but not sufficient — strategy code is where intent lives. Signal failures cluster into two modes that share symptoms (low spread, low t-stat) but require opposite remedies. Both lessons came from concrete misses in this arc, not abstract principle.

---

## 2026-04-29: Null-design rule — preserve Y while breaking X only

**Decision**: When testing whether metric X carries information beyond mechanism Y, the noise null must preserve Y while breaking only the structure X claims to detect.

**Context**: Persistent homology layer of the dyf diagnostic stack claimed PH cycle counts measure topology in biological data. First-pass falsification used column-wise PCA shuffle as the null (preserves marginals per PC, destroys all joint structure). Found real cycle counts systematically below shuffled-noise across 18 (tissue × landmark) configs at z = −5 average. Looked devastating. But column-shuffle destroys *both* clustering and topology — and clustered data necessarily has fewer ripser cycles than isotropic spread data, regardless of within-cluster topology, so the test reduced to "is the data clustered?" (yes, trivially). The within-cluster-shuffle null (preserves cell-type clusters, breaks within-cluster joint structure) was the right test for "does PH detect topology beyond clustering?" Under that null, real ≈ shuffled in count → count claim falsified. But vertex-content entropy and pooled cell-cycle ring detection survived.

**Rationale**: The general pattern: any "does X add information beyond Y" test needs a null that's matched on Y. Otherwise the test answers "does X correlate with Y?" rather than the intended "does X add to Y?" — different question, often trivially true. This compounds with the broader auditing pattern (decompose empirically + grep for consumers + distinguish detection-vs-calibration failure modes): the null choice is upstream of all of them. A wrong null produces a wrong answer that subsequent decomposition won't catch.

---

## 2026-11-05: Extremes are a biased sample — never type a population from its top-k

**Decision**: Category counts (a typology, a defect rate, a "how often does X happen") are taken on the full population or a random sample, never on a slice selected by an extreme score. The extreme slice is for *finding* cases to inspect; the count is re-measured afterwards.

**Context**: dyf cut audit, 2026-11-04/05. A density profile across each community boundary was first scored on the top-10 kNN-contact pairs per dataset: 10 of 70 pairs read as "shoulders" (a community with no density mode of its own), 5 of them in the brain data. Over *all* contact pairs the rate was 0–4% for dyf and the same for k-means. High contact between two communities is nearly the definition of "no valley between them", so the top-10 slice had selected for the category being counted. Two days earlier the same session wrote "mutual pair = label-free slice tell" into memory from one dataset (Fashion-MNIST) and retracted it after the seven-dataset sweep gave AUC 0.22–1.00.

**Rationale**: Selection by extremity conditions on everything that co-varies with the score. Any downstream category correlated with the score is over-represented on the slice by construction, so the count answers "how often does X happen among the cases most likely to be X". This is the same error as evaluating a detector only on the examples it fired on. Same family as the null-ladder rule (2026-04-29): the fix is a matched reference — here, the unselected population. Cost of skipping it: two memory retractions in two days and a typology table that overstated the phenomenon by 3–5×.

---

## 2026-12-26: Cold reader, two-way motivated reasoning, and null/reference checks

**Decision**: Run a fresh `cold-reader` agent (`~/.claude/agents/cold-reader.md`) at every conclusion; after a retraction, look for the evidence that would un-retract it; apply the five Null and Reference Checks before trusting an effect.

**Context**: NASA spaceflight mouse data, 2026-12-16/17, written up as <https://jjd.io/posts/motivated-reasoning-of-mice-and-microgravity.html>. Five results and five endings in about 22 hours.
- *Experimental unit*: shuffling genes gave a null SD of 0.010; shuffling mice gave 0.139, against 0.138 observed. The headline result vanished (p = 0.89).
- *Reference*: "reciprocal" programs were compared with zero. Random matched gene sets on the same animals sat at +0.17 to +0.47 in most cohorts.
- *Null contrast*: two ground-control groups matched on raw proliferation (p = 0.95), yet the composition adjustment produced a highly significant gap between them. The expression-matched null could not see this because its random sets went through the same adjustment. Caveat found later: the groups differ on the adjustment covariate (+0.59, p = 0.011), so a biased adjustment and a real housing difference cannot be separated. Hence the covariate check in rule 3.
- *The telling*: the first cold read of the retraction draft found four errors, and every one made the retraction cleaner than the record (e.g. "the holdout mostly said no" when two of five predictions had passed). A later cold read of the published post still found errors.

**Rationale**: Better nulls caught the statistical errors. The errors in the telling were mostly caught by readers given the data without the reasoning, because an instance holding the reasoning tends to finish the story it was handed. Cold readers also made mistakes, so their findings are leads to verify. Enforced since 2026-12-26 for posts and manuscripts with figures by `~/.config/git/hooks/check-cold-read.py` (tests beside it); everywhere else it is still only an instruction. The gate proves a report was recorded, not that it was good or acted on.

---

## 2026-12-28: Slimming CLAUDE.md

**Decision**: Procedures with their own trigger phrase (debrief, bearing check, load-bearing pass, task trace, recap) moved to `~/.claude/skills/`. Long critical rules were cut to the rule plus its trigger. Concept Graph and the `noclobber` note were deleted.

**Context**: The file had reached 240 lines and 22 KB against its own 150-line target, and it loads into every session. The concept graph had not been rebuilt since 2026-09-05. `noclobber` has been off since 2026-10-09 (`unsetopt NO_CLOBBER` in `~/.zshrc`), so older notes saying "use `>|`" are stale.

**Rationale**: A skill costs one description line until it is needed. Rules that must be in view *before* a mistake (cold reader, two-way motivated reasoning, auditing the generator, null and reference checks) stayed in the main file, because a skill might not load in time.

**Full earlier wording of the two longest rules**:

- **Tug the last strand — ground every load-bearing number before concluding**: my self-audit reliably fires on *impossible* outputs (a residual >1, percentages summing >100%) but *fails on plausible ones* — worst when the plausible number confirms a thesis I'm building (e.g. reported `size1` as a 0.43-orthogonal facet without ever looking at its values; they were a sentinel-laden grab-bag). Fix = **grounding as a termination criterion**: a derived number isn't done until it traces to a source of truth I can't decompose (raw column *values*, a measured quantity, a definition). This has a floor (so no infinite regress) and a bar (a derived number is *not* a source of truth, so "stop here" is illegal while the strand is slack). Every added element — facet, column, metric, code — must **resist when pulled** (ablation / look at raw values / find the case that would make it lie); if nothing load-bearing resists, cut it or demote to a legacy marker. Self-detectable tell: **"am I citing a number, or the number's source?"** — if the number, I haven't hit bottom. **Syntactic trigger for *when* to check: "because X, therefore Y"** — the moment a claim becomes a premise, X took weight; draw ONE backward edge to X's immediate support and check it's grounded, regardless of how solid X feels (build the dependency graph lazily/by-leverage, not up front; stop at ground, don't recurse the tree). Gate the intersection of **high-betweenness × ungrounded**, not every concept.

- **Filenames are metadata — encode information in them.** A name should say what the file holds and which run produced it *without opening it*. (a) A document with a `title:` → basename is the kebab-case slug of the title: `cloud-cost-where-the-money-is.qmd`, never `report.qmd`. (b) Per-run output → carry a discriminator (date, run id) so two runs can't be confused. (c) Scratch files → say what they hold, not `tmp1.json`. **Never use as a whole basename**: `report`, `output`, `data`, `final`, `draft`, `notes`, `results`, `summary`, `analysis`, `untitled`, `copy`, `new`, `v2`. **Carve-out**: where a tool *actually* fixes the name (`Makefile`, `__init__.py`, `SKILL.md`, `CLAUDE.md`, `README`), the *directory* carries the information instead. ⚠️ `index.qmd` counts **only when a `_quarto.yml` exists at or above it** — a bare `index.qmd` with no project file renders standalone, so `index` buys nothing and is just a content-free name (this exempted two real runbooks until 2026-09-03). If a folder is meant to be a site, add the `_quarto.yml` and the exemption becomes true. ⚠️ This does NOT contradict "never embed metadata in display names" (a data-quality rule in some project CLAUDE.md files) — that governs **data columns**, where one fact per column is the goal; a filename is an addressing/provenance layer a human reads at a glance. Enforced by `~/.config/git/hooks/pre-commit` → `check-doc-filenames.py`.

---

## Debrief Pattern - Examples

```
# Command response format:
Surprised: .bin files corrupted, .vec worked perfectly
Not surprised: 113K samples trained well with pretrained vectors
Next: Monitor completes, evaluate model predictions

# Tmux title format:
UOM: 86K products | Surprised: CA→CS 4.1M | Not: Variance common | Next: Report
```

