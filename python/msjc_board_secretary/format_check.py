"""Read-only format check for a Minutes tab as documents.get returns it.

The checker never writes, and it never reads the Notes tab. Departures are
reported; they do not undo a write.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .format_spec import (
    ATTENDANCE_FONT_SIZE_PT,
    ATTENDANCE_LABEL,
    BODY_FONT_SIZE_PT,
    COLOR_TOLERANCE,
    FONT_SIZE_TOLERANCE_PT,
    HEADING_BOLD,
    HEADING_COLOR_HEX,
    HEADING_COLOR_RGB,
    HEADING_FONT_SIZE_PT,
    HEADING_GLYPH_BOLD,
    HEADING_INDENT_END_PT,
    HEADING_NAMED_STYLE,
    HEADING_SPACE_ABOVE_PT,
    HEADING_SPACE_BELOW_PT,
    INTRO_SPACE_BELOW_PT,
    MOTION_INDENT_FIRST_LINE_PT,
    MOTION_INDENT_START_PT,
    MOTION_SPACE_BELOW_PT,
)

CHECKED_RULES = (
    "heading named style, size, weight, color, spacing, and right indent",
    "one empty paragraph before each heading",
    "no empty paragraph after a heading or presenter line",
    "no empty paragraph before a motion that follows discussion",
    "attendance size and bold category labels",
    "body and bullet size",
    "motion left margin and space after",
    "introductory paragraph directly under a heading with space after",
    "heading glyph bold, when the API returns that style",
)


@dataclass
class FormatReport:
    checked: tuple[str, ...] = CHECKED_RULES
    findings: list[str] = field(default_factory=list)
    could_not_check: list[str] = field(default_factory=list)

    def render(self) -> str:
        lines = [
            "format check: checked " + "; ".join(self.checked),
        ]
        if self.findings:
            lines.append(f"format check: {len(self.findings)} departure(s)")
            lines.extend("- " + finding for finding in self.findings)
        else:
            lines.append("format check: no departures in the rules that could be checked")
        if self.could_not_check:
            lines.append("format check: could not check:")
            lines.extend("- " + item for item in self.could_not_check)
        else:
            lines.append("format check: every listed rule could be checked")
        return "\n".join(lines)


class FormatCheckError(ValueError):
    """Raised when the tab cannot be read well enough to check."""


def _tab_document(document: dict[str, Any], output_tab: str) -> dict[str, Any]:
    tabs = document.get("tabs")
    if tabs:
        wanted = output_tab.strip().lower()
        stack = list(tabs)
        while stack:
            tab = stack.pop(0)
            title = str((tab.get("tabProperties") or {}).get("title") or "")
            if title.strip().lower() == wanted:
                return tab.get("documentTab") or {}
            stack.extend(tab.get("childTabs") or [])
        raise FormatCheckError(f"output tab {output_tab!r} was not in the document read")
    body = document.get("body")
    if body:
        return document
    raise FormatCheckError("document read had no tabs and no body")


def _named_styles(document_tab: dict[str, Any]) -> dict[str, dict[str, Any]]:
    styles = {}
    for style in (document_tab.get("namedStyles") or {}).get("styles") or []:
        name = style.get("namedStyleType")
        if name:
            styles[str(name)] = style
    return styles


def _dimension_pt(value: Any) -> float | None:
    if not isinstance(value, dict) or "magnitude" not in value:
        return None
    magnitude = float(value["magnitude"])
    unit = value.get("unit") or "PT"
    if unit == "PT":
        return magnitude
    return None


def _near(actual: float, expected: float, tolerance: float = FONT_SIZE_TOLERANCE_PT) -> bool:
    return abs(actual - expected) <= tolerance


def _rgb(color: Any) -> tuple[float, float, float] | None:
    rgb = ((color or {}).get("color") or {}).get("rgbColor")
    if not isinstance(rgb, dict):
        return None
    return (
        float(rgb.get("red") or 0),
        float(rgb.get("green") or 0),
        float(rgb.get("blue") or 0),
    )


def _paragraph_text(paragraph: dict[str, Any]) -> str:
    chunks = []
    for element in paragraph.get("elements") or []:
        chunks.append((element.get("textRun") or {}).get("content") or "")
    return "".join(chunks).rstrip("\n")


def _runs(paragraph: dict[str, Any]) -> list[dict[str, Any]]:
    found = []
    for element in paragraph.get("elements") or []:
        run = element.get("textRun")
        if not run:
            continue
        content = run.get("content") or ""
        if content in {"", "\n"}:
            continue
        found.append(run)
    return found


def _style_maps(
    named_styles: dict[str, dict[str, Any]], named_style_type: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    named = named_styles.get(named_style_type) or {}
    return named.get("paragraphStyle") or {}, named.get("textStyle") or {}


def _resolved_paragraph_value(
    paragraph_style: dict[str, Any],
    named_paragraph: dict[str, Any],
    field_name: str,
) -> tuple[float | None, str]:
    if field_name in paragraph_style:
        value = _dimension_pt(paragraph_style.get(field_name))
        return value, "paragraph"
    if field_name in named_paragraph:
        value = _dimension_pt(named_paragraph.get(field_name))
        return value, "named style"
    return None, "missing"


def _resolved_text_value(
    run_style: dict[str, Any],
    named_text: dict[str, Any],
    field_name: str,
) -> tuple[Any, str]:
    if field_name in run_style:
        return run_style.get(field_name), "run"
    if field_name in named_text:
        return named_text.get(field_name), "named style"
    return None, "missing"


def _label(index: int, text: str) -> str:
    shown = text.strip() or "(empty paragraph)"
    if len(shown) > 60:
        shown = shown[:57] + "..."
    return f"paragraph {index} {shown!r}"


def _finding(index: int, text: str, rule: str, expected: str, actual: str) -> str:
    return f"{_label(index, text)}: {rule}: expected {expected}, actual {actual}"


def _is_presenter(text: str) -> bool:
    return text.startswith("Presented by ")


def _is_motion(text: str) -> bool:
    return text.startswith("Motion:")


def check_minutes_format(document: dict[str, Any], output_tab: str) -> FormatReport:
    """Compare one output tab with the accepted minutes format."""
    document_tab = _tab_document(document, output_tab)
    content = (document_tab.get("body") or {}).get("content") or []
    paragraphs = [element.get("paragraph") for element in content if element.get("paragraph")]
    if not paragraphs:
        raise FormatCheckError("output tab had no paragraphs")

    named_styles = _named_styles(document_tab)
    if not named_styles and document.get("namedStyles"):
        named_styles = _named_styles(document)
    lists = document_tab.get("lists") or document.get("lists") or {}

    report = FormatReport()
    if not named_styles:
        report.could_not_check.append(
            "inherited named-style values, because the document read had no namedStyles"
        )

    parsed: list[dict[str, Any]] = []
    for paragraph in paragraphs:
        text = _paragraph_text(paragraph)
        parsed.append(
            {
                "text": text,
                "empty": not text.strip(),
                "style": paragraph.get("paragraphStyle") or {},
                "bullet": paragraph.get("bullet"),
                "runs": _runs(paragraph),
                "raw": paragraph,
            }
        )

    attendance_indexes = _attendance_indexes(parsed)
    heading_seen = False
    glyph_flag = {"value": False}
    body_started = False

    for index, item in enumerate(parsed):
        text = item["text"]
        style = item["style"]
        named_type = style.get("namedStyleType") or "NORMAL_TEXT"
        named_paragraph, named_text = _style_maps(named_styles, named_type)
        if text.strip() == ATTENDANCE_LABEL or named_type == HEADING_NAMED_STYLE:
            body_started = True

        if (
            index > 0
            and parsed[index - 1]["empty"]
            and not item["empty"]
            and named_type != HEADING_NAMED_STYLE
            and not _is_motion(text)
            and not _is_presenter(text)
        ):
            report.findings.append(
                _finding(
                    index,
                    text,
                    "heading named style",
                    HEADING_NAMED_STYLE,
                    named_type,
                )
            )

        if named_type == HEADING_NAMED_STYLE:
            heading_seen = True
            _check_heading(
                report,
                index,
                item,
                named_paragraph,
                named_text,
                lists,
                glyph_flag,
            )
            _check_blank_before_heading(report, parsed, index)
            _check_no_blank_after(report, parsed, index, "heading")
            continue

        if item["empty"] or not body_started:
            continue

        if index in attendance_indexes:
            _check_attendance(report, index, item, named_text)
            continue

        if _is_motion(text):
            _check_motion(report, index, item, named_paragraph)
            _check_no_blank_before_motion(report, parsed, index)
            continue

        if _is_presenter(text):
            _check_body_size(report, index, item, named_text, "presenter")
            _check_presenter_blank(report, parsed, index)
            continue

        _check_body_size(report, index, item, named_text, "body")
        if _is_intro_paragraph(parsed, index):
            _check_intro(report, index, item, named_paragraph)

    if not heading_seen:
        report.findings.append(
            "document: heading named style: expected at least one HEADING_3, actual none"
        )
    return report


def _attendance_indexes(parsed: list[dict[str, Any]]) -> set[int]:
    indexes: set[int] = set()
    in_block = False
    for index, item in enumerate(parsed):
        text = item["text"].strip()
        named = (item["style"].get("namedStyleType") or "NORMAL_TEXT")
        if text == ATTENDANCE_LABEL:
            in_block = True
            indexes.add(index)
            continue
        if not in_block:
            continue
        if named == HEADING_NAMED_STYLE or _is_motion(text) or _is_presenter(text):
            break
        if item["empty"]:
            break
        if item["bullet"] is not None:
            indexes.add(index)
            continue
        break
    return indexes


def _check_heading(
    report: FormatReport,
    index: int,
    item: dict[str, Any],
    named_paragraph: dict[str, Any],
    named_text: dict[str, Any],
    lists: dict[str, Any],
    glyph_flag: dict[str, bool],
) -> None:
    text = item["text"]
    style = item["style"]
    for field_name, expected, rule in (
        ("spaceAbove", HEADING_SPACE_ABOVE_PT, "heading space above"),
        ("spaceBelow", HEADING_SPACE_BELOW_PT, "heading space below"),
        ("indentEnd", HEADING_INDENT_END_PT, "heading right indent"),
    ):
        actual, source = _resolved_paragraph_value(style, named_paragraph, field_name)
        if actual is None:
            report.could_not_check.append(
                f"{_label(index, text)}: {rule} ({source})"
            )
            continue
        if not _near(actual, expected):
            report.findings.append(
                _finding(index, text, rule, f"{expected:g}pt", f"{actual:g}pt")
            )

    runs = item["runs"]
    if not runs:
        report.could_not_check.append(f"{_label(index, text)}: heading text style")
    for run in runs:
        run_style = run.get("textStyle") or {}
        size_value, size_source = _resolved_text_value(run_style, named_text, "fontSize")
        size = _dimension_pt(size_value) if isinstance(size_value, dict) else None
        if size is None:
            report.could_not_check.append(
                f"{_label(index, text)}: heading font size ({size_source})"
            )
        elif not _near(size, HEADING_FONT_SIZE_PT):
            report.findings.append(
                _finding(
                    index,
                    text,
                    "heading font size",
                    f"{HEADING_FONT_SIZE_PT:g}pt",
                    f"{size:g}pt",
                )
            )
        bold_value, bold_source = _resolved_text_value(run_style, named_text, "bold")
        if bold_source == "missing":
            bold = False
        else:
            bold = bool(bold_value)
        if bold != HEADING_BOLD:
            report.findings.append(
                _finding(index, text, "heading bold", str(HEADING_BOLD), str(bold))
            )
        color_value, color_source = _resolved_text_value(
            run_style, named_text, "foregroundColor"
        )
        rgb = _rgb(color_value) if color_value else None
        if rgb is None:
            report.could_not_check.append(
                f"{_label(index, text)}: heading color ({color_source})"
            )
        elif not _color_matches(rgb):
            report.findings.append(
                _finding(
                    index,
                    text,
                    "heading color",
                    HEADING_COLOR_HEX,
                    _hex(rgb),
                )
            )

    glyph_bold = _glyph_bold(item, lists)
    if glyph_bold is None:
        if not glyph_flag["value"]:
            report.could_not_check.append(
                "heading glyph bold, because the API read had no bullet or list text style"
            )
            glyph_flag["value"] = True
    elif glyph_bold != HEADING_GLYPH_BOLD:
        report.findings.append(
            _finding(
                index,
                text,
                "heading glyph bold",
                str(HEADING_GLYPH_BOLD),
                str(glyph_bold),
            )
        )


def _glyph_bold(item: dict[str, Any], lists: dict[str, Any]) -> bool | None:
    bullet = item.get("bullet") or {}
    bullet_style = bullet.get("textStyle") or {}
    if "bold" in bullet_style:
        return bool(bullet_style["bold"])
    list_id = bullet.get("listId")
    nesting = int(bullet.get("nestingLevel") or 0)
    levels = ((lists.get(list_id) or {}).get("listProperties") or {}).get("nestingLevels") or []
    if 0 <= nesting < len(levels) and "bold" in (levels[nesting].get("textStyle") or {}):
        return bool(levels[nesting]["textStyle"]["bold"])
    return None


def _color_matches(rgb: tuple[float, float, float]) -> bool:
    expected = (
        HEADING_COLOR_RGB["red"],
        HEADING_COLOR_RGB["green"],
        HEADING_COLOR_RGB["blue"],
    )
    return all(abs(actual - want) <= COLOR_TOLERANCE for actual, want in zip(rgb, expected))


def _hex(rgb: tuple[float, float, float]) -> str:
    return "#{:02x}{:02x}{:02x}".format(
        *(max(0, min(255, round(channel * 255))) for channel in rgb)
    )


def _check_blank_before_heading(
    report: FormatReport, parsed: list[dict[str, Any]], index: int
) -> None:
    text = parsed[index]["text"]
    empty_before = 0
    cursor = index - 1
    while cursor >= 0 and parsed[cursor]["empty"]:
        empty_before += 1
        cursor -= 1
    if empty_before != 1:
        report.findings.append(
            _finding(
                index,
                text,
                "empty paragraphs before heading",
                "1",
                str(empty_before),
            )
        )


def _check_no_blank_after(
    report: FormatReport, parsed: list[dict[str, Any]], index: int, kind: str
) -> None:
    if index + 1 >= len(parsed) or not parsed[index + 1]["empty"]:
        return
    # A heading or presenter with nothing under it is followed by the blank
    # that belongs before the next heading.
    if _blank_then_heading(parsed, index + 1):
        empty_before_next = 0
        cursor = index + 1
        while cursor < len(parsed) and parsed[cursor]["empty"]:
            empty_before_next += 1
            cursor += 1
        if empty_before_next == 1:
            return
    report.findings.append(
        _finding(
            index,
            parsed[index]["text"],
            f"empty paragraph after {kind}",
            "none",
            "1",
        )
    )


def _blank_then_heading(parsed: list[dict[str, Any]], blank_index: int) -> bool:
    cursor = blank_index
    while cursor < len(parsed) and parsed[cursor]["empty"]:
        cursor += 1
    if cursor >= len(parsed):
        return False
    return (parsed[cursor]["style"].get("namedStyleType") or "") == HEADING_NAMED_STYLE


def _check_presenter_blank(
    report: FormatReport, parsed: list[dict[str, Any]], index: int
) -> None:
    _check_no_blank_after(report, parsed, index, "presenter")


def _check_attendance(
    report: FormatReport,
    index: int,
    item: dict[str, Any],
    named_text: dict[str, Any],
) -> None:
    text = item["text"]
    runs = item["runs"]
    if not runs:
        report.could_not_check.append(f"{_label(index, text)}: attendance font size")
        return
    for run in runs:
        run_style = run.get("textStyle") or {}
        size_value, size_source = _resolved_text_value(run_style, named_text, "fontSize")
        size = _dimension_pt(size_value) if isinstance(size_value, dict) else None
        if size is None:
            report.could_not_check.append(
                f"{_label(index, text)}: attendance font size ({size_source})"
            )
        elif not _near(size, ATTENDANCE_FONT_SIZE_PT):
            report.findings.append(
                _finding(
                    index,
                    text,
                    "attendance font size",
                    f"{ATTENDANCE_FONT_SIZE_PT:g}pt",
                    f"{size:g}pt",
                )
            )
    if item["bullet"] is not None and ":" in text:
        label_run = runs[0]
        bold_value, bold_source = _resolved_text_value(
            label_run.get("textStyle") or {}, named_text, "bold"
        )
        bold = False if bold_source == "missing" else bool(bold_value)
        if not bold:
            report.findings.append(
                _finding(index, text, "attendance category bold", "True", "False")
            )


def _check_body_size(
    report: FormatReport,
    index: int,
    item: dict[str, Any],
    named_text: dict[str, Any],
    kind: str,
) -> None:
    text = item["text"]
    runs = item["runs"]
    if not runs:
        report.could_not_check.append(f"{_label(index, text)}: {kind} font size")
        return
    for run in runs:
        size_value, size_source = _resolved_text_value(
            run.get("textStyle") or {}, named_text, "fontSize"
        )
        size = _dimension_pt(size_value) if isinstance(size_value, dict) else None
        if size is None:
            report.could_not_check.append(
                f"{_label(index, text)}: {kind} font size ({size_source})"
            )
        elif not _near(size, BODY_FONT_SIZE_PT):
            report.findings.append(
                _finding(
                    index,
                    text,
                    f"{kind} font size",
                    f"{BODY_FONT_SIZE_PT:g}pt",
                    f"{size:g}pt",
                )
            )


def _check_motion(
    report: FormatReport,
    index: int,
    item: dict[str, Any],
    named_paragraph: dict[str, Any],
) -> None:
    text = item["text"]
    style = item["style"]
    for field_name, expected, rule in (
        ("spaceBelow", MOTION_SPACE_BELOW_PT, "motion space after"),
        ("indentStart", MOTION_INDENT_START_PT, "motion left indent"),
        ("indentFirstLine", MOTION_INDENT_FIRST_LINE_PT, "motion first-line indent"),
    ):
        actual, source = _resolved_paragraph_value(style, named_paragraph, field_name)
        if actual is None and field_name != "spaceBelow":
            # Docs often omits a zero indent. Treat a missing indent as 0 only
            # when the named style also omits it.
            actual = 0.0
            source = "default zero"
        if actual is None:
            report.could_not_check.append(f"{_label(index, text)}: {rule} ({source})")
            continue
        if not _near(actual, expected):
            report.findings.append(
                _finding(index, text, rule, f"{expected:g}pt", f"{actual:g}pt")
            )


def _previous_nonempty(parsed: list[dict[str, Any]], index: int) -> dict[str, Any] | None:
    cursor = index - 1
    while cursor >= 0:
        if not parsed[cursor]["empty"]:
            return parsed[cursor]
        cursor -= 1
    return None


def _check_no_blank_before_motion(
    report: FormatReport, parsed: list[dict[str, Any]], index: int
) -> None:
    if index == 0 or not parsed[index - 1]["empty"]:
        return
    previous = _previous_nonempty(parsed, index)
    if previous is None:
        return
    previous_text = previous["text"]
    previous_style = previous["style"].get("namedStyleType") or "NORMAL_TEXT"
    if previous_style == HEADING_NAMED_STYLE:
        return
    if previous_text.strip() == ATTENDANCE_LABEL:
        return
    report.findings.append(
        _finding(
            index,
            parsed[index]["text"],
            "empty paragraph before motion",
            "none",
            "1",
        )
    )


def _is_intro_paragraph(parsed: list[dict[str, Any]], index: int) -> bool:
    item = parsed[index]
    if item["bullet"] is not None or item["empty"]:
        return False
    if _is_motion(item["text"]) or _is_presenter(item["text"]):
        return False
    if index == 0:
        return False
    previous = parsed[index - 1]
    return (previous["style"].get("namedStyleType") or "") == HEADING_NAMED_STYLE


def _check_intro(
    report: FormatReport,
    index: int,
    item: dict[str, Any],
    named_paragraph: dict[str, Any],
) -> None:
    actual, source = _resolved_paragraph_value(
        item["style"], named_paragraph, "spaceBelow"
    )
    if actual is None:
        report.could_not_check.append(
            f"{_label(index, item['text'])}: introductory space after ({source})"
        )
        return
    if not _near(actual, INTRO_SPACE_BELOW_PT):
        report.findings.append(
            _finding(
                index,
                item["text"],
                "introductory space after",
                f"{INTRO_SPACE_BELOW_PT:g}pt",
                f"{actual:g}pt",
            )
        )
