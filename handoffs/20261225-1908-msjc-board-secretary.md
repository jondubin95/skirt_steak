---
thread: msjc-board-secretary
status: active
created: 2026-12-25T19:08Z
pull_request: 31
supersedes: handoffs/archive/msjc-board-secretary/20261224-2110-msjc-board-secretary.md
private_detail: Sensitive/handoffs/20261225-1908-msjc-board-secretary.md
---

# MSJC board secretary

## Objective

Keep pull request 31 reviewable on `cursor/board-secretary-scaffold-128b`. The skill now scaffolds notes and named later sources. Jon merges. Do not open another pull request.

## Current State

- Tip before this checkpoint is `7d969df`. Pull request 31 is open.
- `SKILL.md` and `template-spec.md` now say the skill scaffolds notes and named later sources, allow grounded extrapolation, keep secretary edits as current text, soften notes-order, and let a one-speaker presenter line carry attribution.
- Motion, tone, and proofreading rules stayed strict. No writer, schema, or test changes.
- Local suite: 126 tests, OK. `ruff check python` passed.
- Pull request 31 CI: Guardrails branch-naming check failed because the PR body still contains the template phrases `What changed?` and `Why was this needed?`. Lint and tests were still running at this checkpoint.
- Reconcile on this checkpoint: the only `active` row was this thread, `pull_request: 30`, state `MERGED`. That head is now `done` and archived. This new head continues the thread on pull request 31.
- `gh` is unavailable in this session. Pull request numbers and states came from the GitHub API.

## Key Decisions Already Made

- The skill scaffolds notes. It is not a closed transcript.
- A later source the secretary names can support minutes text.
- Notes order is guidance. A modest reorder is allowed.
- If one person presented a section, `Presented by …` is enough attribution.
- Do not invent. Grounded extrapolation of the notes' intent is allowed.
- Hand-edited minutes win over an older draft.
- Open items stay out of pull request 31: notes titles, the unclear High Holiday seats line, and opening sections missing from Notes.

## Open Questions

- May notes titles stand when they differ from the skill's standard names?
- What does the unclear High Holiday seats line mean?
- Should D'var Torah and the accept-minutes motion stay when Notes omit them?

## Constraints and Guardrails

- Branch `cursor/board-secretary-scaffold-128b`. Pushing updates pull request 31. Do not open another pull request. Do not merge.
- This repo is public. Do not put real minutes, member names, or private document ids in git. See private detail: `Sensitive/handoffs/20261225-1908-msjc-board-secretary.md`.
- A checkpoint on this branch commits only the handoff files and pushes.
- Do not weaken writer safety, motion rules, or proofreading.

## Files / Artifacts / Sources

- `.cursor/skills/msjc-board-secretary/SKILL.md`
- `.cursor/skills/msjc-board-secretary/template-spec.md`
- Previous head: `handoffs/archive/msjc-board-secretary/20261224-2110-msjc-board-secretary.md`
- Pull request: https://github.com/jondubin95/skirt_steak/pull/31
- Private document references: see private detail.

## Next Best Actions

1. Replace the leftover template phrases in the pull request 31 body so the Guardrails check can pass. Do not merge.
2. Jon reviews pull request 31.
3. Leave the open questions above for a later pass.

## Known Risks or Failure Modes

- The Guardrails check fails while the PR body still contains those template phrases.
- Softening notes-order can hide a real order mistake if a later draft reorders without a reason.
- The one-speaker exception can drop a second speaker's name if a section was not actually one speaker.
- Older archived notes can still say `status: active`. The index is the live status. Do not edit those files to match.

## Prompt to Resume

Continue from `cursor/board-secretary-scaffold-128b` and pull request 31; Jon merges, and pushing updates that pull request. The scaffold-rule text change is in. Focus on the failed Guardrails check from leftover template phrases in the PR body, then any new review comments. Avoid merging, a new pull request, real minutes text in git, and reopening the settled December decisions. Validate with `python3 -m unittest discover -s python/msjc_board_secretary/tests -p "test_*.py"` and the pull request 31 check status.
