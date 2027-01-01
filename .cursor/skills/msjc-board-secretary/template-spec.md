# MSJC Board Minutes — Template Spec

Render contract for the Board Secretary skill. Policy, section titles, and voice live in [SKILL.md](SKILL.md). The writer turns semantic JSON into Docs requests. Examples use a fictional roster: Sam Ortiz, Alex Rivera, Jordan Hale, Taylor Morgan, and guest Rabbi Mendes. Nickname pair: `Jo` → `Jordan Hale`.

## Section order

Section titles and standard order: see SKILL.md Hard rules. Prefer the notes' order for standard sections. A reasonable reorder is allowed.

- The last three sections are always Old Business, New Business, and Adjournment, in that order. If one is empty, its body is `None.`
- An unanticipated major section (for example a special presentation) is inserted where the notes place it. Numbering stays contiguous because the writer emits one uppercase-Roman list. Do not type a Roman heading token such as `II.` or `II)` into the title. A year or other Arabic number that belongs in the title, such as `2027 Membership Pricing`, is title text, not a numbered heading.

## Render contract

The agent supplies title text only. The writer generates heading prefixes, spacing, and styles.

| Item | Semantic field | What the writer emits |
|---|---|---|
| Masthead | `date`, `organization`, `title` | Date at 12pt. Organization and title centered, underlined; organization 14pt bold. |
| Attendance | `label` plus `groups` or `names` | Label at 12pt. Each group is a bullet whose category prefix is bold 12pt (`Officers: Sam Ortiz`). |
| Section | `title` | Blank paragraph, then a `HEADING_3` whose text is the title only. One `UPPER_ROMAN` list (`glyphFormat` `%0.`) covers every section. Run override on the heading text: Arial, 13pt, not bold, `#434343`. Paragraph override: space above 0, space below 0, right indent 30pt. The heading prefix is the list marker, not typed title text. |
| Presenter | `text` | Italic normal paragraph, for example `Presented by Alex Rivera.` |
| Bullet | `text`, `level` | Default disc list. Level is leading tabs, not typed spaces. Body stays Arial 11. |
| Motion | `body`, optional `verdict` | Plain paragraph at the left margin, 12pt below, no border. The whole line is underlined. `Motion` and `Motion Passes.` or `Motion Fails.` are bold. |
| Paragraph | `text`, optional `italic` | Normal paragraph. A plain paragraph directly under a heading has 12pt space after. `italic: true` italicizes the whole line. `None.` is not a list item. |

Do not type `### I.` or a blockquote. Those forms are not the minutes.

Named styles on a typical source doc are not the minutes look (`HEADING_3` is 14pt gray). The writer overrides the runs.

Do not use the `BULLET_DISC_CIRCLE_SQUARE` preset in a hand edit. `disc_requests` is the pass that creates disc glyphs, and that pass currently sends `bulletPreset` `BULLET_DISC_CIRCLE_SQUARE`.

Keep run (character formatting) distinct from the paragraph mark (paragraph formatting). `requests_for_replace` styles heading text and stops before the paragraph mark. The Docs API updates a list heading prefix to match the heading text style. Bolding only the heading paragraph mark does not keep the prefix bold while the heading text stays regular. Bolding the heading text and the paragraph mark together makes the prefix bold, and un-bolding the heading text reverts the prefix.

Do not leave a section heading as only the raw `HEADING_3` named style. That named style is 14pt, 16pt above, and 4pt below. The format checker resolves a missing run size from the named style, so a copied heading that kept only `HEADING_3` is reported as 14pt.

## Bullet voice

JSON mapping for discussion. Voice rules: see SKILL.md Minutes voice and structure.

- Level 0 is a short topic label (`Hall rental`, `Volunteer schedule`), not a sentence.
- Level 1 states the outcome and keeps the roster name of anyone the notes credit, except when one presenter covers the section and the presenter line already names that person.
- A line with no speaker stays unattributed. Do not collapse several people's distinct positions into one nameless bullet.
- Drop placeholder lines. Do not write a bullet that says the notes omitted something.
- Nesting: see SKILL.md, Minutes voice and structure.

