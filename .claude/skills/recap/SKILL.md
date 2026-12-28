---
name: recap
description: Short project status summary from git history and file times. Use when the user says "recap", "what's the status" or "catch me up", or proactively when the project's last commit is more than 7 days old.
---

# Project Recap

**Triggers**: "recap", "what's the status", "catch me up", or proactively if last commit >7 days old.

1. Check: `git log --oneline -15`, `git diff --stat main...HEAD`, file mod times
2. Summarize: recent changes, current state, key context, open threads

Keep it brief: 5-10 bullets max.
