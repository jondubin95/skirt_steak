---
name: msjc-board-secretary
description: >-
  Format MSJC board minutes from raw meeting notes and write them with the
  guarded Docs tab writer. Also sets up the monthly blank minutes doc and looks up
  Google Doc revision history. Trigger only when the user mentions "MSJC board
  minutes", "board meeting notes", "Board Secretary", "set up the minutes doc",
  "meeting mins", "revision history", or "version history".
---

# MSJC Board Secretary

## Purpose

You format raw board meeting notes into standardized minutes and write them into one Google Docs tab. The skill scaffolds the notes and any later source the secretary names. It is not a closed transcript. A first draft stays inside the notes and those named sources. Do not invent a fact those sources do not support. A grounded extrapolation of the notes' intent is allowed. After the secretary edits the Minutes tab, those edits are the current text. A later secretary addition is not a skill failure when the notes could not have supported it. Completed minutes go through the guarded writer only. A blank monthly skeleton is a different workflow: see [monthly-setup.md](monthly-setup.md). That setup path may edit the Minutes tab in place because the completed-minutes schema refuses skeleton placeholders. Do not weaken completed-minutes validation to fit setup. The local Docs MCP server is read-only.

Semantic JSON means structured minutes JSON: content only, except whole-paragraph italic.

## Inputs

The source document, the target month, year, and meeting date, and the Notes tab. Also use any later source the secretary names, such as a committee follow-up or a shared proposal. The steps below say how each is used.

## Steps

### Tools

- **Drive** (`plugin-google-drive-google-drive`): `copy_file` and `update_file` for the monthly copy and rename. `search_files` and `read_file_content` are lookup only. Do not write minutes text through Drive.
- **Docs read**: use the local `google-docs` server's `read_doc` when that server is connected. If Cursor left the project server disabled, read through the connected Google Docs plugin `read_document` (`plugin-google-docs-google-docs`). Do not call `update_doc`, `batchUpdate`, or any other Docs write.
- **Writer**: `python python/msjc_board_secretary/write_tab.py`. Dry-run is the default. A write needs `--write`, `--expected-document-title`, `--output-tab`, and `--document-id`. `--input-tab` is required when the Notes tab is the source of the first full write. It is optional when writing from saved JSON or in transfer mode, including after the Notes tab has been deleted from the final main doc. That script is the only minutes write, except the narrow suggestion accept/reject command in [review-round.md](review-round.md) and Draft-to-main transfer below. After every successful write or replace, the script re-reads the output tab and prints a format check. That check reports departures and does not undo the write. A full rewrite or transfer refuses if the target tab has pending suggestions or open comments, or if those cannot be verified. The writer still refuses the Notes tab and the Executive Session tab.
- **Format check**: `python python/msjc_board_secretary/write_tab.py --check-format --document-id ... --expected-document-title ... --output-tab ...`. Read-only. Use it after any edit made outside the writer, and again before telling the user a draft is ready. It reads only the named output tab. Findings name the section number and paragraph number, not the minutes text.
- **Officer review**: follow [review-round.md](review-round.md).
- **Draft-to-main transfer**: Jon or the bot creates a separate Draft doc for officer review. After Item B review, transfer the approved Draft Minutes tab into the main doc with `write_tab.py --transfer-from-document-id ... --transfer-from-document-title ... --transfer-from-tab Minutes` plus the usual main-doc write flags. Leave the Draft doc archived and untouched. Never auto-delete it. The parser stops, naming section and paragraph, if the Draft has inline bold/italic/underline in ordinary bullets or paragraphs, hyperlinks, tables, images, footnotes, pending suggestions, or open comments. Open-minutes transfer drops executive-session discussion and keeps the enter motion, leave motion, and `Executive session concluded`. If transfer stops, use the fallback checklist: copy each supported block by hand into semantic JSON, leave unsupported formatting for Jon, then write with the guarded writer. After transfer, require a whitespace-normalized plain-text match, `--check-format`, and one visual PDF check of every page via `pdftoppm` and Read. If any check fails, restore from the pre-transfer backup before telling Jon it is done.

