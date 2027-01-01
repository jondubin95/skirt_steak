"""Format checker. Standard library only; no Google client imports."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from msjc_board_secretary.builder import (  # noqa: E402
    blank_paragraph_requests,
    disc_requests,
    docs_len,
    document_to_paragraphs,
    nesting_requests,
    paragraph_text,
    requests_for_replace,
    strip_spilled_bullets,
)
from msjc_board_secretary.format_check import (  # noqa: E402
    FormatCheckError,
    check_minutes_format,
)
from msjc_board_secretary.format_spec import (  # noqa: E402
    BODY_FONT_SIZE_PT,
    HEADING_COLOR_RGB,
    HEADING_FONT_SIZE_PT,
    HEADING_INDENT_END_PT,
)
from msjc_board_secretary.schema import load_minutes_document  # noqa: E402

SAMPLE = Path(__file__).resolve().parents[1] / "sample_minutes.json"
GRAY = {"color": {"rgbColor": dict(HEADING_COLOR_RGB)}}
BLACK = {"color": {"rgbColor": {"red": 0, "green": 0, "blue": 0}}}


def _pt(magnitude: float) -> dict:
    if magnitude == 0:
        return {"unit": "PT"}
    return {"magnitude": magnitude, "unit": "PT"}


def _named_styles() -> dict:
    return {
        "styles": [
            {
                "namedStyleType": "NORMAL_TEXT",
                "textStyle": {
                    "fontSize": _pt(11),
                    "weightedFontFamily": {"fontFamily": "Arial", "weight": 400},
                },
                "paragraphStyle": {
                    "spaceAbove": _pt(0),
                    "spaceBelow": _pt(0),
                    "indentStart": _pt(0),
                    "indentFirstLine": _pt(0),
                },
            },
            {
                "namedStyleType": "HEADING_3",
                "textStyle": {
                    "fontSize": _pt(14),
                    "bold": False,
                    "foregroundColor": GRAY,
                    "weightedFontFamily": {"fontFamily": "Arial", "weight": 400},
                },
                "paragraphStyle": {
                    "spaceAbove": _pt(16),
                    "spaceBelow": _pt(4),
                    "indentEnd": _pt(0),
                },
            },
        ]
    }


def _run(text: str, *, size: float, bold: bool = False, color: dict | None = None) -> dict:
    style = {"fontSize": _pt(size), "bold": bold}
    if color is not None:
        style["foregroundColor"] = color
    return {"textRun": {"content": text + "\n", "textStyle": style}}


def _paragraph(
    text: str,
    *,
    named: str = "NORMAL_TEXT",
    size: float = BODY_FONT_SIZE_PT,
    bold: bool = False,
    color: dict | None = None,
    space_above: float | None = None,
    space_below: float | None = None,
    indent_end: float | None = None,
    indent_start: float | None = None,
    indent_first: float | None = None,
    bullet: dict | None = None,
    runs: list[dict] | None = None,
) -> dict:
    style: dict = {"namedStyleType": named}
    if space_above is not None:
        style["spaceAbove"] = _pt(space_above)
    if space_below is not None:
        style["spaceBelow"] = _pt(space_below)
    if indent_end is not None:
        style["indentEnd"] = _pt(indent_end)
    if indent_start is not None:
        style["indentStart"] = _pt(indent_start)
    if indent_first is not None:
        style["indentFirstLine"] = _pt(indent_first)
    paragraph = {
        "paragraphStyle": style,
        "elements": runs or [_run(text, size=size, bold=bold, color=color)],
    }
    if bullet is not None:
        paragraph["bullet"] = bullet
    return {"paragraph": paragraph}


def _heading(text: str) -> dict:
    return _paragraph(
        text,
        named="HEADING_3",
        size=HEADING_FONT_SIZE_PT,
        bold=False,
        color=GRAY,
        space_above=0,
        space_below=0,
        indent_end=HEADING_INDENT_END_PT,
        bullet={"listId": "headings", "nestingLevel": 0, "textStyle": {"bold": True}},
    )


def _blank() -> dict:
    return {
        "paragraph": {
            "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"},
            "elements": [{"textRun": {"content": "\n"}}],
        }
    }


def _attendance_bullet(label: str, names: str) -> dict:
    text = f"{label}: {names}"
    return _paragraph(
        text,
        size=12,
        bullet={"listId": "attendance"},
        runs=[
            {
                "textRun": {
                    "content": f"{label}: ",
                    "textStyle": {"fontSize": _pt(12), "bold": True},
                }
            },
            {
                "textRun": {
                    "content": names + "\n",
                    "textStyle": {"fontSize": _pt(12), "bold": False},
                }
            },
        ],
    )


def clean_paragraphs() -> list[dict]:
    return [
        _paragraph("April 12, 2026", size=12),
        _paragraph("Example Community Center", size=14, bold=True),
        _paragraph("In attendance:", size=12),
        _attendance_bullet("Officers", "Sam Ortiz"),
        _attendance_bullet("Trustees", "Alex Rivera, Jordan Hale"),
        _blank(),
        _heading("Accept Minutes"),
        _paragraph("Presented by Alex Rivera.", size=11),
        _paragraph(
            "Motion: Alex Rivera moves to accept the March minutes. Jordan Hale seconds. Passed. Motion Passes.",
            space_below=12,
            indent_start=0,
            indent_first=0,
            indent_end=30,
        ),
        _blank(),
        _heading("Hall Rental"),
        _paragraph(
            "The board reviewed the hall rental.",
            space_below=12,
        ),
        _paragraph(
            "Jordan Hale said the volunteer schedule covers the hall rental.",
            size=11,
            bullet={"listId": "body"},
        ),
        _blank(),
        _heading("Old Business"),
        _paragraph("None.", space_below=12),
        _blank(),
        _heading("New Business"),
        _paragraph("None.", space_below=12),
        _blank(),
        _heading("Adjournment"),
        _paragraph(
            "Motion: Alex Rivera moves to adjourn. Jordan Hale seconds. Passed. Motion Passes.",
            space_below=12,
            indent_start=0,
            indent_first=0,
            indent_end=30,
        ),
    ]


def clean_document(paragraphs: list[dict] | None = None) -> dict:
    return {
        "title": "April 2026 Board Meeting Minutes 20260412",
        "tabs": [
            {
                "tabProperties": {"title": "Notes", "tabId": "tab-notes"},
                "documentTab": {
                    "body": {
                        "content": [
                            {
                                "paragraph": {
                                    "elements": [
                                        {"textRun": {"content": "notes stay unread\n"}}
                                    ]
                                }
                            }
                        ]
                    }
                },
            },
            {
                "tabProperties": {"title": "Minutes", "tabId": "tab-minutes"},
                "documentTab": {
                    "namedStyles": _named_styles(),
                    "lists": {
                        "headings": {
                            "listProperties": {
                                "nestingLevels": [{"textStyle": {"bold": True}}]
                            }
                        }
                    },
                    "body": {"content": paragraphs or clean_paragraphs()},
                },
            },
        ],
    }


def _minutes_paragraphs(document: dict) -> list[dict]:
    return document["tabs"][1]["documentTab"]["body"]["content"]


def _paragraph_plain_text(item: dict) -> str:
    return "".join(
        (element.get("textRun") or {}).get("content") or ""
        for element in item["paragraph"].get("elements") or []
    )


def _first_heading(document: dict) -> dict:
    return next(
        item
        for item in _minutes_paragraphs(document)
        if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
        == "HEADING_3"
    )


def _find_index(paragraphs: list[dict], prefix: str) -> int:
    return next(
        index
        for index, item in enumerate(paragraphs)
        if _paragraph_plain_text(item).startswith(prefix)
    )


def _named_styles_for_writer() -> dict:
    styles = _named_styles()
    styles["styles"][0]["textStyle"]["fontSize"] = _pt(10)
    styles["styles"][0]["textStyle"]["weightedFontFamily"] = {
        "fontFamily": "Times New Roman",
        "weight": 400,
    }
    return styles


def _utf16_slice(text: str, start: int, end: int) -> str:
    encoded = text.encode("utf-16-le")
    return encoded[start * 2 : end * 2].decode("utf-16-le")


def _reindex(content: list[dict]) -> None:
    cursor = 1
    for element in content:
        text = paragraph_text(element.get("paragraph") or {})
        element["startIndex"] = cursor
        element["endIndex"] = cursor + docs_len(text)
        cursor = element["endIndex"]


def _paragraphs_from_text(text: str) -> list[dict]:
    if not text.endswith("\n"):
        text += "\n"
    content = []
    remaining = text
    while remaining:
        newline = remaining.find("\n")
        chunk = remaining if newline < 0 else remaining[: newline + 1]
        content.append(
            {
                "paragraph": {
                    "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"},
                    "elements": [{"textRun": {"content": chunk, "textStyle": {}}}],
                }
            }
        )
        remaining = "" if newline < 0 else remaining[newline + 1 :]
    return content


def _tab_text(content: list[dict]) -> str:
    return "".join(paragraph_text(element.get("paragraph") or {}) for element in content)


def _apply_text_style(paragraph: dict, paragraph_start: int, range_start: int, range_end: int, style: dict, fields: str) -> None:
    field_names = [name for name in fields.split(",") if name]
    rebuilt = []
    cursor = paragraph_start
    for element in paragraph.get("elements") or []:
        content = (element.get("textRun") or {}).get("content") or ""
        element_end = cursor + docs_len(content)
        run_style = dict((element.get("textRun") or {}).get("textStyle") or {})
        if element_end <= range_start or cursor >= range_end:
            rebuilt.append(element)
            cursor = element_end
            continue
        pieces = []
        local_start = max(range_start, cursor) - cursor
        local_end = min(range_end, element_end) - cursor
        if local_start > 0:
            pieces.append((_utf16_slice(content, 0, local_start), dict(run_style)))
        updated = dict(run_style)
        for name in field_names:
            if name in style:
                updated[name] = style[name]
        pieces.append((_utf16_slice(content, local_start, local_end), updated))
        if local_end < docs_len(content):
            pieces.append((_utf16_slice(content, local_end, docs_len(content)), dict(run_style)))
        for piece_text, piece_style in pieces:
            if piece_text:
                rebuilt.append({"textRun": {"content": piece_text, "textStyle": piece_style}})
        cursor = element_end
    paragraph["elements"] = rebuilt


def _apply_requests(tab: dict, requests: list[dict]) -> None:
    content = tab["documentTab"]["body"]["content"]
    for request in requests:
        if "insertText" in request:
            insert = request["insertText"]
            _reindex(content)
            index = insert["location"]["index"]
            text = insert["text"]
            if text in {"\n", "\t"}:
                target = next(
                    element
                    for element in content
                    if element["startIndex"] == index
                )
                if text == "\n":
                    content.insert(content.index(target), _blank())
                else:
                    run = target["paragraph"]["elements"][0]["textRun"]
                    run["content"] = "\t" + (run.get("content") or "")
                _reindex(content)
                continue
            current = _tab_text(content)
            offset = index - 1
            content[:] = _paragraphs_from_text(
                _utf16_slice(current, 0, offset)
                + text
                + _utf16_slice(current, offset, docs_len(current))
            )
            _reindex(content)
        elif "deleteContentRange" in request:
            delete = request["deleteContentRange"]["range"]
            _reindex(content)
            start = delete["startIndex"]
            end = delete["endIndex"]
            kept = [
                element
                for element in content
                if element["endIndex"] <= start or element["startIndex"] >= end
            ]
            if not kept:
                kept = [_blank()]
            content[:] = kept
            _reindex(content)
        elif "updateParagraphStyle" in request:
            update = request["updateParagraphStyle"]
            start = update["range"]["startIndex"]
            end = update["range"]["endIndex"]
            fields = update.get("fields") or ""
            style = update.get("paragraphStyle") or {}
            _reindex(content)
            for element in content:
                if element["endIndex"] <= start or element["startIndex"] >= end:
                    continue
                current = element["paragraph"].setdefault("paragraphStyle", {})
                for name in fields.split(","):
                    if name and name in style:
                        current[name] = style[name]
        elif "updateTextStyle" in request:
            update = request["updateTextStyle"]
            start = update["range"]["startIndex"]
            end = update["range"]["endIndex"]
            _reindex(content)
            for element in content:
                if element["endIndex"] <= start or element["startIndex"] >= end:
                    continue
                _apply_text_style(
                    element["paragraph"],
                    element["startIndex"],
                    start,
                    end,
                    update.get("textStyle") or {},
                    update.get("fields") or "",
                )
        elif "createParagraphBullets" in request:
            update = request["createParagraphBullets"]
            start = update["range"]["startIndex"]
            end = update["range"]["endIndex"]
            _reindex(content)
            for element in content:
                if element["endIndex"] <= start or element["startIndex"] >= end:
                    continue
                element["paragraph"]["bullet"] = {"listId": "written", "nestingLevel": 0}
        elif "deleteParagraphBullets" in request:
            update = request["deleteParagraphBullets"]
            start = update["range"]["startIndex"]
            end = update["range"]["endIndex"]
            _reindex(content)
            for element in content:
                if element["endIndex"] <= start or element["startIndex"] >= end:
                    continue
                element["paragraph"].pop("bullet", None)
        else:
            raise AssertionError(f"unsupported writer operation: {sorted(request)}")


def _document_from_writer_passes(paragraphs, replace_requests: list[dict]) -> dict:
    tab = {
        "tabProperties": {"title": "Minutes", "tabId": "tab"},
        "documentTab": {
            "namedStyles": _named_styles_for_writer(),
            "body": {"content": [_blank()]},
        },
    }
    _reindex(tab["documentTab"]["body"]["content"])
    _apply_requests(tab, replace_requests)
    _apply_requests(tab, nesting_requests("tab", tab, paragraphs))
    _apply_requests(tab, disc_requests("tab", tab, paragraphs))
    _apply_requests(tab, blank_paragraph_requests("tab", tab))
    _apply_requests(tab, strip_spilled_bullets("tab", tab))
    return {
        "title": "April 2026 Board Meeting Minutes 20260412",
        "tabs": [tab],
    }


def _check(document: dict):
    return check_minutes_format(document, "Minutes")


class FormatCheckTests(unittest.TestCase):
    def test_clean_document_passes(self) -> None:
        report = _check(clean_document())
        self.assertEqual(report.findings, [])
        self.assertEqual(report.could_not_check, [])

    def test_plain_heading_named_style_is_the_copied_draft_drift(self) -> None:
        document = clean_document()
        heading = _first_heading(document)
        heading["paragraph"]["paragraphStyle"] = {"namedStyleType": "HEADING_3"}
        heading["paragraph"]["elements"] = [
            {"textRun": {"content": "Accept Minutes\n", "textStyle": {}}}
        ]
        report = _check(document)
        joined = "\n".join(report.findings)
        self.assertIn("heading font size", joined)
        self.assertIn("14pt", joined)
        self.assertIn("heading space above", joined)
        self.assertIn("16pt", joined)
        self.assertIn("heading space below", joined)
        self.assertIn("4pt", joined)

    def test_each_heading_rule_fails_alone(self) -> None:
        cases = (
            ("namedStyleType", "NORMAL_TEXT", "unexpected blank"),
            ("font", 14, "heading font size"),
            ("fontFamily", "Times New Roman", "heading font family"),
            ("bold", True, "heading bold"),
            ("color", BLACK, "heading color"),
            ("spaceAbove", 16, "heading space above"),
            ("spaceBelow", 4, "heading space below"),
            ("indentEnd", 0, "heading right indent"),
            ("glyph", False, "heading glyph bold"),
        )
        for field, value, needle in cases:
            document = clean_document()
            paragraph = _first_heading(document)["paragraph"]
            if field == "namedStyleType":
                paragraph["paragraphStyle"]["namedStyleType"] = value
            elif field == "font":
                paragraph["elements"][0]["textRun"]["textStyle"]["fontSize"] = _pt(value)
            elif field == "fontFamily":
                paragraph["elements"][0]["textRun"]["textStyle"]["weightedFontFamily"] = {
                    "fontFamily": value,
                    "weight": 400,
                }
            elif field == "bold":
                paragraph["elements"][0]["textRun"]["textStyle"]["bold"] = value
            elif field == "color":
                paragraph["elements"][0]["textRun"]["textStyle"]["foregroundColor"] = value
            elif field == "glyph":
                paragraph["bullet"]["textStyle"]["bold"] = value
            else:
                paragraph["paragraphStyle"][field] = _pt(value)
            report = _check(document)
            self.assertTrue(
                any(needle in finding for finding in report.findings),
                (field, report.findings),
            )

    def test_blank_rules(self) -> None:
        def blank_findings(report):
            return [
                finding
                for finding in report.findings
                if "blank" in finding or "empty paragraph" in finding
            ]

        with self.subTest("missing blank before heading"):
            document = clean_document()
            paragraphs = _minutes_paragraphs(document)
            heading_at = paragraphs.index(_first_heading(document))
            del paragraphs[heading_at - 1]
            report = _check(document)
            self.assertTrue(
                any("empty paragraphs before heading" in finding for finding in report.findings)
            )

        with self.subTest("blank after heading"):
            document = clean_document()
            paragraphs = _minutes_paragraphs(document)
            heading_at = paragraphs.index(_first_heading(document))
            paragraphs.insert(heading_at + 1, _blank())
            report = _check(document)
            found = blank_findings(report)
            self.assertEqual(len(found), 1, report.findings)
            self.assertIn("empty paragraph after heading", found[0])
            self.assertFalse(any("unexpected blank" in finding for finding in report.findings))

        with self.subTest("blank after presenter"):
            document = clean_document()
            paragraphs = _minutes_paragraphs(document)
            presenter_at = _find_index(paragraphs, "Presented by")
            paragraphs.insert(presenter_at + 1, _blank())
            report = _check(document)
            found = blank_findings(report)
            self.assertEqual(len(found), 1, report.findings)
            self.assertIn("empty paragraph after presenter", found[0])
            self.assertFalse(
                any("empty paragraph before motion" in finding for finding in report.findings)
            )

        with self.subTest("blank before motion"):
            document = clean_document()
            paragraphs = _minutes_paragraphs(document)
            hall_at = _find_index(paragraphs, "Jordan Hale said")
            paragraphs.insert(hall_at + 1, _blank())
            paragraphs.insert(
                hall_at + 2,
                _paragraph(
                    "Motion: Alex Rivera moves to book the hall. Jordan Hale seconds. Passed. Motion Passes.",
                    space_below=12,
                    indent_start=0,
                    indent_first=0,
                ),
            )
            report = _check(document)
            self.assertTrue(
                any("empty paragraph before motion" in finding for finding in report.findings)
            )

        with self.subTest("blank before In attendance"):
            document = clean_document()
            _minutes_paragraphs(document).insert(2, _blank())
            report = _check(document)
            self.assertEqual(report.findings, [])

        with self.subTest("unexpected blank before presenter"):
            document = clean_document()
            paragraphs = _minutes_paragraphs(document)
            intro_at = _find_index(paragraphs, "The board reviewed")
            paragraphs.insert(intro_at + 1, _blank())
            paragraphs.insert(intro_at + 2, _paragraph("Presented by Jordan Hale.", size=11))
            report = _check(document)
            found = blank_findings(report)
            self.assertEqual(len(found), 1, report.findings)
            self.assertIn("unexpected blank", found[0])
            self.assertIn("actual 1", found[0])

        with self.subTest("two blanks between headings"):
            document = clean_document()
            paragraphs = _minutes_paragraphs(document)
            old_business_at = _find_index(paragraphs, "Old Business")
            del paragraphs[old_business_at + 1]
            paragraphs.insert(old_business_at + 1, _blank())
            report = _check(document)
            found = blank_findings(report)
            self.assertEqual(len(found), 1, report.findings)
            self.assertIn("empty paragraphs before heading", found[0])
            self.assertIn("actual 2", found[0])

        with self.subTest("one trailing blank is the Docs terminal paragraph"):
            document = clean_document()
            _minutes_paragraphs(document).append(_blank())
            report = _check(document)
            self.assertFalse(
                any("unexpected blank" in finding for finding in report.findings),
                report.findings,
            )

        with self.subTest("two trailing blanks still fail"):
            document = clean_document()
            _minutes_paragraphs(document).append(_blank())
            _minutes_paragraphs(document).append(_blank())
            report = _check(document)
            self.assertTrue(
                any(
                    "unexpected blank" in finding and "actual 2" in finding
                    for finding in report.findings
                ),
                report.findings,
            )

        with self.subTest("two unexpected blanks reported once"):
            document = clean_document()
            paragraphs = _minutes_paragraphs(document)
            bullet_at = next(
                index
                for index, item in enumerate(paragraphs)
                if item["paragraph"].get("bullet", {}).get("listId") == "body"
            )
            paragraphs.insert(bullet_at, _blank())
            paragraphs.insert(bullet_at, _blank())
            report = _check(document)
            unexpected = [
                finding for finding in report.findings if "unexpected blank" in finding
            ]
            self.assertEqual(len(unexpected), 1, report.findings)
            self.assertIn("actual 2", unexpected[0])

        with self.subTest("unexpected blank before body bullet"):
            document = clean_document()
            paragraphs = _minutes_paragraphs(document)
            bullet_at = next(
                index
                for index, item in enumerate(paragraphs)
                if item["paragraph"].get("bullet", {}).get("listId") == "body"
            )
            paragraphs.insert(bullet_at, _blank())
            report = _check(document)
            self.assertTrue(
                any("unexpected blank" in finding for finding in report.findings),
                report.findings,
            )

    def test_attendance_body_motion_and_intro_rules_fail_alone(self) -> None:
        def mutate_attendance(document):
            _minutes_paragraphs(document)[2]["paragraph"]["elements"][0]["textRun"][
                "textStyle"
            ]["fontSize"] = _pt(11)

        def mutate_category(document):
            _minutes_paragraphs(document)[3]["paragraph"]["elements"][0]["textRun"][
                "textStyle"
            ]["bold"] = False

        def mutate_partial_category(document):
            officers = _minutes_paragraphs(document)[3]["paragraph"]
            officers["elements"] = [
                {
                    "textRun": {
                        "content": "O",
                        "textStyle": {"fontSize": _pt(12), "bold": True},
                    }
                },
                {
                    "textRun": {
                        "content": "fficers: Sam Ortiz\n",
                        "textStyle": {"fontSize": _pt(12), "bold": False},
                    }
                },
            ]

        def mutate_body_size(document):
            bullet = next(
                item
                for item in _minutes_paragraphs(document)
                if item["paragraph"].get("bullet", {}).get("listId") == "body"
            )
            bullet["paragraph"]["elements"][0]["textRun"]["textStyle"]["fontSize"] = _pt(12)

        def mutate_body_family(document):
            bullet = next(
                item
                for item in _minutes_paragraphs(document)
                if item["paragraph"].get("bullet", {}).get("listId") == "body"
            )
            bullet["paragraph"]["elements"][0]["textRun"]["textStyle"][
                "weightedFontFamily"
            ] = {"fontFamily": "Times New Roman", "weight": 400}

        def mutate_motion_space(document):
            motion = _minutes_paragraphs(document)[
                _find_index(_minutes_paragraphs(document), "Motion:")
            ]
            motion["paragraph"]["paragraphStyle"]["spaceBelow"] = _pt(0)

        def mutate_motion_indent(document):
            motion = _minutes_paragraphs(document)[
                _find_index(_minutes_paragraphs(document), "Motion:")
            ]
            motion["paragraph"]["paragraphStyle"]["indentStart"] = _pt(36)
            motion["paragraph"]["paragraphStyle"]["indentFirstLine"] = _pt(36)

        def mutate_motion_bullet(document):
            motion = _minutes_paragraphs(document)[
                _find_index(_minutes_paragraphs(document), "Motion:")
            ]
            motion["paragraph"]["bullet"] = {"listId": "body"}

        def mutate_none_bullet(document):
            none = _minutes_paragraphs(document)[
                _find_index(_minutes_paragraphs(document), "None.")
            ]
            none["paragraph"]["bullet"] = {"listId": "body"}

        def mutate_intro(document):
            paragraph = _minutes_paragraphs(document)[
                _find_index(_minutes_paragraphs(document), "The board reviewed")
            ]
            paragraph["paragraph"]["paragraphStyle"]["spaceBelow"] = _pt(0)

        def mutate_date(document):
            _minutes_paragraphs(document)[0]["paragraph"]["elements"][0]["textRun"][
                "textStyle"
            ]["fontSize"] = _pt(36)

        cases = (
            ("attendance size", mutate_attendance, "attendance font size"),
            ("category bold", mutate_category, "attendance category bold"),
            ("partial category bold", mutate_partial_category, "attendance category bold"),
            ("body size", mutate_body_size, "body font size"),
            ("body family", mutate_body_family, "body font family"),
            ("motion space", mutate_motion_space, "motion space after"),
            ("motion indent", mutate_motion_indent, "motion left indent"),
            ("motion bullet", mutate_motion_bullet, "motion list membership"),
            ("None. bullet", mutate_none_bullet, "None. list membership"),
            ("intro space", mutate_intro, "introductory space after"),
            ("date size", mutate_date, "date font size"),
        )
        for label, mutate, needle in cases:
            with self.subTest(label):
                document = clean_document()
                mutate(document)
                report = _check(document)
                self.assertTrue(
                    any(needle in finding for finding in report.findings),
                    (label, report.findings),
                )

    def test_non_pt_motion_indent_is_could_not_check(self) -> None:
        document = clean_document()
        motion = _minutes_paragraphs(document)[
            _find_index(_minutes_paragraphs(document), "Motion:")
        ]
        motion["paragraph"]["paragraphStyle"]["indentStart"] = {
            "magnitude": 36,
            "unit": "IN",
        }
        report = _check(document)
        self.assertTrue(
            any("motion left indent" in item for item in report.could_not_check),
            report.could_not_check,
        )
        self.assertFalse(
            any("motion left indent" in finding for finding in report.findings),
            report.findings,
        )

    def test_missing_named_styles_are_could_not_check(self) -> None:
        document = clean_document()
        heading = _first_heading(document)
        heading["paragraph"]["elements"][0]["textRun"]["textStyle"].pop("fontSize")
        document["tabs"][1]["documentTab"].pop("namedStyles")
        report = _check(document)
        self.assertTrue(report.could_not_check)
        self.assertIn("could not check", report.render())
        self.assertNotIn("every listed rule could be checked", report.render())

    def test_missing_tab_fails_the_check(self) -> None:
        with self.assertRaises(FormatCheckError):
            check_minutes_format(clean_document(), "Missing")
        with self.assertRaises(FormatCheckError):
            check_minutes_format(clean_document(), "minutes")
        body_only = {
            "title": "April 2026 Board Meeting Minutes 20260412",
            "body": {"content": clean_paragraphs()},
            "namedStyles": _named_styles(),
        }
        with self.assertRaises(FormatCheckError):
            check_minutes_format(body_only, "Minutes")

    def test_split_runs_do_not_multiply_heading_findings(self) -> None:
        document = clean_document()
        heading = _first_heading(document)
        heading["paragraph"]["elements"] = [
            {
                "textRun": {
                    "content": "Accept ",
                    "textStyle": {
                        "fontSize": _pt(14),
                        "bold": True,
                        "foregroundColor": BLACK,
                    },
                }
            },
            {
                "textRun": {
                    "content": "Minutes\n",
                    "textStyle": {
                        "fontSize": _pt(14),
                        "bold": True,
                        "foregroundColor": BLACK,
                    },
                }
            },
        ]
        report = _check(document)
        self.assertEqual(
            sum("heading font size" in finding for finding in report.findings),
            1,
            report.findings,
        )
        self.assertEqual(
            sum("heading bold" in finding for finding in report.findings),
            1,
            report.findings,
        )
        self.assertEqual(
            sum("heading color" in finding for finding in report.findings),
            1,
            report.findings,
        )

    def test_findings_do_not_echo_paragraph_text(self) -> None:
        document = clean_document()
        heading = _first_heading(document)
        heading["paragraph"]["elements"][0]["textRun"]["textStyle"]["fontSize"] = _pt(14)
        report = _check(document)
        joined = "\n".join(report.findings + report.could_not_check)
        self.assertIn("paragraph", joined)
        self.assertIn("section", joined)
        self.assertIn("(heading)", joined)
        self.assertNotIn("Accept Minutes", joined)
        self.assertNotIn("Jordan Hale", joined)

    def test_nested_minutes_tab_is_the_same_tab_the_writer_finds(self) -> None:
        child = clean_document()
        child_tab = child["tabs"][1]
        heading = _first_heading(child)
        heading["paragraph"]["elements"][0]["textRun"]["textStyle"]["fontSize"] = _pt(14)
        document = {
            "title": child["title"],
            "tabs": [
                {
                    "tabProperties": {"title": "Notes", "tabId": "tab-notes"},
                    "documentTab": child["tabs"][0]["documentTab"],
                    "childTabs": [child_tab],
                }
            ],
        }
        report = _check(document)
        self.assertTrue(
            any("heading font size" in finding and "14pt" in finding for finding in report.findings),
            report.findings,
        )

    def test_duplicate_minutes_tabs_are_refused(self) -> None:
        document = clean_document()
        document["tabs"].append(clean_document()["tabs"][1])
        with self.assertRaises(FormatCheckError) as caught:
            _check(document)
        self.assertIn("ambiguous", str(caught.exception))

    def test_heading_without_a_bullet_is_a_finding(self) -> None:
        document = clean_document()
        heading = _first_heading(document)
        heading["paragraph"].pop("bullet", None)
        report = _check(document)
        self.assertTrue(
            any("heading list" in finding for finding in report.findings),
            report.findings,
        )
        self.assertFalse(
            any("heading glyph bold" in item for item in report.could_not_check),
            report.could_not_check,
        )

    def test_writer_requests_and_rendered_output_agree(self) -> None:
        document = load_minutes_document(json.loads(SAMPLE.read_text(encoding="utf-8")))
        paragraphs = document_to_paragraphs(document)
        reqs = requests_for_replace("tab", 2, paragraphs)
        rendered = _document_from_writer_passes(paragraphs, reqs)
        report = _check(rendered)
        self.assertEqual(report.findings, [], report.findings)
        self.assertEqual(
            report.could_not_check,
            ["heading glyph bold, because the API read had no bullet or list text style"],
        )

    def test_lettered_subheading_blank_and_nesting_rules(self) -> None:
        document = clean_document()
        tab = document["tabs"][1]["documentTab"]
        tab["lists"]["committees"] = {
            "listProperties": {"nestingLevels": [{"glyphType": "UPPER_ALPHA"}]}
        }
        paragraphs = _minutes_paragraphs(document)
        hall_at = _find_index(paragraphs, "Hall Rental")
        paragraphs.insert(hall_at + 2, _blank())
        paragraphs.insert(
            hall_at + 3,
            _paragraph(
                "Events Committee",
                size=11,
                bullet={"listId": "committees", "nestingLevel": 0},
            ),
        )
        report = _check(document)
        self.assertFalse(
            any("lettered sub-heading" in finding for finding in report.findings),
            report.findings,
        )

        missing = clean_document()
        missing["tabs"][1]["documentTab"]["lists"]["committees"] = {
            "listProperties": {"nestingLevels": [{"glyphType": "UPPER_ALPHA"}]}
        }
        missing_paragraphs = _minutes_paragraphs(missing)
        hall_at = _find_index(missing_paragraphs, "Hall Rental")
        missing_paragraphs.insert(
            hall_at + 2,
            _paragraph(
                "Events Committee",
                size=11,
                bullet={"listId": "committees", "nestingLevel": 0},
            ),
        )
        missing_report = _check(missing)
        self.assertTrue(
            any(
                "empty paragraphs before lettered sub-heading" in finding
                for finding in missing_report.findings
            ),
            missing_report.findings,
        )

        skipped = clean_document()
        skipped_paragraphs = _minutes_paragraphs(skipped)
        bullet = next(
            item
            for item in skipped_paragraphs
            if item["paragraph"].get("bullet", {}).get("listId") == "body"
        )
        bullet["paragraph"]["bullet"]["nestingLevel"] = 2
        skipped_report = _check(skipped)
        self.assertTrue(
            any("bullet nesting" in finding for finding in skipped_report.findings),
            skipped_report.findings,
        )

    def test_paragraph_mark_bold_fills_absent_list_style(self) -> None:
        document = clean_document()
        heading = _first_heading(document)
        heading["paragraph"]["bullet"] = {"listId": "headings", "nestingLevel": 0}
        document["tabs"][1]["documentTab"]["lists"]["headings"] = {
            "listProperties": {"nestingLevels": [{}]}
        }
        heading["paragraph"]["elements"][0]["textRun"]["textStyle"]["bold"] = False
        # The heading text stays regular. Only the paragraph mark is bold.
        heading["paragraph"]["elements"].append(
            {"textRun": {"content": "\n", "textStyle": {"bold": True}}}
        )
        report = _check(document)
        self.assertFalse(
            any("heading glyph bold" in finding for finding in report.findings),
            report.findings,
        )

        mismatch = clean_document()
        heading = _first_heading(mismatch)
        heading["paragraph"]["bullet"]["textStyle"]["bold"] = False
        heading["paragraph"]["elements"].append(
            {"textRun": {"content": "\n", "textStyle": {"bold": True}}}
        )
        mismatch_report = _check(mismatch)
        self.assertTrue(
            any(
                "heading glyph bold mismatch" in finding
                for finding in mismatch_report.findings
            ),
            mismatch_report.findings,
        )

    def test_proofread_flags_mechanical_errors_without_quoting_text(self) -> None:
        document = clean_document()
        bullet = next(
            item
            for item in _minutes_paragraphs(document)
            if item["paragraph"].get("bullet", {}).get("listId") == "body"
        )
        bullet["paragraph"]["elements"][0]["textRun"]["content"] = (
            "Jordan Hale said  the hall hall rental is open.\n"
        )
        report = _check(document)
        joined = "\n".join(report.findings)
        self.assertIn("double space", joined)
        self.assertIn("repeated adjacent word", joined)
        self.assertIn("section", joined)
        self.assertNotIn("Jordan Hale", joined)
        self.assertNotIn("hall hall", joined)


if __name__ == "__main__":
    unittest.main()
