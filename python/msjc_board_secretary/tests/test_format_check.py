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
    HEADING_PARAGRAPH_STYLE,
    HEADING_TEXT_STYLE,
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


def _named_styles_for_writer() -> dict:
    styles = _named_styles()
    styles["styles"][0]["textStyle"]["fontSize"] = _pt(10)
    return styles


def _utf16_slice(text: str, start: int, end: int) -> str:
    encoded = text.encode("utf-16-le")
    return encoded[start * 2 : end * 2].decode("utf-16-le")


def _apply_text_style(
    paragraph: dict,
    paragraph_start: int,
    range_start: int,
    range_end: int,
    style: dict,
    fields: str,
) -> None:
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


def _reindex(content: list[dict]) -> None:
    cursor = 1
    for element in content:
        text = paragraph_text(element.get("paragraph") or {})
        element["startIndex"] = cursor
        element["endIndex"] = cursor + docs_len(text)
        cursor = element["endIndex"]


def _blank_paragraph() -> dict:
    return {
        "paragraph": {
            "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"},
            "elements": [{"textRun": {"content": "\n", "textStyle": {}}}],
        }
    }


def _insert_text(content: list[dict], index: int, text: str) -> None:
    _reindex(content)
    for position, element in enumerate(content):
        start = element["startIndex"]
        end = element["endIndex"]
        if not (start <= index < end or (index == end and position == len(content) - 1)):
            continue
        paragraph = element["paragraph"]
        current = paragraph_text(paragraph)
        offset = index - start
        if text == "\n" and offset == 0:
            content.insert(position, _blank_paragraph())
            _reindex(content)
            return
        if text != "\n" and offset == 0:
            first = (paragraph.get("elements") or [{}])[0]
            run = first.setdefault("textRun", {"content": "", "textStyle": {}})
            run["content"] = text + (run.get("content") or "")
            _reindex(content)
            return
        before = _utf16_slice(current, 0, offset)
        after = _utf16_slice(current, offset, docs_len(current))
        if text == "\n":
            paragraph["elements"] = [
                {"textRun": {"content": before + "\n", "textStyle": {}}}
            ]
            content.insert(
                position + 1,
                {
                    "paragraph": {
                        "paragraphStyle": dict(paragraph.get("paragraphStyle") or {}),
                        "elements": [
                            {"textRun": {"content": after, "textStyle": {}}}
                        ],
                    }
                },
            )
        else:
            paragraph["elements"] = [
                {"textRun": {"content": before + text + after, "textStyle": {}}}
            ]
        _reindex(content)
        return
    raise AssertionError(f"insert index {index} was outside the fake tab")


def _delete_range(content: list[dict], start: int, end: int) -> None:
    _reindex(content)
    kept = []
    for element in content:
        element_start = element["startIndex"]
        element_end = element["endIndex"]
        if element_end <= start or element_start >= end:
            kept.append(element)
            continue
        text = paragraph_text(element["paragraph"])
        local_start = max(start, element_start) - element_start
        local_end = min(end, element_end) - element_start
        remaining = _utf16_slice(text, 0, local_start) + _utf16_slice(
            text, local_end, docs_len(text)
        )
        if remaining:
            element["paragraph"]["elements"] = [
                {"textRun": {"content": remaining, "textStyle": {}}}
            ]
            kept.append(element)
    content[:] = kept
    _reindex(content)


def _apply_requests(tab: dict, requests: list[dict]) -> None:
    content = tab["documentTab"]["body"]["content"]
    for request in requests:
        if "insertText" in request:
            insert = request["insertText"]
            if not content:
                remaining = insert["text"]
                while remaining:
                    newline = remaining.find("\n")
                    chunk = remaining if newline < 0 else remaining[: newline + 1]
                    content.append(
                        {
                            "paragraph": {
                                "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"},
                                "elements": [
                                    {"textRun": {"content": chunk, "textStyle": {}}}
                                ],
                            }
                        }
                    )
                    remaining = "" if newline < 0 else remaining[newline + 1 :]
                _reindex(content)
            else:
                _insert_text(content, insert["location"]["index"], insert["text"])
        elif "deleteContentRange" in request:
            delete = request["deleteContentRange"]["range"]
            _delete_range(content, delete["startIndex"], delete["endIndex"])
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