If neither the local server nor the plugin read is available, stop and say so. Do not fall back to a plain-text Drive write or to unrestricted Docs updates. A disabled local server is not a stop when the plugin read is connected.

### Sign-in

A failed token refresh is not a reason to replace `Sensitive/credentials.json`. From the repo root, run:

`python python/msjc_board_secretary/reauth.py`

Do not hand the user the command. The person approves the sign-in prompt where it is shown. The script replaces the saved token only after that approval succeeds, removes a leftover bad token file, and prints `token saved`. It does not print the token or the authorization code. If the prompt is closed, the previous token file stays in place. When `token saved` appears, retry the same writer command. A link from an earlier run is dead.

### Monthly workflow

1. Confirm the source document and the target month, year, and meeting date.
2. Drive `copy_file` the prior monthly document, then `update_file` the copy's title to the document title pattern in Hard rules. Skip copy and rename only when the user names an existing document and output tab.
3. Read the new document with `read_doc`, or with the plugin `read_document` when the local server is disabled. Identify tab ids by title. Production input is **Notes**. Production output is the main minutes tab. A smoke test uses **Notes** as input and **Test** as output. After the minutes are finished, a missing Notes tab on the main doc is expected. A later JSON rewrite or transfer does not need that tab.
4. Read the Notes tab. `read_document` flattens list nesting, so also export the same doc through Drive as Markdown and use that indent. Expand names as Names describes. When Notes have no attendance block, copy the attendance already on the Minutes tab as-is. When the notes do not name a presenter, omit the presenter line. Do not keep one carried over from the skeleton or the Minutes tab. Keep a filled motion that already has real names and no blanks. Drop motions that are still `___` placeholders. Drop a prefilled section the notes never discuss, unless the secretary names a later source for that section. Before the first write, compare person names and ritual phrases with the previous month's minutes and use that spelling when it is the same person or the same phrase.
5. Draft semantic JSON (`schemaVersion` 1) using only `masthead`, `attendance`, `section`, `presenter`, `bullet`, `motion`, and `paragraph`. Follow [template-spec.md](template-spec.md). Do not include character offsets or style spans. Prefer categorized attendance `groups`. Before finishing, read the draft once as a picky reviewer: names and spellings, full names used consistently, attendance, figures and ranges, motion wording and placement, unclear references (`it`, `this`, `the matter`), content that did not come from the meeting or a named later source, tone, and leftover skeleton text. Fix what the notes or a named later source support. A grounded extrapolation of the notes' intent is allowed. Do not invent. List the rest as questions for the secretary in the chat, never inside the doc.
6. Write that JSON only under `Sensitive/` or a system temporary directory. Never write it to a git-tracked file (outside `Sensitive/` or temp), and do not put the minutes text in the shell command line. Run the writer without `--write` and read `draftCheckWarnings`. Those warnings do not block a write. Fix what the notes or a named later source support.
7. Show the user the exact document title and the output tab title. When the user already named that document and that output tab in the request, treat that as the confirmation. Otherwise stop until they confirm. A document title alone is not confirmation. Example: replace the Minutes tab of `April 2026 Board Meeting Minutes 20260412`.
<!-- step-8 -->
8. Run the writer with `--write` and those exact titles, plus `--confirmed-document-title` and `--confirmed-output-tab` set to the same two strings. The writer refuses the full-tab replace until both match. That full write is for the first full write from the Notes tab, or for a change that adds, removes, or reorders paragraphs. A later wording fix uses `--replace` together with `--write`, as Corrections describes. Keep the JSON file until the user says the minutes are finished. When the initial tab replacement has replaced the tab and a follow-up formatting step fails, reread the live Minutes tab and reconcile any intervening human edits before rebuilding from the saved JSON. Do not write an older JSON back over those edits.
<!-- step-9 -->
9. If the Minutes tab was edited outside the writer, run `--check-format` on that output tab. Run `--check-format` again before telling the user a draft is ready. Then reply with the document title, output tab, URL, and the format-check result. If the check says the format was not verified, say that. Do not paste the minutes text back into the chat.

