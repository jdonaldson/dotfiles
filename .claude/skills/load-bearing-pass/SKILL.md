---
name: load-bearing-pass
description: Validate long-form prose (blog posts, reports, docs) with a claim ledger and a paragraph spine instead of re-reading the draft. Use when the user says "load-bearing pass" or "lbp", or when a number changes in a finished draft.
---

# Load-Bearing Pass

Validate long-form prose (blog posts, reports, docs) by checking a compact **skeleton**, not by re-reading the draft — re-reads burn tokens and still miss stale claims. Two invariants:

- **Grounded (vertical, ⊨)**: every quantitative/factual claim traces to a source of truth — a results file, a measured number, a prior result. Build a **claim ledger** (`claim → source → value`); hunt orphan numbers (a figure with no live source).
- **Builds (horizontal, ⊢)**: every paragraph is load-bearing on the previous — it follows from it or advances it. Build a **paragraph spine** (one line each); delete-test for filler, check line *n* connects to *n−1* for flow gaps.

When a number changes, patch the ledger and every dependent claim is visible at once — don't re-scan prose hoping to spot the stale one. Regenerate prose *from* a validated spine rather than editing in place. **Trigger: "load-bearing pass"** (or "lbp"). Origin: a stale "movie is a wall" claim survived three re-read passes on a blog draft until the user caught it.
