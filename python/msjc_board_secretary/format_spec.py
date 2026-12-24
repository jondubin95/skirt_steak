"""Accepted minutes format. Shared by the writer and the format checker.

Values come from the last accepted months, not from the Docs HEADING_3
named-style defaults.
"""

from __future__ import annotations

from typing import Any

HEADING_NAMED_STYLE = "HEADING_3"
HEADING_FONT_SIZE_PT = 13.0
HEADING_BOLD = False
HEADING_COLOR_HEX = "#434343"
HEADING_COLOR_RGB = {
    "red": 0x43 / 255,
    "green": 0x43 / 255,
    "blue": 0x43 / 255,
}
HEADING_SPACE_ABOVE_PT = 0.0
HEADING_SPACE_BELOW_PT = 0.0
HEADING_INDENT_END_PT = 30.0
HEADING_GLYPH_BOLD = True

ATTENDANCE_LABEL = "In attendance:"
ATTENDANCE_FONT_SIZE_PT = 12.0
BODY_FONT_SIZE_PT = 11.0
DATE_FONT_SIZE_PT = 12.0

MOTION_SPACE_BELOW_PT = 12.0
MOTION_INDENT_START_PT = 0.0
MOTION_INDENT_FIRST_LINE_PT = 0.0
MOTION_INDENT_END_PT = 30.0
INTRO_SPACE_BELOW_PT = 12.0

FONT_SIZE_TOLERANCE_PT = 0.05
COLOR_TOLERANCE = 0.01
FONT_FAMILY = "Arial"

HEADING_TEXT_STYLE: dict[str, Any] = {
    "bold": HEADING_BOLD,
    "fontSize": {"magnitude": HEADING_FONT_SIZE_PT, "unit": "PT"},
    "weightedFontFamily": {"fontFamily": FONT_FAMILY, "weight": 400},
    "foregroundColor": {"color": {"rgbColor": dict(HEADING_COLOR_RGB)}},
}
HEADING_TEXT_FIELDS = "bold,fontSize,weightedFontFamily,foregroundColor"
HEADING_PARAGRAPH_STYLE: dict[str, Any] = {
    "namedStyleType": HEADING_NAMED_STYLE,
    "spaceAbove": {"magnitude": HEADING_SPACE_ABOVE_PT, "unit": "PT"},
    "spaceBelow": {"magnitude": HEADING_SPACE_BELOW_PT, "unit": "PT"},
    "indentEnd": {"magnitude": HEADING_INDENT_END_PT, "unit": "PT"},
}
HEADING_PARAGRAPH_FIELDS = "namedStyleType,spaceAbove,spaceBelow,indentEnd"

BODY_TEXT_STYLE: dict[str, Any] = {
    "fontSize": {"magnitude": BODY_FONT_SIZE_PT, "unit": "PT"},
    "weightedFontFamily": {"fontFamily": FONT_FAMILY, "weight": 400},
}
BODY_TEXT_FIELDS = "fontSize,weightedFontFamily"

DATE_TEXT_STYLE: dict[str, Any] = {
    "fontSize": {"magnitude": DATE_FONT_SIZE_PT, "unit": "PT"},
    "weightedFontFamily": {"fontFamily": FONT_FAMILY, "weight": 400},
}
DATE_TEXT_FIELDS = "fontSize,weightedFontFamily"

MOTION_PARAGRAPH_STYLE: dict[str, Any] = {
    "namedStyleType": "NORMAL_TEXT",
    "spaceBelow": {"magnitude": MOTION_SPACE_BELOW_PT, "unit": "PT"},
    "indentStart": {"magnitude": MOTION_INDENT_START_PT, "unit": "PT"},
    "indentFirstLine": {"magnitude": MOTION_INDENT_FIRST_LINE_PT, "unit": "PT"},
    "indentEnd": {"magnitude": MOTION_INDENT_END_PT, "unit": "PT"},
}
MOTION_PARAGRAPH_FIELDS = (
    "namedStyleType,spaceBelow,indentStart,indentFirstLine,indentEnd"
)

INTRO_PARAGRAPH_STYLE: dict[str, Any] = {
    "namedStyleType": "NORMAL_TEXT",
    "spaceBelow": {"magnitude": INTRO_SPACE_BELOW_PT, "unit": "PT"},
}
INTRO_PARAGRAPH_FIELDS = "namedStyleType,spaceBelow"