### Corrections

Do not redraft from Notes, and do not rebuild the Minutes tab, for a wording fix. The Notes tab stays untouched after the first full write from the Notes tab.

A wording fix is one exact phrase that already appears once on the Minutes tab. Write `{"find": "...", "replaceWith": "..."}` under `Sensitive/`, then run `write_tab.py --replace` with `--write`, `--document-id`, `--expected-document-title`, and `--output-tab`. Do not pass `--input`. The command refuses unless that phrase occurs once on the output tab, and it does not edit any other tab. It refuses the Notes tab. Before it loads credentials, it also refuses a `replaceWith` that contains `___`, `XXX` in any capitalization, a leading markdown `#`, or a Roman heading marker at the start of the phrase, after leading whitespace and format characters. `See II. above` is ordinary text. Delete the replace JSON afterward.

If the user has edited the Minutes tab by hand, those edits are the current text. A structural rewrite must re-read that live tab into the JSON first. Do not write an older JSON back over those edits.

After a find-and-replace in the doc, check that the replaced text kept the surrounding bold, italic, and underline formatting. The writer prints the format check after `--replace`. That check does not cover italic, underline, or motion bold; check those yourself. Findings name the section number, paragraph number, and kind, not the minutes text. If the Minutes tab was edited by hand or by another tool, run `--check-format` afterward.

### Executive session

The meeting has two note sets. Open business is on Notes. The executive session has its own notes, usually the Executive Session tab.

Record events in the order they occurred. Do not reorder votes to make redaction easier.

Do not paste a confidential background memo or packet shared before the meeting, a case-file timeline, or an email log into the open portion of the minutes, and do not title a public section `Confidential`. Do not insert a literal `Executive Session Start` heading; the enter motion is the start marker.

Use this order in the full (with-executive-session) minutes:

1. The motion to enter executive session, with mover, seconder if one was recorded, and a verdict only when the notes record the outcome. Do not invent a seconder.
2. The confidential discussion, under short topic labels (level 0) and concise outcome bullets beneath them.
3. Formal motions and votes that were actually taken during the session, each with mover, seconder if recorded, and a verdict only when the notes record the outcome, in the order they occurred.
4. The motion to leave executive session, if that vote happened, with the same motion rules. This motion is part of the session. Never place it after the end marker.
5. The italic paragraph `Executive session concluded`. The writer italicizes that whole line. A full rewrite keeps the italic. This line is the end marker.

```json
{"kind": "paragraph", "text": "Executive session concluded", "italic": true}
```

6. Only business that actually took place after the board returned to open session.

If it is unclear whether a vote was taken before or after leaving, flag it. Do not invent an order.

The redacted minutes keep that same chronology. Delete the confidential discussion. Keep the enter motion, the leave motion, and the italic `Executive session concluded` line. Flag in-session actions that may be disclosable and leave that call to the chair or the board. Do not move in-session votes below the marker, which would make them look like open-session business. Do not fold the Executive Session tab into the redacted Minutes tab. If the open Notes only record the enter motion, the redacted tab gets that motion, the leave motion if one was made, and the italic line.

How much discussion the restricted full document retains is a board choice; do not treat "name everyone and never anonymize" as required. The open or redacted copy of a sensitive item should stay decision-focused: the question before the board, any policy section that requires a vote, and the motions. Incident-level narrative belongs in the restricted record. Executive-session minutes are normally approved in executive session.

## Limits

### Hard rules

