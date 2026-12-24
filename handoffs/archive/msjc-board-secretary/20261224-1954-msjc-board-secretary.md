---
thread: msjc-board-secretary
status: active
created: 2026-12-24T19:54Z
pull_request: 30
supersedes: handoffs/archive/msjc-board-secretary/20261126-1549-msjc-board-secretary.md
private_detail: null
---

# MSJC board secretary

## Objective

Keep pull request 30 reviewable on `cursor/board-secretary-draft-check-ecce`. The draft warnings and the minutes format check are in. Jon merges. Do not open another pull request.

## Current State

- Tip is `8f04587`. Pull request 30 is open. Both Guardrails jobs passed on that commit.
- The skill now asks for neutral discussion, a picky reread, and a formatting check after a find-and-replace. `draft_check.py` reports leftover skeleton text, motions with no recorded outcome, unlisted multi-word speakers, and a short slang list. Those findings are warnings and never block a write.
- `format_spec.py` is shared by the writer and `format_check.py`. Heading text is 13pt, not bold, `#434343`, with space above 0, space below 0, and a 30pt right indent. After every successful write or replace, the script re-reads the output tab and prints the format check. `--check-format` is the standalone read-only run.
- Local suite: 133 tests, OK. `ruff check python` passed. No live Google Doc was read or written in this session.
- Reconcile on this checkpoint: the previous head named pull request 28, which is merged, so that head is `done` and archived. It was about 28 days old. This thread stays `active` because pull request 30 is open.

## Key Decisions Already Made

- Accepted minutes win over the old bold-black heading rule. The Docs API copies heading text style onto the list glyph and has no separate glyph-style request, so the writer cannot keep the glyph bold on its own.
- Format findings report and do not undo a write. A failed re-read prints `format was not verified`.
- Draft-check findings stay warnings. First-draft blanks, unclear motion outcomes, imprecise name detection, and slang that can be legitimate must not block a write.
- A plain `HEADING_3` copy is caught by resolving omitted values from the named style. Drive copy, monthly setup, and hand edits can still leave that named style in place.

## Constraints and Guardrails

- Branch `cursor/board-secretary-draft-check-ecce`. Pushing updates pull request 30. Do not open another pull request. Do not merge.
- This repo is public. Use only invented names and content. Do not put real minutes, member names, or private document ids in git.
- A checkpoint on this branch commits only the handoff files and pushes.
- Do not weaken the writer's existing safety guards. The format check reads only the named output tab.

## Files / Artifacts / Sources

- `.cursor/skills/msjc-board-secretary/SKILL.md`
- `.cursor/skills/msjc-board-secretary/template-spec.md`
- `python/msjc_board_secretary/draft_check.py`
- `python/msjc_board_secretary/format_spec.py`
- `python/msjc_board_secretary/format_check.py`
- `python/msjc_board_secretary/builder.py`
- `python/msjc_board_secretary/write_tab.py`
- Previous head: `handoffs/archive/msjc-board-secretary/20261126-1549-msjc-board-secretary.md`
- Pull request: https://github.com/jondubin95/skirt_steak/pull/30

## Next Best Actions

1. Jon reviews and merges pull request 30. Do not merge from an agent session.
2. The next checkpoint or pickup reconciles `pull_request: 30`. When that pull request is merged, this thread becomes `done` and this head moves under `handoffs/archive/msjc-board-secretary/`.
3. After a live write, read the format-check output. A glyph-bold departure can appear because the API ties glyph style to heading text.

## Known Risks or Failure Modes

- A successful write can still report glyph bold as not bold if Docs clears the glyph when heading text is set not bold.
- `monthly-setup.md` and Drive copy can leave plain `HEADING_3` until the format check runs.
- `--check-format` after a hand edit, and again before calling a draft ready, depends on the skill instruction. The post-write check does not.
- `disc_requests` still sends `BULLET_DISC_CIRCLE_SQUARE`.
- Older archived notes can still say `status: active`. The index is the live status. Do not edit those files to match.

## Prompt to Resume

Continue from `cursor/board-secretary-draft-check-ecce` at `8f04587` and pull request 30; Jon merges, and pushing updates that pull request. Draft warnings and the post-write format check are in, and Guardrails passed on `8f04587`. Focus on new review comments. Avoid merging, a new pull request, real minutes text, and editing a handoff after it moves to `archive/`. Validate with `python3 -m unittest discover -s python/msjc_board_secretary/tests -p "test_*.py"` and `gh pr view 30 --json state`.
