# Checkpoint: post-December board-secretary round

Public repo. This note uses only fictional examples. No minutes text, member names, or private document ids.

## Implemented

- Phase 0: one home per rule, `ED Report` / `Committee Reports`, monthly-setup Steps 11–12, plain-English cleanup. Schema CLI error strings unchanged. `sample_minutes.json` and `Sensitive/` untouched.
- Item B: full rewrite/transfer refuses pending suggestions or open comments, and refuses when comments cannot be listed. `review-round.md` plus `--accept-suggestions` / `--reject-suggestions` / `--preview-accepted-suggestions`.
- Item F: findings use `section N paragraph M (kind)` and never quote minutes text.
- Item D: lettered sub-heading and executive-session spacing documented; one trailing Docs blank ignored; bullet-nesting check added.
- Item A: live-tab proofread helper used by `--check-format` and draft JSON warnings.
- Item G: third person, no joke-as-proposal, attribution changes wait for Jon.
- Item E: writer still styles heading text only. Spike disproved mark-only bold prefixes. The checker no longer treats a bold paragraph mark as a bold prefix.
- Item H: `--input-tab` optional for saved-JSON writes; Notes and Executive Session tabs still refused as output; monthly setup recreates a missing Notes tab.
- Item C: Draft reader, stop list, transfer mode, pre-write plain-text match, restorable JSON backup, fallback checklist. Executive-session discussion stops the transfer.

## Deviations

- Spec baseline was `6cd2a3fd` then PR #31. Work started from `95e8b8f` after that merge.
- Capability Spike ran in this session, after some code already failed closed. Later commits follow the live results.
- Item E writer/docs were not switched to bold prefixes: mark-only bolding failed on the throwaway doc.
- Drive `comments.update(resolved=true)` does not resolve a comment. Resolve with Docs `addCommentReply` `RESOLVE` or Drive `replies.create` `action=resolve`.
- Shared skill `monthly-board-minutes-doc-setup` lives outside this repo. `monthly-setup.md` is the canonical copy here. The out-of-repo pointer update is still pending.
- October/November live false-alarm counts were not re-run. Those source docs were not opened. Fictional regression tests cover the new spacing and nesting rules.

## Capability Spike (throwaway docs only; all trashed)

Throwaway titles only: `Spike throwaway board secretary 20270101`, `... followup ...`, `... round3 ...`, plus one fictional write titled like the sample month. No existing minutes doc was opened.

| Check | Result | Evidence |
| --- | --- | --- |
| Pending suggestions detection | Pass | `writeMode=SUGGEST` created suggestion ids. Default Docs read and `SUGGESTIONS_INLINE` both returned 1 id. `PREVIEW_SUGGESTIONS_ACCEPTED` returned 0. |
| Open comments detection | Pass | Drive `comments.list` under writer `drive.file` listed open comments. Docs `insertComment` returned `commentUpdateState=ALL_SAVED`. |
| Comment resolution | Pass | Docs `addCommentReply` `RESOLVE` and Drive `replies.create` `action=resolve` each closed a comment. `comments.update` with `resolved=true` did not. |
| Batch accept/reject | Pass | Two seeded suggestions: one accept, one reject. Replies were empty. `suggestionResponses` counted 1 accepted and 1 rejected. `commentUpdateState=ALL_SAVED`. Pending count after batch: 0. |
| Partial failure | Pass (atomic fail) | Accept of a real id plus `suggest.does-not-exist` raised HTTP 404. The real suggestion stayed pending. |
| Mark-only bold Roman prefix | Fail | After bolding only the paragraph mark, heading text stayed regular and the prefix stayed not bold. API omitted `bold` on the mark run. |
| Bold text + mark, then unbold text | Confirmed limitation | Text+mark bold set `bullet.textStyle.bold=true`. Unbolding heading text cleared the prefix bold. PDF after that showed regular prefixes. |
| `drive.file` export | Pass | App-created doc exported PDF (`%PDF`, 20656 bytes) and Word (`PK`, 7098 bytes). A Drive copy of that doc also exported PDF. |

No spike check needs a human Docs UI step. `addDocumentTab` was not required.

## Verified vs untested

Verified:
- Unit suite: 153 tests, OK. `ruff check python/msjc_board_secretary` passed. Review fixes cover suggestion-key matching, transfer stops, and proofread exceptions.
- Live fictional write of `sample_minutes.json` onto a throwaway doc with no Notes tab: write succeeded, format findings 0. Heading glyph bold could not be checked because the API omitted list bold. Heading font family was reported missing on that live read.
- Spike checks above.

Untested:
- Live officer-review round on a real Draft.
- Live Draft-to-main transfer, restore-from-backup, and visual PDF page review of a transferred minutes doc.
- Live October/November false-alarm recount.

## Remaining work

1. After merge, shrink the out-of-repo shared monthly setup skill to a pointer at `.cursor/skills/msjc-board-secretary/monthly-setup.md`.
2. Optional: live transfer rehearsal on a new throwaway Draft/main pair.
3. If bold Roman prefixes are still required, that needs a different Docs method than mark-only bolding. Do not bold-then-unbold.

## Known risks

- Transfer plain-text match can fail if the Draft used spacing the writer normalizes. Restore from the temp backup.
- Live heading font-family reads can land in `could_not_check` even after a clean write.
- Suggestion review now requires `commentUpdateState=ALL_SAVED` and matching `suggestionResponses`. A future API shape change fails closed.
