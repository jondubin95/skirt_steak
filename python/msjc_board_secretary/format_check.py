"""Read-only format check for a Minutes tab as documents.get returns it.

The checker never writes, and it never reads the Notes tab. Departures are
reported; they do not undo a write.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .builder import paragraph_text, tabs_matching_title
from .findings import finding as format_finding
from .findings import location_label
from .text_check import proofread_parsed_paragraphs
from .format_spec import (
    ATTENDANCE_FONT_SIZE_PT,
    ATTENDANCE_LABEL,
    BODY_FONT_SIZE_PT,
    COLOR_TOLERANCE,
    DATE_FONT_SIZE_PT,
    FONT_FAMILY,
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
    "heading named style, size, weight, color, font family, spacing, right indent, and list membership",
    "one empty paragraph before each heading",
    "no empty paragraph after a heading or presenter line",
    "no empty paragraph before a motion that follows discussion",
    "no unexpected blank in the body, including a trailing blank",
    "date size and font family",
    "attendance size, font family, and bold category labels",
    "body and bullet size and font family",
    "motion left margin, space after, and no list membership",
    "None. is not a list item",
    "introductory paragraph directly under a heading with space after",
    "heading glyph bold, when the API returns that style",
    "one empty paragraph before a lettered committee sub-heading",
    "bullet nesting does not skip a level",
    "live-tab mechanical proofread, reported as warnings",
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
    if not tabs:
        raise FormatCheckError("document read had no identifiable output tab")
    matches = tabs_matching_title(tabs, output_tab, exact=True)
    if not matches:
        raise FormatCheckError(f"output tab {output_tab!r} was not in the document read")
    if len(matches) > 1:
        raise FormatCheckError(
            f"output tab {output_tab!r} is ambiguous; {len(matches)} tabs share that title"
        )
    return matches[0].get("documentTab") or {}


def _named_styles(document_tab: dict[str, Any]) -> dict[str, dict[str, Any]]:
    styles = {}
    for style in (document_tab.get("namedStyles") or {}).get("styles") or []:
        name = style.get("namedStyleType")
        if name:
            styles[str(name)] = style
    return styles


def _dimension_pt(value: Any) -> float | None:
    if not isinstance(value, dict):
        return None
    unit = value.get("unit") or "PT"
    if unit != "PT":
        return None
    # Docs omits a zero magnitude. A PT dimension with no magnitude is 0.
    if "magnitude" not in value:
        return 0.0
    return float(value["magnitude"])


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


def _resolved_bold(run_style: dict[str, Any], named_text: dict[str, Any]) -> bool:
    bold_value, bold_source = _resolved_text_value(run_style, named_text, "bold")
    if bold_source == "missing":
        return False
    return bool(bold_value)


def _append_once(items: list[str], value: str) -> None:
    if value not in items:
        items.append(value)


def _font_family(style: dict[str, Any]) -> str | None:
    weighted = style.get("weightedFontFamily")
    if isinstance(weighted, dict) and weighted.get("fontFamily"):
        return str(weighted["fontFamily"])
    family = style.get("fontFamily")
    if family:
        return str(family)
    return None


def _resolved_font_family(
    run_style: dict[str, Any], named_text: dict[str, Any]
) -> tuple[str | None, str]:
    family = _font_family(run_style)
    if family:
        return family, "run"
    family = _font_family(named_text)
    if family:
        return family, "named style"
    if "weightedFontFamily" in run_style or "fontFamily" in run_style:
        return None, "run"
    if "weightedFontFamily" in named_text or "fontFamily" in named_text:
        return None, "named style"
    return None, "missing"


def _check_runs(
    report: FormatReport,
    index: int,
    kind: str,
    runs: list[dict[str, Any]],
    rule: str,
    expected: str,
    inspect,
    matches,
    format_actual,
    *,
    section_number: int = 0,
    report_missing_runs: bool = True,
) -> None:
    if not runs:
        if report_missing_runs:
            _append_once(
                report.could_not_check,
                f"{_label(index, kind, section_number)}: {rule}",
            )
        return
    missing_source = None
    wrong_value = None
    for run in runs:
        value, source = inspect(run)
        if value is None:
            missing_source = source
        elif not matches(value) and wrong_value is None:
            wrong_value = value
    if missing_source is not None:
        _append_once(
            report.could_not_check,
            f"{_label(index, kind, section_number)}: {rule} ({missing_source})",
        )
    if wrong_value is not None:
        _append_once(
            report.findings,
            _finding(
                index,
                kind,
                rule,
                expected,
                format_actual(wrong_value),
                section_number,
            ),
        )


def _check_run_font_size(
    report: FormatReport,
    index: int,
    kind: str,
    runs: list[dict[str, Any]],
    named_text: dict[str, Any],
    expected: float,
    rule: str,
    section_number: int = 0,
) -> None:
    def inspect(run: dict[str, Any]) -> tuple[float | None, str]:
        size_value, size_source = _resolved_text_value(
            run.get("textStyle") or {}, named_text, "fontSize"
        )
        size = _dimension_pt(size_value) if isinstance(size_value, dict) else None
        return size, size_source

    _check_runs(
        report,
        index,
        kind,
        runs,
        rule,
        f"{expected:g}pt",
        inspect,
        lambda size: _near(size, expected),
        lambda size: f"{size:g}pt",
        section_number=section_number,
    )


def _check_run_font_family(
    report: FormatReport,
    index: int,
    kind: str,
    runs: list[dict[str, Any]],
    named_text: dict[str, Any],
    rule: str,
    section_number: int = 0,
) -> None:
    def inspect(run: dict[str, Any]) -> tuple[str | None, str]:
        return _resolved_font_family(run.get("textStyle") or {}, named_text)

    _check_runs(
        report,
        index,
        kind,
        runs,
        rule,
        FONT_FAMILY,
        inspect,
        lambda family: family.casefold() == FONT_FAMILY.casefold(),
        str,
        section_number=section_number,
    )


def _label(index: int, kind: str, section_number: int = 0) -> str:
    return location_label(section_number, index, kind)


def _finding(
    index: int,
    kind: str,
    rule: str,
    expected: str,
    actual: str,
    section_number: int = 0,
) -> str:
    return format_finding(section_number, index, kind, rule, expected, actual)


def _is_heading(item: dict[str, Any]) -> bool:
    return (item["style"].get("namedStyleType") or "NORMAL_TEXT") == HEADING_NAMED_STYLE


def _glyph_type(item: dict[str, Any], lists: dict[str, Any]) -> str | None:
    bullet = item.get("bullet") or {}
    list_id = bullet.get("listId")
    nesting = int(bullet.get("nestingLevel") or 0)
    levels = ((lists.get(list_id) or {}).get("listProperties") or {}).get(
        "nestingLevels"
    ) or []
    if 0 <= nesting < len(levels):
        glyph = levels[nesting].get("glyphType")
        if glyph:
            return str(glyph)
    return None


def _is_lettered_subheading(item: dict[str, Any], lists: dict[str, Any]) -> bool:
    if item.get("empty") or _is_heading(item):
        return False
    return _glyph_type(item, lists) in {"ALPHA", "UPPER_ALPHA"}


def _owns_leading_blank(item: dict[str, Any]) -> bool:
    return _is_heading(item) or bool(item.get("lettered"))


def _paragraph_kind(item: dict[str, Any], attendance: bool = False) -> str:
    if item["empty"]:
        return "blank"
    if _is_heading(item):
        return "heading"
    if _is_presenter(item["text"]):
        return "presenter"
    if _is_motion(item["text"]):
        return "motion"
    if attendance or item["text"].strip() == ATTENDANCE_LABEL:
        return "attendance"
    return "body"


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
        text = paragraph_text(paragraph).rstrip("\n")
        parsed.append(
            {
                "text": text,
                "empty": not text.strip(),
                "style": paragraph.get("paragraphStyle") or {},
                "bullet": paragraph.get("bullet"),
                "runs": _runs(paragraph),
                "paragraph": paragraph,
            }
        )
    for item in parsed:
        item["lettered"] = _is_lettered_subheading(item, lists)

    section_number = 0
    for item in parsed:
        if _is_heading(item):
            section_number += 1
        item["section"] = section_number

    attendance_indexes = _attendance_indexes(parsed)
    heading_seen = False
    reported_missing_glyph = False
    body_started_at = next(
        (
            index
            for index, item in enumerate(parsed)
            if item["text"].strip() == ATTENDANCE_LABEL or _is_heading(item)
        ),
        None,
    )

    for index, item in enumerate(parsed):
        text = item["text"]
        style = item["style"]
        named_type = style.get("namedStyleType") or "NORMAL_TEXT"
        named_paragraph, named_text = _style_maps(named_styles, named_type)

        if _is_heading(item):
            heading_seen = True
            reported_missing_glyph = _check_heading(
                report,
                index,
                item,
                named_paragraph,
                named_text,
                lists,
                reported_missing_glyph,
            )
            _check_blank_before_heading(report, parsed, index)
            continue

        if item["empty"] or body_started_at is None:
            continue
        if index < body_started_at:
            if index == 0:
                _check_date(report, index, item, named_text)
            continue

        if index in attendance_indexes:
            _check_attendance(report, index, item, named_text)
            continue

        if _is_motion(text):
            _check_motion(report, index, item, named_paragraph)
            continue
        if text.strip() == "None." and item["bullet"] is not None:
            _append_once(
                report.findings,
                _finding(
                    index,
                    "body",
                    "None. list membership",
                    "none",
                    "list item",
                    item["section"],
                ),
            )

        if _is_presenter(text):
            _check_body_size(report, index, item, named_text, "presenter")
            continue

        _check_body_size(report, index, item, named_text, "body")
        if _is_intro_paragraph(parsed, index):
            _check_intro(report, index, item, named_paragraph)

    _check_blank_runs(report, parsed, body_started_at)
    _check_lettered_subheadings(report, parsed)
    _check_bullet_nesting(report, parsed)
    report.findings.extend(proofread_parsed_paragraphs(parsed))

    if not heading_seen:
        report.findings.append(
            "document: heading named style: expected at least one "
            f"{HEADING_NAMED_STYLE}, actual none"
        )
    return report


def _attendance_indexes(parsed: list[dict[str, Any]]) -> set[int]:
    indexes: set[int] = set()
    in_block = False
    for index, item in enumerate(parsed):
        text = item["text"].strip()
        if text == ATTENDANCE_LABEL:
            in_block = True
            indexes.add(index)
            continue
        if not in_block:
            continue
        if _is_heading(item) or _is_motion(text) or _is_presenter(text):
            break
        if item["empty"]:
            break
        if item["bullet"] is not None:
            indexes.add(index)
            continue
        break
    return indexes


def _check_paragraph_dimensions(
    report: FormatReport,
    index: int,
    kind: str,
    style: dict[str, Any],
    named_paragraph: dict[str, Any],
    rules: tuple[tuple[str, float, str], ...],
    *,
    missing_indent_as_zero: bool = False,
    section_number: int = 0,
) -> None:
    for field_name, expected, rule in rules:
        actual, source = _resolved_paragraph_value(style, named_paragraph, field_name)
        if (
            actual is None
            and missing_indent_as_zero
            and source == "missing"
            and field_name != "spaceBelow"
        ):
            # Docs often omits a zero indent. Treat a missing indent as 0 only
            # when the named style also omits it.
            actual = 0.0
            source = "default zero"
        if actual is None:
            _append_once(
                report.could_not_check,
                f"{_label(index, kind, section_number)}: {rule} ({source})",
            )
            continue
        if not _near(actual, expected):
            _append_once(
                report.findings,
                _finding(
                    index,
                    kind,
                    rule,
                    f"{expected:g}pt",
                    f"{actual:g}pt",
                    section_number,
                ),
            )


def _check_heading(
    report: FormatReport,
    index: int,
    item: dict[str, Any],
    named_paragraph: dict[str, Any],
    named_text: dict[str, Any],
    lists: dict[str, Any],
    reported_missing_glyph: bool,
) -> bool:
    kind = "heading"
    style = item["style"]
    section_number = int(item.get("section") or 0)
    _check_paragraph_dimensions(
        report,
        index,
        kind,
        style,
        named_paragraph,
        (
            ("spaceAbove", HEADING_SPACE_ABOVE_PT, "heading space above"),
            ("spaceBelow", HEADING_SPACE_BELOW_PT, "heading space below"),
            ("indentEnd", HEADING_INDENT_END_PT, "heading right indent"),
        ),
        section_number=section_number,
    )
    if item.get("bullet") is None:
        _append_once(
            report.findings,
            _finding(
                index,
                kind,
                "heading list",
                "a numbered heading",
                "none",
                section_number,
            ),
        )

    runs = item["runs"]
    if not runs:
        _append_once(
            report.could_not_check,
            f"{_label(index, kind, section_number)}: heading text style",
        )
    else:
        _check_run_font_size(
            report,
            index,
            kind,
            runs,
            named_text,
            HEADING_FONT_SIZE_PT,
            "heading font size",
            section_number,
        )
        _check_run_font_family(
            report,
            index,
            kind,
            runs,
            named_text,
            "heading font family",
            section_number,
        )
        _check_runs(
            report,
            index,
            kind,
            runs,
            "heading bold",
            str(HEADING_BOLD),
            lambda run: (
                _resolved_bold(run.get("textStyle") or {}, named_text),
                "run",
            ),
            lambda bold: bold == HEADING_BOLD,
            str,
            section_number=section_number,
            report_missing_runs=False,
        )

        def inspect_color(
            run: dict[str, Any],
        ) -> tuple[tuple[float, float, float] | None, str]:
            color_value, color_source = _resolved_text_value(
                run.get("textStyle") or {}, named_text, "foregroundColor"
            )
            rgb = _rgb(color_value) if color_value else None
            return rgb, color_source

        _check_runs(
            report,
            index,
            kind,
            runs,
            "heading color",
            HEADING_COLOR_HEX,
            inspect_color,
            _color_matches,
            _hex,
            section_number=section_number,
            report_missing_runs=False,
        )

    glyph_bold = _glyph_bold(item, lists)
    mark_bold = _paragraph_mark_bold(item)
    list_bold_explicit = _list_style_bold_explicit(item, lists)
    if list_bold_explicit is False and mark_bold is True:
        _append_once(
            report.findings,
            _finding(
                index,
                kind,
                "heading glyph bold mismatch",
                "list style and paragraph mark agree",
                "list not bold, paragraph mark bold",
                section_number,
            ),
        )
    elif glyph_bold is None and mark_bold is not None:
        glyph_bold = mark_bold
    if glyph_bold is None:
        if item.get("bullet") is not None and not reported_missing_glyph:
            report.could_not_check.append(
                "heading glyph bold, because the API read had no bullet or list text style"
            )
            reported_missing_glyph = True
    elif glyph_bold != HEADING_GLYPH_BOLD:
        _append_once(
            report.findings,
            _finding(
                index,
                kind,
                "heading glyph bold",
                str(HEADING_GLYPH_BOLD),
                str(glyph_bold),
                section_number,
            ),
        )
    return reported_missing_glyph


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


def _list_style_bold_explicit(item: dict[str, Any], lists: dict[str, Any]) -> bool | None:
    return _glyph_bold(item, lists)


def _paragraph_mark_bold(item: dict[str, Any]) -> bool | None:
    paragraph = item.get("paragraph") or {}
    elements = paragraph.get("elements") or []
    if not elements:
        return None
    last = (elements[-1].get("textRun") or {})
    content = last.get("content") or ""
    if not content.endswith("\n"):
        return None
    style = last.get("textStyle") or {}
    if "bold" not in style:
        return None
    return bool(style["bold"])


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
    empty_before = 0
    cursor = index - 1
    while cursor >= 0 and parsed[cursor]["empty"]:
        empty_before += 1
        cursor -= 1
    if empty_before != 1:
        _append_once(
            report.findings,
            _finding(
                index,
                "heading",
                "empty paragraphs before heading",
                "1",
                str(empty_before),
                int(parsed[index].get("section") or 0),
            ),
        )


def _check_blank_runs(
    report: FormatReport,
    parsed: list[dict[str, Any]],
    body_started_at: int | None,
) -> None:
    """Validate each maximal blank run once from its neighboring paragraphs.

    Allowed neighbors:
    - exactly one blank before a heading
    - no blank after a heading or presenter, except that structural blank
      before the next heading
    - no blank before body, presenter, or motion content
    - no trailing blank after body content has started
    """
    if body_started_at is None:
        return

    index = 0
    while index < len(parsed):
        if not parsed[index]["empty"]:
            index += 1
            continue
        run_start = index
        while index < len(parsed) and parsed[index]["empty"]:
            index += 1
        run_length = index - run_start
        if run_start < body_started_at:
            continue
        previous = parsed[run_start - 1] if run_start > 0 else None
        following = parsed[index] if index < len(parsed) else None
        # The next heading owns every blank run that sits in front of it,
        # including a run that is also after the previous heading.
        if following is not None and _owns_leading_blank(following):
            continue
        if previous is not None and _is_heading(previous):
            _append_once(
                report.findings,
                _finding(
                    run_start - 1,
                    "heading",
                    "empty paragraph after heading",
                    "none",
                    str(run_length),
                    int(previous.get("section") or 0),
                ),
            )
            continue
        if previous is not None and _is_presenter(previous["text"]):
            _append_once(
                report.findings,
                _finding(
                    run_start - 1,
                    "presenter",
                    "empty paragraph after presenter",
                    "none",
                    str(run_length),
                    int(previous.get("section") or 0),
                ),
            )
            continue
        if following is not None and _is_motion(following["text"]):
            _append_once(
                report.findings,
                _finding(
                    index,
                    "motion",
                    "empty paragraph before motion",
                    "none",
                    str(run_length),
                    int(following.get("section") or 0),
                ),
            )
            continue
        if following is None and run_length == 1:
            # Docs keeps one terminal empty paragraph.
            continue
        target_index = index if following is not None else run_start
        target_kind = (
            _paragraph_kind(following) if following is not None else "blank"
        )
        target_section = int(
            (following or parsed[run_start]).get("section") or 0
        )
        _append_once(
            report.findings,
            _finding(
                target_index,
                target_kind,
                "unexpected blank",
                "none",
                str(run_length),
                target_section,
            ),
        )


def _check_lettered_subheadings(
    report: FormatReport, parsed: list[dict[str, Any]]
) -> None:
    for index, item in enumerate(parsed):
        if not item.get("lettered"):
            continue
        empty_before = 0
        cursor = index - 1
        while cursor >= 0 and parsed[cursor]["empty"]:
            empty_before += 1
            cursor -= 1
        if empty_before != 1:
            _append_once(
                report.findings,
                _finding(
                    index,
                    "subheading",
                    "empty paragraphs before lettered sub-heading",
                    "1",
                    str(empty_before),
                    int(item.get("section") or 0),
                ),
            )
        if index + 1 < len(parsed) and parsed[index + 1]["empty"]:
            following = parsed[index + 2] if index + 2 < len(parsed) else None
            if following is None or not _owns_leading_blank(following):
                _append_once(
                    report.findings,
                    _finding(
                        index,
                        "subheading",
                        "empty paragraph after lettered sub-heading",
                        "none",
                        "1",
                        int(item.get("section") or 0),
                    ),
                )


def _check_bullet_nesting(
    report: FormatReport, parsed: list[dict[str, Any]]
) -> None:
    previous_level: int | None = None
    in_run = False
    for index, item in enumerate(parsed):
        if (
            item.get("empty")
            or item.get("bullet") is None
            or _is_heading(item)
            or item.get("lettered")
        ):
            in_run = False
            previous_level = None
            continue
        level = int((item.get("bullet") or {}).get("nestingLevel") or 0)
        section_number = int(item.get("section") or 0)
        if not in_run:
            if level != 0:
                _append_once(
                    report.findings,
                    _finding(
                        index,
                        "bullet",
                        "bullet nesting",
                        "level 0 at the start of a list",
                        f"level {level}",
                        section_number,
                    ),
                )
            in_run = True
        elif previous_level is not None and level > previous_level + 1:
            _append_once(
                report.findings,
                _finding(
                    index,
                    "bullet",
                    "bullet nesting",
                    f"level {previous_level} or {previous_level + 1}",
                    f"level {level}",
                    section_number,
                ),
            )
        previous_level = level


def _check_attendance(
    report: FormatReport,
    index: int,
    item: dict[str, Any],
    named_text: dict[str, Any],
) -> None:
    text = item["text"]
    runs = item["runs"]
    kind = "attendance"
    section_number = int(item.get("section") or 0)
    _check_run_font_size(
        report,
        index,
        kind,
        runs,
        named_text,
        ATTENDANCE_FONT_SIZE_PT,
        "attendance font size",
        section_number,
    )
    _check_run_font_family(
        report,
        index,
        kind,
        runs,
        named_text,
        "attendance font family",
        section_number,
    )
    if item["bullet"] is not None and ":" in text and runs:
        prefix_end = text.index(":") + 1
        if not _prefix_is_bold(runs, named_text, prefix_end):
            _append_once(
                report.findings,
                _finding(
                    index,
                    kind,
                    "attendance category bold",
                    "True",
                    "False",
                    section_number,
                ),
            )


def _check_body_size(
    report: FormatReport,
    index: int,
    item: dict[str, Any],
    named_text: dict[str, Any],
    kind: str,
) -> None:
    section_number = int(item.get("section") or 0)
    _check_run_font_size(
        report,
        index,
        kind,
        item["runs"],
        named_text,
        BODY_FONT_SIZE_PT,
        f"{kind} font size",
        section_number,
    )
    _check_run_font_family(
        report,
        index,
        kind,
        item["runs"],
        named_text,
        f"{kind} font family",
        section_number,
    )


def _prefix_is_bold(
    runs: list[dict[str, Any]], named_text: dict[str, Any], prefix_end: int
) -> bool:
    cursor = 0
    for run in runs:
        content = (run.get("content") or "").rstrip("\n")
        next_cursor = cursor + len(content)
        covered = min(next_cursor, prefix_end) - cursor
        if covered > 0 and not _resolved_bold(run.get("textStyle") or {}, named_text):
            return False
        cursor = next_cursor
        if cursor >= prefix_end:
            return True
    return False


def _check_date(
    report: FormatReport,
    index: int,
    item: dict[str, Any],
    named_text: dict[str, Any],
) -> None:
    _check_run_font_size(
        report,
        index,
        "date",
        item["runs"],
        named_text,
        DATE_FONT_SIZE_PT,
        "date font size",
        int(item.get("section") or 0),
    )
    _check_run_font_family(
        report,
        index,
        "date",
        item["runs"],
        named_text,
        "date font family",
        int(item.get("section") or 0),
    )


def _check_motion(
    report: FormatReport,
    index: int,
    item: dict[str, Any],
    named_paragraph: dict[str, Any],
) -> None:
    kind = "motion"
    section_number = int(item.get("section") or 0)
    if item.get("bullet") is not None:
        _append_once(
            report.findings,
            _finding(
                index,
                kind,
                "motion list membership",
                "none",
                "list item",
                section_number,
            ),
        )
    _check_paragraph_dimensions(
        report,
        index,
        kind,
        item["style"],
        named_paragraph,
        (
            ("spaceBelow", MOTION_SPACE_BELOW_PT, "motion space after"),
            ("indentStart", MOTION_INDENT_START_PT, "motion left indent"),
            ("indentFirstLine", MOTION_INDENT_FIRST_LINE_PT, "motion first-line indent"),
        ),
        missing_indent_as_zero=True,
        section_number=section_number,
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
    return _is_heading(previous)


def _check_intro(
    report: FormatReport,
    index: int,
    item: dict[str, Any],
    named_paragraph: dict[str, Any],
) -> None:
    _check_paragraph_dimensions(
        report,
        index,
        "body",
        item["style"],
        named_paragraph,
        (("spaceBelow", INTRO_SPACE_BELOW_PT, "introductory space after"),),
        section_number=int(item.get("section") or 0),
    )
