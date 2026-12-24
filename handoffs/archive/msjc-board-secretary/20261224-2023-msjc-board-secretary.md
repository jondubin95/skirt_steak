---
thread: msjc-board-secretary
status: active
created: 2026-12-24T20:23Z
pull_request: 30
supersedes: handoffs/archive/msjc-board-secretary/20261224-1954-msjc-board-secretary.md
private_detail: null
---

# MSJC board secretary

## Objective

Keep pull request 30 reviewable on `cursor/board-secretary-draft-check-ecce`. The review fixes for the draft warnings and the minutes format check are in. Jon merges. Do not open another pull request.

## Current State

- Tip is `b618a83`. Pull request 30 is open. Both Guardrails jobs passed on that commit.
- A PT dimension with no magnitude is treated as 0. A body blank is reported as an unexpected blank, not as a missing `HEADING_3`. Unlisted-speaker warnings stop at a sentence period, strip titles and filler words, and skip committee or board names. An unlisted person still warns.
- The writer and the format checker share one depth-first tab lookup in `builder.py`. Standalone `--check-format` exits nonzero when the format was not verified. After a successful write, a failed re-read still exits 0.
- Local suite: 139 tests, OK. `ruff check python` passed. No live Google Doc was read or written in this session.
- Reconcile on this checkpoint: the only `active` row was this thread, `pull_request: 30`, state `OPEN`. It stays active. The previous head was about half an hour old.

## Key Decisions Already Made

- Draft-check findings stay warnings. Format findings report and do not undo a write.
- `schema._speaking_credit` stays unchanged, because the hard absent-speaker refusal uses it.
- The format check does not cover italic, underline, or motion bold. The skill says the agent checks those itself.
- Writer and checker use the same depth-first tab lookup, so a nested `Minutes` tab is the tab both of them read.

## Constraints and Guardrails

- Branch `cursor/board-secretary-draft-check-ecce`. Pushing updates pull request 30. Do not open another pull request. Do not merge.
- This repo is public. Use only invented names and content. Do not put real minutes, member names, or private document ids in git.
- A checkpoint on this branch commits only the handoff files and pushes.
- Do not weaken the writer's existing safety guards. The format check reads only the named output tab.

## Files / Artifacts / Sources

- `.cursor/skills/msjc-board-secretary/SKILL.md`
- `python/msjc_board_secretary/draft_check.py`
- `python/msjc_board_secretary/format_check.py`
- `python/msjc_board_secretary/builder.py`
- `python/msjc_board_secretary/write_tab.py`
- `python/msjc_board_secretary/schema.py`
- Previous head: `handoffs/archive/msjc-board-secretary/20261224-1954-msjc-board-secretary.md`
- Pull request: https://github.com/jondubin95/skirt_steak/pull/30

## Next Best Actions

1. Jon reviews and merges pull request 30. Do not merge from an agent session.
2. The next checkpoint or pickup reconciles `pull_request: 30`. When that pull request is merged, this thread becomes `done` and this head moves under `handoffs/archive/msjc-board-secretary/`.
3. After a live write, read the format-check output. A glyph-bold departure can appear because the API ties glyph style to heading text.

## Known Risks or Failure Modes

- A successful write can still report glyph bold as not bold if Docs clears the glyph when heading text is set not bold.
- The hard absent-speaker refusal can still miss a name after a capitalized filler word such as `Yesterday`, because `_speaking_credit` was left unchanged. The draft warning still flags that unlisted speaker.
- `monthly-setup.md` and Drive copy can leave plain `HEADING_3` until the format check runs.
- `disc_requests` still sends `BULLET_DISC_CIRCLE_SQUARE`.
- Older archived notes can still say `status: active`. The index is the live status. Do not edit those files to match.

## Prompt to Resume

Continue from `cursor/board-secretary-draft-check-ecce` at `b618a83` and pull request 30; Jon merges, and pushing updates that pull request. The review fixes are in, and Guardrails passed on `b618a83`. Focus on new review comments. Avoid merging, a new pull request, real minutes text, loosening `_speaking_credit`, and editing a handoff after it moves to `archive/`. Validate with `python3 -m unittest discover -s python/msjc_board_secretary/tests -p "test_*.py"` and `gh pr view 30 --json state`.
