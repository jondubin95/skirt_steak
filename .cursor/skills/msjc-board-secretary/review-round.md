# Officer review round

Use after officers leave suggestions or comments on the Draft or Minutes tab. Do not rewrite that tab while any suggestion is pending or any comment is open. The writer refuses a full rewrite or transfer in that state, and it also refuses when comments cannot be listed.

Keep executive-session confidentiality. Do not paste minutes text, suggestion text, or comment bodies into chat, logs, or git-tracked files. Summarize by suggestion id, comment id, section number, and paragraph number.

## Steps

1. Read the output tab. List pending suggestions separately from open comments. Count them. Do not dump the text.
2. Flag any suggestion or comment that changes a fact, the meaning, or who is credited. Ask Jon before accepting those. A suggested attribution change waits for Jon's approval.
3. Preview the tab as if every pending suggestion were accepted: `write_tab.py --preview-accepted-suggestions` with the document id, expected title, and output tab. Run the live-text proofread on that preview so pending suggestions do not double the text.
4. Accept or reject only the exact suggestion ids Jon approved:

```bash
python python/msjc_board_secretary/write_tab.py --write --document-id DOC --expected-document-title 'April 2026 Board Meeting Minutes 20260412' --output-tab Minutes --accept-suggestions id1,id2 --reject-suggestions id3
```

The command sends `writeControl.requiredRevisionId` from the preceding read. An intervening edit aborts the batch. Inspect the printed result. A partial failure is not complete.
5. After accepts, run `--check-format` and the live-text proofread again. A wording fix still follows SKILL.md Corrections.
6. Reply to a comment as Jon only when asked, and keep the reply short. Resolve a review comment on your own once it is addressed. No extra approval step is required for that resolve.
7. If suggestion accept or reject is blocked, stop and tell Jon. Do not fall back to an unrestricted Docs write.

The Capability Spike that confirms live suggestion reads, Drive comment listing under `drive.file` (access to files the app creates, opens, or is shared with), and batched `AcceptSuggestionRequest` / `RejectSuggestionRequest` is still open. Until that spike is run on a private copy, treat a missing or unexpected API reply as a failure.