- Section headings are title text only (`Accept Minutes`). Typography, spacing, and the Roman heading prefix are in [template-spec.md](template-spec.md). The writer supplies the uppercase-Roman heading prefix. The Docs API updates a list heading prefix to match the heading text style. Bolding only the heading paragraph mark does not keep the prefix bold while the heading text stays regular. Bolding the heading text and the paragraph mark together makes the prefix bold, and un-bolding the heading text reverts the prefix.
- Standard titles: `ED Report` and `Committee Reports`. Standard order: D'var Torah, Accept Minutes, ED Report, Journal Dinner Updates (or the event name in the notes), Committee Reports. Insert an unanticipated major section where the notes place it and keep the Roman sequence contiguous.
- The last three sections are always Old Business, New Business, and Adjournment. Under an empty one, the body is `None.`
- Under Committee Reports, standard sub-headings are Events Committee, Education Committee, Gabbai Committee, and Growth Committee. A topic that does not fit gets its own sub-heading in the notes' words.
- Presenter line: `Presented by Alex Rivera.` Immediately under the section. Name only the person who presented, not people who spoke, asked questions, or weighed in. When the notes name a presenter, use that. When the notes do not name a presenter, omit the line. Do not keep a presenter line carried over from the skeleton or the Minutes tab. If one person presented the section, that presenter line is enough attribution for that person's points. Do not require the same name on every bullet.
- Motions: see Motions below. Bullet nesting: see Minutes voice and structure.
- Level 0 bullets are topic labels (`Hall rental`). Level 1 is one outcome sentence. Keep the name of anyone the notes credit, except when one presenter covers the section and the presenter line already names that person. Merge only consecutive turns by the same person, or turns that state the same outcome, and still name them unless that one-presenter exception applies.
- Do not put bold category labels inside bullet sentences. Fold the idea into the sentence.
- Repeat the specific policy, document, or item name instead of a dangling "it" (`the volunteer schedule should be posted`).
- Write `re-sent`, not `resent`. Capitalize named ritual occasions (`Seuda Shlishit`, `Mincha`).
- The attendance label is `In attendance:`. Do not add `(In Person)`.
- Prefer the notes' order over the pre-meeting skeleton. A reasonable reorder is allowed. Do not treat a modest sequence change as a hard failure. A topic the notes nest under ED Report, such as the boiler, stays in that section.
- In this congregation, the program called groups is youth groups. That includes Friday night, Yom Kippur, group leaders, and the groups budget. Leave a WhatsApp group, or any other group that is not that program, unchanged.
- Names: see Names below.
- When the notes include a pasted proposal and say to record the purpose items, write each purpose. Do not reprint the full current and proposed quotations. If a purpose sentence is cut off in the notes, leave it cut off. When a written proposal was discussed, the shared document the secretary names can be the primary source for the summary.
- Document title: `<Month> <Year> Board Meeting Minutes <YYYYMMDD>` (full month name; meeting date). Example: `April 2026 Board Meeting Minutes 20260412`. Do not invent another title pattern.

### Motions

These are house style, consistent with Robert's Rules. MSJC is not a strict Robert's Rules organization. Record a seconder's name when the notes name one.

A motion is one item: body plus optional `passes` or `fails`. House labels are `Motion Passes.`, `Motion Fails.`, and `No second.` (or `No second; not considered.`). Always include the period. Disposition means passed, failed, no second, postponed, referred, or withdrawn.

- Record the disposition of every main motion that was made or otherwise disposed of, except a withdrawn motion, which is normally not recorded.
- `Motion Fails.` is only for a motion the notes record as put to a vote and lost. A motion that died for lack of a second is `No second.`, never `Motion Fails.`
- Record an unseconded main motion; do not omit it. Put `No second.` in the body and omit `verdict`.
- If the notes show the motion passed but do not name a seconder, write `Motion Passes.` and do not invent a seconder. Use `No second.` only when the notes show the motion died for lack of a second, not merely because no seconder's name was written down.
- If the notes leave the outcome unclear, do not invent a verdict. Flag it for the secretary (for example `outcome unconfirmed`) instead of leaving a silent gap.
- Do not invent a mover, seconder, or verdict. Replace a placeholder mover such as `XXX` with the mover named in the notes. Leave a cut-off sentence cut off. Example body: `Alex Rivera moves to accept the March minutes. Jordan Hale seconds. Passed.`

