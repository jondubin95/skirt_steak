---
thread: msjc-board-secretary
status: active
created: 2026-12-24T21:10Z
pull_request: 30
supersedes: handoffs/archive/msjc-board-secretary/20261224-2057-msjc-board-secretary.md
private_detail: null
---

# MSJC board secretary

## Objective

Keep pull request 30 reviewable on `cursor/board-secretary-draft-check-ecce`. The latest pass hardened writer safety, format and draft verification, and skill wording. Jon merges. Do not open another pull request.

## Current State

- Tip is `711c243`. Pull request 30 is open.
- Minutes JSON and replacement phrases refuse embedded paragraph breaks. Writes and replacements refuse the Notes tab. Later write passes revalidate the document title and the pinned output tab id.
- Replacement counts table text, refuses unsupported structures, and succeeds only when `occurrencesChanged` is 1.
- Revision export treats a Requests download HTTP error as a per-revision failure.
- Draft warnings name a skeleton marker without echoing the field. An absent attendee credited after a filler word is warned as marked not in attendance. The hard refusal still uses `_speaking_credit` unchanged.
- Format check covers date size and family, the attendance category prefix through the colon, list membership on motions and `None.`, a missing heading bullet, and an exact unique output tab.
- The writer inserts composed text without the final newline so a retained Docs terminal newline finishes the last paragraph.
- Monthly setup is documented as a separate in-place skeleton path. Completed-minutes validation was not weakened.
- Local suite: 126 tests, OK. `ruff check python` passed with ruff 0.17.2. No live Google Doc was read or written.
- Reconcile on this checkpoint: the only `active` row was this thread, `pull_request: 30`, state `OPEN`. It stays active.

## Key Decisions Already Made

- Draft-check findings stay warnings. Format findings report and do not undo a write.
- `schema._speaking_credit` stays unchanged, because the hard absent-speaker refusal uses it.
- Duplicate tab titles refuse. A nested unique `Minutes` tab is still the tab both writer and checker read.
- Blank monthly setup edits the Minutes tab in place. The guarded writer remains the only completed-minutes write path.
- The format check still does not cover italic, underline, motion bold, or motion font family.

## Constraints and Guardrails

- Branch `cursor/board-secretary-draft-check-ecce`. Pushing updates pull request 30. Do not open another pull request. Do not merge.
- This repo is public. Use only invented names and content. Do not put real minutes, member names, or private document ids in git.
- A checkpoint on this branch commits only the handoff files and pushes.
- Do not weaken the writer's existing safety guards. The format check reads only the named output tab.

## Files / Artifacts / Sources

- `.cursor/skills/msjc-board-secretary/SKILL.md`
- `python/msjc_board_secretary/write_tab.py`
- `python/msjc_board_secretary/format_check.py`
- `python/msjc_board_secretary/draft_check.py`
- `python/msjc_board_secretary/schema.py`
- Previous head: `handoffs/archive/msjc-board-secretary/20261224-2057-msjc-board-secretary.md`
- Pull request: https://github.com/jondubin95/skirt_steak/pull/30

## Next Best Actions

1. Jon reviews and merges pull request 30. Do not merge from an agent session.
2. The next checkpoint or pickup reconciles `pull_request: 30`. When that pull request is merged, this thread becomes `done` and this head moves under `handoffs/archive/msjc-board-secretary/`.
3. After a live write, read the format-check output. Confirm the last paragraph is not followed by an extra blank.

## Known Risks or Failure Modes

- The omitted final newline is based on a Docs terminal-newline model, not a live write.
- The hard absent-speaker refusal can still miss a name after a capitalized filler word such as `Yesterday`.
- A successful write can still report glyph bold as could-not-check if Docs omits that style.
- `monthly-setup.md` still edits the skeleton in place, so a copied plain `HEADING_3` can remain until someone checks formatting.
- Older archived notes can still say `status: active`. The index is the live status. Do not edit those files to match.

## Prompt to Resume

Continue from `cursor/board-secretary-draft-check-ecce` at `711c243` and pull request 30; Jon merges, and pushing updates that pull request. The writer-safety and verification pass is in. Focus on new review comments or a live-write check of the terminal newline. Avoid merging, a new pull request, real minutes text, loosening `_speaking_credit`, and editing a handoff after it moves to `archive/`. Validate with `python3 -m unittest discover -s python/msjc_board_secretary/tests -p "test_*.py"` and `gh pr view 30 --json state`.
