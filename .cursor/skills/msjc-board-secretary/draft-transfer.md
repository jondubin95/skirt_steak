# Draft-to-main transfer

Jon or the bot creates a separate Draft doc for officer review. After the review round, transfer the approved Draft Minutes tab into the main doc. Leave the Draft doc archived and untouched. Never auto-delete it.

```bash
python python/msjc_board_secretary/write_tab.py --write --document-id MAIN --expected-document-title 'April 2026 Board Meeting Minutes 20260412' --output-tab Minutes --confirmed-document-title 'April 2026 Board Meeting Minutes 20260412' --confirmed-output-tab Minutes --transfer-from-document-id DRAFT --transfer-from-document-title 'April 2026 Board Meeting Minutes Draft 20260412' --transfer-from-tab Minutes
```

The source tab must be titled `Minutes`. The parser stops, naming section and paragraph, if the Draft has inline bold, italic, underline, or strikethrough in ordinary bullets or paragraphs, hyperlinks, tables, images, footnotes, smart chips, pending suggestions, or open comments. If the Draft has executive-session discussion or an in-session motion, stop and use the fallback checklist. A redacted Draft that keeps only the enter motion, the leave motion, and `Executive session concluded` can transfer.

The writer compares the parsed Draft with the live Draft before it overwrites the main tab. It saves the current main tab as semantic JSON under a system temporary directory. If the later plain-text check fails, it writes that JSON back.

If transfer stops, copy each supported block by hand into semantic JSON, leave unsupported formatting for Jon, then write with the guarded writer. After a successful transfer, run `--check-format` and one visual PDF check of every page via `pdftoppm` and Read.