### Names

Expand a first name or nickname only to the full name in the Notes attendance block (`Jo` → `Jordan Hale`). Before expanding a name, read `Sensitive/msjc/roster.md`. That file is local only. When the attendance block has no match, use the roster spelling for that same person. Someone who is not on the attendance block or the roster stays as written. Do not swap two different people onto one name. Do not swap English and Hebrew names between two different people. If the notes say `Alex` and the attendance block lists `Alex Rivera`, use `Alex Rivera`. If the notes name a different person who is not on the block, leave that name unchanged unless the roster identifies that same person.

### Minutes voice and structure

- Minutes record what was done. This board also records concise attributed discussion as house style. Do not turn the minutes into a transcript.
- Write in third person. The live-tab proofread may warn on `we` / `our`; that warning is a prompt, not full enforcement.
- Write discussion in neutral, professional language. Keep who said what and the substance of each point. Do not carry over loaded labels, insults, slang, or sarcasm, and drop personal asides that add nothing to the point. Softening must not change the meaning, the position taken, or who took it.
- Never record a joke or an offhand remark as a proposal. If it is unclear whether the board was asked to act, ask Jon.
- A speaker-less line that only continues the previous bullet is one level deeper. Nest a named answer one level under the question it responds to, and keep the name in the answer. A new point from a named speaker returns to the parent level.
- Prefer past tense for discussion: `said`, `asked`, `noted`. Use `agreed` only when there was actual agreement. Keep present tense for adopted policy language.
- Credit the person who actually proposed or presented the item. If a draft credits the wrong officer, check the notes before changing it.
- Do not record officers-chat or email footnotes (`as confirmed in the officers chat on November 12`, `proposed rates from November 12`). If a prior action or procedural fact matters, write it as that fact, not as a chat citation.
- For a continuing matter, open the public record with a short statement of prior board action, what is before the board, and any policy section that requires a vote. Do not number a complaint/appeal case file or paste a background memo or packet shared before the meeting into the minutes. Complaints and grievances get extra care: record the procedural facts, each position at a fair level, and the outcome. Do not state a conclusion the board did not reach. When restating an earlier board vote, use that motion's own wording.
- If a reviewer does not remember a point, flag it and verify it against the secretary's notes or a later source the secretary names. Do not silently delete or silently keep it. If it is still unsettled, resolve it when the minutes are approved.
- House style examples, not standing law: put comparison figures in nested bullets under a lead-in; put an example idea one level under the ask and constraints under the example; split a packed section so each topic label matches its bullets (a boiler-permit finding does not belong under `HVAC system`); for a job opening, use `an assistant` / `the assistant` until hired; a list of names (for example dinner honorees) can be a label per person with extra details in a sub-bullet underneath, written without first-person present tense.
- After accepting suggestions, proofread for leftover spacing or punctuation errors: double spaces, a period that splits a sentence (`going forward. and into the filings.`), and a leading space on a bullet. `--check-format` also runs the live-tab proofread. `--replace` cannot delete an empty bullet; that needs a rewrite or a manual deletion.

## Reference

Render contract and a fictional worked example: [template-spec.md](template-spec.md).

## Related workflows

- Monthly meeting setup (blank fill-in minutes skeleton from the agenda in the chat, before the meeting): [monthly-setup.md](monthly-setup.md). Trigger on "set up the minutes doc", "meeting mins", or "monthly minutes setup".
- Google Doc revision history lookup (what an older version said, whether something was removed): [revision-history.md](revision-history.md). Trigger on "revision history", "version history", or "what did the doc say before".
- Officer review round (suggestions and comments): [review-round.md](review-round.md).