Notes fragment:

```
- Jo - the hall rental fee is too low for the volunteer schedule we already posted
- Alex says the events group keeps having this conversation
- Rabbi Mendes - leave the guest welcome as it was announced
```

Target items:

- `Hall rental` at level 0
- `Jordan Hale said the hall rental fee is too low for the volunteer schedule already posted.` at level 1
- `Alex Rivera said the events group keeps having this conversation.` at level 1
- `Rabbi Mendes said to leave the guest welcome as announced.` at level 1

`Rabbi Mendes` stays as written when that guest is not given another name in the attendance block.

## Committee sub-headings

Standard labels and custom sub-headings: see SKILL.md Hard rules. JSON uses a level-0 bullet or a short paragraph in the notes' words. Do not force a topic into a standard category.

When a committee sub-heading is a lettered list item (`UPPER_ALPHA` / `ALPHA` glyph), it uses the same blank-line rule as a section heading: exactly one empty paragraph before it, and no empty paragraph after it. A lettered sub-heading is not a `HEADING_3`.

## Executive-session spacing

The enter motion, in-session discussion, in-session motions, leave motion, and the italic `Executive session concluded` line follow the ordinary body, motion, and blank-line rules. Do not insert an extra blank before the concluded line or after the leave motion. The concluded line is a whole-paragraph italic marker, not a heading.

## Trailing blank

Google Docs keeps one terminal empty paragraph at the end of a tab. That single trailing empty paragraph is not a finding. Two or more trailing empty paragraphs are a finding.

## Bullet nesting

The first bullet in a list run is nesting level 0. A later bullet may stay at the same level, move one level deeper, or return to a parent level. It may not skip a level (0 to 2).

## Motions

One `motion` item. House labels and verdicts: see SKILL.md, Motions. `verdict` `"passes"` and `"fails"` render `Motion Passes.` and `Motion Fails.` Put `No second.` in the body and omit `verdict`.

```json
{
  "kind": "motion",
  "body": "Alex Rivera moves to accept the March minutes. Jordan Hale seconds. Passed.",
  "verdict": "passes"
}
```

## Names

Name expansion follows SKILL.md, Names.

A presenter line names only the person who presented. People who spoke, asked questions, or weighed in stay in the bullets. When the notes name a presenter, use that name. When the notes do not name a presenter, omit the line. Do not keep a presenter line carried over from the skeleton or the Minutes tab.

## Proposals

When the notes paste a proposal and say to record the purpose items, write each purpose. Do not reprint the full current and proposed quotations. If a purpose sentence is cut off in the notes, leave it cut off. When a written proposal was discussed, the shared document the secretary names can be the primary source for the summary.

## Document title

Pattern: see SKILL.md Hard rules.

## Worked example

Fictional raw note:

```
- Alex Rivera presented
- jo moved to accept the march minutes, alex seconded, passed
```

Semantic items (heading text only; the Roman heading prefix is not in the JSON):

```json
{"kind": "section", "title": "Accept Minutes"}
{"kind": "presenter", "text": "Presented by Alex Rivera."}
{"kind": "motion", "body": "Jordan Hale moves to accept the March minutes. Alex Rivera seconds. Passed.", "verdict": "passes"}
```

The presenter line names only Alex Rivera. Jordan Hale moved, so the motion uses that name. Alex Rivera seconded and is not a second presenter. If that first note line were missing, omit the presenter item.

Failure modes to avoid, described without a source document:

| Failure | Required result |
|---|---|
| Heading text starts with `#` or includes a Roman token followed by `.` or `)` | Title only, real `HEADING_3`, one contiguous uppercase-Roman list |
| A motion is a blockquote or an inline bold sentence | Plain underlined paragraph from the writer |
| Presenter line is a heading | Italic normal paragraph under the section |
| Bullet starts with a bold `Topic:` label | The topic is part of the sentence, or a level-0 label with no colon prefix |
| Roman sequence skips or repeats | One list, so later sections continue the count |