def _document_from_writer_passes(paragraphs, replace_requests: list[dict]) -> dict:
    tab = {
        "tabProperties": {"title": "Minutes", "tabId": "tab"},
        "documentTab": {
            "namedStyles": _named_styles_for_writer(),
            "body": {"content": []},
        },
    }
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
        heading = next(
            item
            for item in _minutes_paragraphs(document)
            if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
            == "HEADING_3"
        )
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
            ("bold", True, "heading bold"),
            ("color", BLACK, "heading color"),
            ("spaceAbove", 16, "heading space above"),
            ("spaceBelow", 4, "heading space below"),
            ("indentEnd", 0, "heading right indent"),
            ("glyph", False, "heading glyph bold"),
        )
        for field, value, needle in cases:
            document = clean_document()
            heading = next(
                item
                for item in _minutes_paragraphs(document)
                if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
                == "HEADING_3"
            )
            paragraph = heading["paragraph"]
            if field == "namedStyleType":
                paragraph["paragraphStyle"]["namedStyleType"] = value
            elif field == "font":
                paragraph["elements"][0]["textRun"]["textStyle"]["fontSize"] = _pt(value)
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

    def test_blank_rules_fail_alone(self) -> None:
        missing_before = clean_document()
        paragraphs = _minutes_paragraphs(missing_before)
        heading_at = next(
            i
            for i, item in enumerate(paragraphs)
            if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
            == "HEADING_3"
        )
        del paragraphs[heading_at - 1]
        report = _check(missing_before)
        self.assertTrue(
            any("empty paragraphs before heading" in finding for finding in report.findings)
        )

        after_heading = clean_document()
        paragraphs = _minutes_paragraphs(after_heading)
        heading_at = next(
            i
            for i, item in enumerate(paragraphs)
            if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
            == "HEADING_3"
        )
        paragraphs.insert(heading_at + 1, _blank())
        report = _check(after_heading)
        self.assertTrue(
            any("empty paragraph after heading" in finding for finding in report.findings)
        )

        after_presenter = clean_document()
        paragraphs = _minutes_paragraphs(after_presenter)
        presenter_at = next(
            i
            for i, item in enumerate(paragraphs)
            if "".join(
                (element.get("textRun") or {}).get("content") or ""
                for element in item["paragraph"].get("elements") or []
            ).startswith("Presented by")
        )
        paragraphs.insert(presenter_at + 1, _blank())
        report = _check(after_presenter)
        self.assertTrue(
            any("empty paragraph after presenter" in finding for finding in report.findings)
        )

        before_motion = clean_document()
        paragraphs = _minutes_paragraphs(before_motion)
        hall_motion = None
        for i, item in enumerate(paragraphs):
            text = "".join(
                (element.get("textRun") or {}).get("content") or ""
                for element in item["paragraph"].get("elements") or []
            )
            if text.startswith("Jordan Hale said"):
                hall_motion = i
        self.assertIsNotNone(hall_motion)
        paragraphs.insert(hall_motion + 1, _blank())
        paragraphs.insert(
            hall_motion + 2,
            _paragraph(
                "Motion: Alex Rivera moves to book the hall. Jordan Hale seconds. Passed. Motion Passes.",
                space_below=12,
                indent_start=0,
                indent_first=0,
            ),
        )
        report = _check(before_motion)
        self.assertTrue(
            any("empty paragraph before motion" in finding for finding in report.findings)
        )

    def test_attendance_body_motion_and_intro_rules_fail_alone(self) -> None:
        attendance = clean_document()
        label = _minutes_paragraphs(attendance)[2]["paragraph"]
        label["elements"][0]["textRun"]["textStyle"]["fontSize"] = _pt(11)
        report = _check(attendance)
        self.assertTrue(any("attendance font size" in finding for finding in report.findings))

        category = clean_document()
        officers = _minutes_paragraphs(category)[3]["paragraph"]
        officers["elements"][0]["textRun"]["textStyle"]["bold"] = False
        report = _check(category)
        self.assertTrue(
            any("attendance category bold" in finding for finding in report.findings)
        )

        body = clean_document()
        bullet = next(
            item
            for item in _minutes_paragraphs(body)
            if item["paragraph"].get("bullet", {}).get("listId") == "body"
        )
        bullet["paragraph"]["elements"][0]["textRun"]["textStyle"]["fontSize"] = _pt(12)
        report = _check(body)
        self.assertTrue(any("body font size" in finding for finding in report.findings))

        motion_space = clean_document()
        motion = next(
            item
            for item in _minutes_paragraphs(motion_space)
            if "".join(
                (element.get("textRun") or {}).get("content") or ""
                for element in item["paragraph"].get("elements") or []
            ).startswith("Motion:")
        )
        motion["paragraph"]["paragraphStyle"]["spaceBelow"] = _pt(0)
        report = _check(motion_space)
        self.assertTrue(any("motion space after" in finding for finding in report.findings))

        motion_indent = clean_document()
        motion = next(
            item
            for item in _minutes_paragraphs(motion_indent)
            if "".join(
                (element.get("textRun") or {}).get("content") or ""
                for element in item["paragraph"].get("elements") or []
            ).startswith("Motion:")
        )
        motion["paragraph"]["paragraphStyle"]["indentStart"] = _pt(36)
        motion["paragraph"]["paragraphStyle"]["indentFirstLine"] = _pt(36)
        report = _check(motion_indent)
        joined = "\n".join(report.findings)
        self.assertIn("motion left indent", joined)
        self.assertIn("36pt", joined)
        self.assertIn("motion first-line indent", joined)

        intro = clean_document()
        paragraph = next(
            item
            for item in _minutes_paragraphs(intro)
            if "".join(
                (element.get("textRun") or {}).get("content") or ""
                for element in item["paragraph"].get("elements") or []
            ).startswith("The board reviewed")
        )
        paragraph["paragraph"]["paragraphStyle"]["spaceBelow"] = _pt(0)
        report = _check(intro)
        self.assertTrue(
            any("introductory space after" in finding for finding in report.findings)
        )

    def test_inherited_heading_size_is_resolved_from_named_style(self) -> None:
        document = clean_document()
        heading = next(
            item
            for item in _minutes_paragraphs(document)
            if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
            == "HEADING_3"
        )
        heading["paragraph"]["elements"][0]["textRun"]["textStyle"].pop("fontSize")
        report = _check(document)
        self.assertTrue(
            any(
                "heading font size" in finding and "14pt" in finding
                for finding in report.findings
            )
        )

    def test_missing_named_styles_are_could_not_check(self) -> None:
        document = clean_document()
        heading = next(
            item
            for item in _minutes_paragraphs(document)
            if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
            == "HEADING_3"
        )
        heading["paragraph"]["elements"][0]["textRun"]["textStyle"].pop("fontSize")
        document["tabs"][1]["documentTab"].pop("namedStyles")
        report = _check(document)
        self.assertTrue(report.could_not_check)
        self.assertIn("could not check", report.render())
        self.assertNotIn("every listed rule could be checked", report.render())

    def test_missing_tab_fails_the_check(self) -> None:
        with self.assertRaises(FormatCheckError):
            check_minutes_format(clean_document(), "Missing")

    def test_omitted_zero_magnitude_is_zero_spacing(self) -> None:
        document = clean_document()
        heading = next(
            item
            for item in _minutes_paragraphs(document)
            if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
            == "HEADING_3"
        )
        heading["paragraph"]["paragraphStyle"]["spaceAbove"] = {"unit": "PT"}
        heading["paragraph"]["paragraphStyle"]["spaceBelow"] = {"unit": "PT"}
        report = _check(document)
        self.assertEqual(report.findings, [])
        self.assertFalse(
            any("heading space" in item for item in report.could_not_check),
            report.could_not_check,
        )

    def test_blank_after_heading_is_not_reported_as_a_missing_heading(self) -> None:
        document = clean_document()
        paragraphs = _minutes_paragraphs(document)
        heading_at = next(
            i
            for i, item in enumerate(paragraphs)
            if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
            == "HEADING_3"
        )
        paragraphs.insert(heading_at + 1, _blank())
        report = _check(document)
        joined = "\n".join(report.findings)
        self.assertIn("empty paragraph after heading", joined)
        self.assertNotIn("expected HEADING_3", joined)
        self.assertEqual(
            sum("empty paragraph after heading" in finding for finding in report.findings),
            1,
        )
        self.assertFalse(any("unexpected blank" in finding for finding in report.findings))

        attendance = clean_document()
        paragraphs = _minutes_paragraphs(attendance)
        paragraphs.insert(2, _blank())
        report = _check(attendance)
        joined = "\n".join(report.findings)
        self.assertNotIn("In attendance:", joined)
        self.assertNotIn("expected HEADING_3", joined)

        unexpected = clean_document()
        paragraphs = _minutes_paragraphs(unexpected)
        bullet_at = next(
            i
            for i, item in enumerate(paragraphs)
            if item["paragraph"].get("bullet", {}).get("listId") == "body"
        )
        paragraphs.insert(bullet_at, _blank())
        report = _check(unexpected)
        self.assertTrue(
            any("unexpected blank" in finding for finding in report.findings),
            report.findings,
        )
        self.assertFalse(
            any("expected HEADING_3" in finding for finding in report.findings)
        )

    def test_blank_runs_are_reported_once_with_the_measured_length(self) -> None:
        body_then_presenter = clean_document()
        paragraphs = _minutes_paragraphs(body_then_presenter)
        intro_at = next(
            i
            for i, item in enumerate(paragraphs)
            if "".join(
                (element.get("textRun") or {}).get("content") or ""
                for element in item["paragraph"].get("elements") or []
            ).startswith("The board reviewed")
        )
        paragraphs.insert(intro_at + 1, _blank())
        paragraphs.insert(intro_at + 2, _paragraph("Presented by Jordan Hale.", size=11))
        report = _check(body_then_presenter)
        blank_findings = [
            finding
            for finding in report.findings
            if "blank" in finding or "empty paragraph" in finding
        ]
        self.assertEqual(len(blank_findings), 1, report.findings)
        self.assertIn("unexpected blank", blank_findings[0])
        self.assertIn("actual 1", blank_findings[0])

        presenter_then_motion = clean_document()
        paragraphs = _minutes_paragraphs(presenter_then_motion)
        presenter_at = next(
            i
            for i, item in enumerate(paragraphs)
            if "".join(
                (element.get("textRun") or {}).get("content") or ""
                for element in item["paragraph"].get("elements") or []
            ).startswith("Presented by")
        )
        paragraphs.insert(presenter_at + 1, _blank())
        report = _check(presenter_then_motion)
        blank_findings = [
            finding
            for finding in report.findings
            if "blank" in finding or "empty paragraph" in finding
        ]
        self.assertEqual(len(blank_findings), 1, report.findings)
        self.assertIn("empty paragraph after presenter", blank_findings[0])
        self.assertFalse(
            any("empty paragraph before motion" in finding for finding in report.findings)
        )

        two_blanks_between_headings = clean_document()
        paragraphs = _minutes_paragraphs(two_blanks_between_headings)
        old_business_at = next(
            i
            for i, item in enumerate(paragraphs)
            if "".join(
                (element.get("textRun") or {}).get("content") or ""
                for element in item["paragraph"].get("elements") or []
            ).startswith("Old Business")
        )
        del paragraphs[old_business_at + 1]
        paragraphs.insert(old_business_at + 1, _blank())
        report = _check(two_blanks_between_headings)
        blank_findings = [
            finding
            for finding in report.findings
            if "blank" in finding or "empty paragraph" in finding
        ]
        self.assertEqual(len(blank_findings), 1, report.findings)
        self.assertIn("empty paragraphs before heading", blank_findings[0])
        self.assertIn("actual 2", blank_findings[0])

        trailing = clean_document()
        _minutes_paragraphs(trailing).append(_blank())
        report = _check(trailing)
        self.assertTrue(
            any(
                "unexpected blank" in finding and "actual 1" in finding
                for finding in report.findings
            ),
            report.findings,
        )

        two_unexpected = clean_document()
        paragraphs = _minutes_paragraphs(two_unexpected)
        bullet_at = next(
            i
            for i, item in enumerate(paragraphs)
            if item["paragraph"].get("bullet", {}).get("listId") == "body"
        )
        paragraphs.insert(bullet_at, _blank())
        paragraphs.insert(bullet_at, _blank())
        report = _check(two_unexpected)
        unexpected = [
            finding for finding in report.findings if "unexpected blank" in finding
        ]
        self.assertEqual(len(unexpected), 1, report.findings)
        self.assertIn("actual 2", unexpected[0])

    def test_split_runs_do_not_multiply_heading_findings(self) -> None:
        document = clean_document()
        heading = next(
            item
            for item in _minutes_paragraphs(document)
            if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
            == "HEADING_3"
        )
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

    def test_wrong_font_family_is_a_finding(self) -> None:
        document = clean_document()
        heading = next(
            item
            for item in _minutes_paragraphs(document)
            if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
            == "HEADING_3"
        )
        heading["paragraph"]["elements"][0]["textRun"]["textStyle"][
            "weightedFontFamily"
        ] = {"fontFamily": "Times New Roman", "weight": 400}
        report = _check(document)
        self.assertTrue(
            any(
                "heading font family" in finding and "Times New Roman" in finding
                for finding in report.findings
            ),
            report.findings,
        )

        body = clean_document()
        bullet = next(
            item
            for item in _minutes_paragraphs(body)
            if item["paragraph"].get("bullet", {}).get("listId") == "body"
        )
        bullet["paragraph"]["elements"][0]["textRun"]["textStyle"][
            "weightedFontFamily"
        ] = {"fontFamily": "Times New Roman", "weight": 400}
        report = _check(body)
        self.assertTrue(
            any("body font family" in finding for finding in report.findings),
            report.findings,
        )

    def test_findings_do_not_echo_paragraph_text(self) -> None:
        document = clean_document()
        heading = next(
            item
            for item in _minutes_paragraphs(document)
            if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
            == "HEADING_3"
        )
        heading["paragraph"]["elements"][0]["textRun"]["textStyle"]["fontSize"] = _pt(14)
        report = _check(document)
        joined = "\n".join(report.findings + report.could_not_check)
        self.assertIn("paragraph", joined)
        self.assertIn("(heading)", joined)
        self.assertNotIn("Accept Minutes", joined)
        self.assertNotIn("Jordan Hale", joined)

    def test_nested_minutes_tab_is_the_same_tab_the_writer_finds(self) -> None:
        child = clean_document()
        child_tab = child["tabs"][1]
        heading = next(
            item
            for item in child_tab["documentTab"]["body"]["content"]
            if (item["paragraph"].get("paragraphStyle") or {}).get("namedStyleType")
            == "HEADING_3"
        )
        heading["paragraph"]["elements"][0]["textRun"]["textStyle"]["fontSize"] = _pt(14)
        document = {
            "title": child["title"],
            "tabs": [
                {
                    "tabProperties": {"title": "Notes", "tabId": "tab-notes"},
                    "documentTab": child["tabs"][0]["documentTab"],
                    "childTabs": [child_tab],
                },
                {
                    "tabProperties": {"title": "Minutes", "tabId": "tab-top"},
                    "documentTab": clean_document()["tabs"][1]["documentTab"],
                },
            ],
        }
        report = _check(document)
        self.assertTrue(
            any("heading font size" in finding and "14pt" in finding for finding in report.findings),
            report.findings,
        )

    def test_writer_requests_and_rendered_output_agree(self) -> None:
        document = load_minutes_document(json.loads(SAMPLE.read_text(encoding="utf-8")))
        paragraphs = document_to_paragraphs(document)
        reqs = requests_for_replace("tab", 2, paragraphs)
        heading_text = [
            req["updateTextStyle"]["textStyle"]
            for req in reqs
            if req.get("updateTextStyle", {}).get("fields")
            == "bold,fontSize,weightedFontFamily,foregroundColor"
        ]
        self.assertTrue(heading_text)
        self.assertEqual(heading_text[0], HEADING_TEXT_STYLE)
        heading_paragraphs = [
            req["updateParagraphStyle"]["paragraphStyle"]
            for req in reqs
            if req.get("updateParagraphStyle", {}).get("paragraphStyle", {}).get(
                "namedStyleType"
            )
            == "HEADING_3"
        ]
        self.assertTrue(heading_paragraphs)
        self.assertEqual(heading_paragraphs[0], HEADING_PARAGRAPH_STYLE)

        rendered = _document_from_writer_passes(paragraphs, reqs)
        report = _check(rendered)
        self.assertEqual(report.findings, [], report.findings)


if __name__ == "__main__":
    unittest.main()
