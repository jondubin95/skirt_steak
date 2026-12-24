---
thread: msjc-board-secretary
status: active
created: 2026-12-24T20:39Z
pull_request: 30
supersedes: handoffs/archive/msjc-board-secretary/20261224-2023-msjc-board-secretary.md
private_detail: null
---

# MSJC board secretary

## Objective

Keep pull request 30 reviewable on `cursor/board-secretary-draft-check-ecce`. The later review fixes for blank runs, speaker matching, duplicate findings, font family, and format-check labels are in. Jon merges. Do not open another pull request.

## Current State

- Tip is `66702ab`. Pull request 30 is open. Both Guardrails jobs passed on that commit.
- Each maximal blank run is checked once from its neighboring paragraphs. The next heading owns a run in front of it. Findings use the measured run length. A trailing blank after body content has started is reported.
- Listed speakers match attendance aliases, including a listed name with a leading dotted title removed. A candidate is listed when a multi-token suffix matches an alias. Federation, Community Center, Hebrew School, and Men's Club are skipped. `Casey Nguyen, Jr.` is detected. `schema._speaking_credit` is unchanged.
- Size, bold, color, and could-not-check results are emitted once per paragraph and rule. Heading, attendance, presenter, and body runs are checked for Arial. Format findings name the paragraph number and kind, and they do not echo minutes text.
- Local suite: 145 tests, OK. `ruff check python` passed with ruff 0.17.2. No live Google Doc was read or written in this session.
- Reconcile on this checkpoint: the only `active` row was this thread, `pull_request: 30`, state `OPEN`. It stays active. The previous head was about sixteen minutes old.

## Key Decisions Already Made

- Draft-check findings stay warnings. Format findings report and do not undo a write.
- `schema._speaking_credit` stays unchanged, because the hard absent-speaker refusal uses it.
- Blank-run ownership is explicit: one blank before a heading, none after a heading or presenter except that structural blank, and none before body, presenter, or motion content.
- Speaker matching uses aliases and suffixes instead of a longer filler-word list.
- The format check now covers Arial. It still does not cover italic, underline, motion bold, or motion font family.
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
- `python/msjc_board_secretary/format_spec.py`
- `python/msjc_board_secretary/builder.py`
- `python/msjc_board_secretary/write_tab.py`
- `python/msjc_board_secretary/schema.py`
- Previous head: `handoffs/archive/msjc-board-secretary/20261224-2023-msjc-board-secretary.md`
- Pull request: https://github.com/jondubin95/skirt_steak/pull/30

## Next Best Actions

1. Jon reviews and merges pull request 30. Do not merge from an agent session.
2. The next checkpoint or pickup reconciles `pull_request: 30`. When that pull request is merged, this thread becomes `done` and this head moves under `handoffs/archive/msjc-board-secretary/`.
3. After a live write, read the format-check output. A glyph-bold departure can appear because the API ties glyph style to heading text.

## Known Risks or Failure Modes

- A successful write can still report glyph bold as not bold if Docs clears the glyph when heading text is set not bold.
- The hard absent-speaker refusal can still miss a name after a capitalized filler word such as `Yesterday`, because `_speaking_credit` was left unchanged. The draft warning still flags that unlisted speaker.
- An unlisted speaker after an unknown leading adverb can still be reported with that adverb attached.
- Motion font family is still unchecked, matching the earlier motion size gap.
- `monthly-setup.md` and Drive copy can leave plain `HEADING_3` until the format check runs.
- `disc_requests` still sends `BULLET_DISC_CIRCLE_SQUARE`.
- Older archived notes can still say `status: active`. The index is the live status. Do not edit those files to match.

## Prompt to Resume

Continue from `cursor/board-secretary-draft-check-ecce` at `66702ab` and pull request 30; Jon merges, and pushing updates that pull request. The later review fixes are in, and Guardrails passed on `66702ab`. Focus on new review comments. Avoid merging, a new pull request, real minutes text, loosening `_speaking_credit`, and editing a handoff after it moves to `archive/`. Validate with `python3 -m unittest discover -s python/msjc_board_secretary/tests -p "test_*.py"` and `gh pr view 30 --json state`.
