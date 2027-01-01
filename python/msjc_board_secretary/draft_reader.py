"""Parse a live Minutes tab into schemaVersion 1 JSON.

Stops on unsupported formatting. Errors name section and paragraph numbers
only. They never quote minutes text.
"""

from __future__ import annotations

from typing import Any

from .builder import paragraph_text
from .findings import location_label
from .format_spec import ATTENDANCE_LABEL, HEADING_NAMED_STYLE
from .review_guard import tab_pending_suggestion_ids
from .schema import SchemaError, load_minutes_document

_KNOWN_ELEMENT_KEYS = frozenset(
    {"startIndex", "endIndex", "textRun", "paragraph"}
)
_EXECUTIVE_MARKER = "Executive session concluded"


class DraftReadError(ValueError):
    """Raised when a live tab cannot be transferred without dropping format."""


def _stop(section_number: int, paragraph_number: int, reason: str) -> None:
    raise DraftReadError(
        f"transfer stopped at {location_label(section_number, paragraph_number, 'body')}: "
        f"{reason}"
    )


def _run_style(run: dict[str, Any]) -> dict[str, Any]:
    return run.get("textStyle") or {}


def _paragraph_elements(paragraph: dict[str, Any]) -> list[dict[str, Any]]:
    return list(paragraph.get("elements") or [])


def _whole_italic(elements: list[dict[str, Any]]) -> bool:
    saw_text = False
    for element in elements:
        run = element.get("textRun") or {}
        content = (run.get("content") or "").rstrip("\n")
        if not content:
            continue
        saw_text = True
        style = _run_style(run)
        if style.get("link") or style.get("underline") or not style.get("italic"):
            return False
        if style.get("bold") or style.get("strikethrough"):
            return False
    return saw_text


def _unsupported_character_style(elements: list[dict[str, Any]]) -> str | None:
    for element in elements:
        run = element.get("textRun") or {}
        content = (run.get("content") or "").rstrip("\n")
        if not content:
            continue
        style = _run_style(run)
        if style.get("link") or run.get("link"):
            return "hyperlink"
        if style.get("strikethrough"):
            return "strikethrough"
        if style.get("bold") or style.get("italic") or style.get("underline"):
            return "inline bold, italic, or underline"
    return None


def _motion_body_and_verdict(text: str) -> tuple[str, str | None]:
    body = text[len("Motion: ") :] if text.startswith("Motion: ") else text
    verdict = None
    if body.endswith(" Motion Passes."):
        body = body[: -len(" Motion Passes.")]
        verdict = "passes"
    elif body.endswith(" Motion Fails."):
        body = body[: -len(" Motion Fails.")]
        verdict = "fails"
    return body, verdict


def _is_executive_motion(text: str) -> bool:
    folded = text.casefold()
    return folded.startswith("motion:") and "executive session" in folded


def _flush_attendance(
    items: list[dict[str, Any]],
    attendance_groups: list[dict[str, Any]],
    attendance_names: list[str],
) -> tuple[list[dict[str, Any]], list[str]]:
    if attendance_groups:
        items.append(
            {
                "kind": "attendance",
                "label": ATTENDANCE_LABEL,
                "groups": attendance_groups,
            }
        )
    elif attendance_names:
        items.append(
            {
                "kind": "attendance",
                "label": ATTENDANCE_LABEL,
                "names": attendance_names,
            }
        )
    return [], []


def read_minutes_tab(
    tab: dict[str, Any],
    *,
    open_comments: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    """Return schemaVersion 1 JSON parsed from one live tab."""
    if tab_pending_suggestion_ids(tab):
        raise DraftReadError(
            "transfer stopped: pending suggestions are present on the source tab"
        )
    if open_comments is None:
        raise DraftReadError(
            "transfer stopped: open comments could not be verified"
        )
    if open_comments:
        raise DraftReadError("transfer stopped: open comments are present")

    document_tab = tab.get("documentTab") or tab
    content = (document_tab.get("body") or {}).get("content") or []
    items: list[dict[str, Any]] = []
    section_number = 0
    paragraph_number = 0
    attendance_groups: list[dict[str, Any]] = []
    attendance_names: list[str] = []
    in_attendance = False
    in_executive_session = False
    date_text = ""
    organization = ""
    title = ""
    saw_masthead = False

    for element in content:
        extra = set(element) - _KNOWN_ELEMENT_KEYS - {"table", "sectionBreak"}
        if extra:
            _stop(section_number, paragraph_number, "unsupported structure")
        if element.get("table"):
            _stop(section_number, paragraph_number, "table")
        if "sectionBreak" in element and "paragraph" not in element:
            continue
        paragraph = element.get("paragraph")
        if not paragraph:
            _stop(section_number, paragraph_number, "unsupported structure")
        elements = _paragraph_elements(paragraph)
        for run_el in elements:
            unknown = set(run_el) - {"startIndex", "endIndex", "textRun"}
            if unknown:
                reason = "image" if "inlineObjectElement" in unknown else "unsupported element"
                if "footnoteReference" in unknown:
                    reason = "footnote"
                if "person" in unknown or "richLink" in unknown or "dateElement" in unknown:
                    reason = "smart chip"
                _stop(section_number, paragraph_number, reason)

        text = paragraph_text(paragraph).rstrip("\n")
        stripped = text.strip()
        named = (paragraph.get("paragraphStyle") or {}).get("namedStyleType") or ""

        if not stripped:
            if in_attendance:
                attendance_groups, attendance_names = _flush_attendance(
                    items, attendance_groups, attendance_names
                )
                in_attendance = False
            paragraph_number += 1
            continue

        if "executive session" in stripped.casefold() and not (
            _is_executive_motion(stripped) or stripped == _EXECUTIVE_MARKER
        ):
            raise DraftReadError(
                "transfer stopped: executive-session content needs the manual checklist"
            )

        if named == HEADING_NAMED_STYLE:
            if in_attendance:
                attendance_groups, attendance_names = _flush_attendance(
                    items, attendance_groups, attendance_names
                )
                in_attendance = False
            if in_executive_session:
                raise DraftReadError(
                    "transfer stopped: executive-session content needs the manual checklist"
                )
            section_number += 1
            items.append({"kind": "section", "title": stripped})
            paragraph_number += 1
            continue

        if not saw_masthead and not items and stripped != ATTENDANCE_LABEL:
            if not date_text:
                date_text = stripped
                paragraph_number += 1
                continue
            if "\v" in text or "\u000b" in text:
                parts = text.replace("\u000b", "\v").split("\v", 1)
                organization, title = parts[0].strip(), parts[1].strip()
            elif not organization:
                organization = stripped
                paragraph_number += 1
                continue
            else:
                title = stripped
            if date_text and organization and title:
                items.append(
                    {
                        "kind": "masthead",
                        "date": date_text,
                        "organization": organization,
                        "title": title,
                    }
                )
                saw_masthead = True
            paragraph_number += 1
            continue

        if stripped == ATTENDANCE_LABEL:
            in_attendance = True
            paragraph_number += 1
            continue

        if in_attendance and paragraph.get("bullet") is not None:
            if ":" in stripped:
                category, names = stripped.split(":", 1)
                attendance_groups.append(
                    {
                        "category": category.strip(),
                        "names": [
                            name.strip()
                            for name in names.split(",")
                            if name.strip()
                        ],
                    }
                )
            else:
                attendance_names.extend(
                    name.strip() for name in stripped.split(",") if name.strip()
                )
            paragraph_number += 1
            continue
        if in_attendance:
            attendance_groups, attendance_names = _flush_attendance(
                items, attendance_groups, attendance_names
            )
            in_attendance = False

        if stripped.startswith("Presented by "):
            items.append({"kind": "presenter", "text": stripped})
            paragraph_number += 1
            continue

        if stripped.startswith("Motion:"):
            if _is_executive_motion(stripped) and not in_executive_session:
                in_executive_session = True
                body, verdict = _motion_body_and_verdict(stripped)
                motion: dict[str, Any] = {"kind": "motion", "body": body}
                if verdict:
                    motion["verdict"] = verdict
                items.append(motion)
                paragraph_number += 1
                continue
            if in_executive_session:
                if _is_executive_motion(stripped):
                    body, verdict = _motion_body_and_verdict(stripped)
                    motion = {"kind": "motion", "body": body}
                    if verdict:
                        motion["verdict"] = verdict
                    items.append(motion)
                    in_executive_session = False
                    paragraph_number += 1
                    continue
                raise DraftReadError(
                    "transfer stopped: executive-session content needs the manual checklist"
                )
            body, verdict = _motion_body_and_verdict(stripped)
            motion = {"kind": "motion", "body": body}
            if verdict:
                motion["verdict"] = verdict
            items.append(motion)
            paragraph_number += 1
            continue

        if stripped == _EXECUTIVE_MARKER:
            items.append(
                {
                    "kind": "paragraph",
                    "text": _EXECUTIVE_MARKER,
                    "italic": True,
                }
            )
            in_executive_session = False
            paragraph_number += 1
            continue

        if in_executive_session:
            raise DraftReadError(
                "transfer stopped: executive-session content needs the manual checklist"
            )

        style_problem = _unsupported_character_style(elements)
        if style_problem and not (
            paragraph.get("bullet") is None and _whole_italic(elements)
        ):
            # Motions and presenters are handled above. Attendance category
            # bold is handled in the attendance block. Ordinary body and
            # bullets may not carry inline character styles.
            if not (
                paragraph.get("bullet") is not None
                and ":" in stripped
                and style_problem == "inline bold, italic, or underline"
                and stripped.split(":", 1)[0]
                in {"Officers", "Trustees", "Not in attendance", "Others"}
            ):
                _stop(section_number, paragraph_number, style_problem)

        if paragraph.get("bullet") is not None:
            level = int((paragraph.get("bullet") or {}).get("nestingLevel") or 0)
            items.append({"kind": "bullet", "level": level, "text": stripped})
        elif _whole_italic(elements):
            items.append({"kind": "paragraph", "text": stripped, "italic": True})
        else:
            items.append({"kind": "paragraph", "text": stripped})
        paragraph_number += 1

    if in_attendance:
        _flush_attendance(items, attendance_groups, attendance_names)
    if in_executive_session:
        raise DraftReadError(
            "transfer stopped: executive-session content needs the manual checklist"
        )

    raw = {"schemaVersion": 1, "items": items}
    try:
        load_minutes_document(raw)
    except SchemaError as exc:
        raise DraftReadError(
            "transfer stopped: parsed JSON failed schema checks"
        ) from exc
    return raw


def normalized_plain_text(tab: dict[str, Any]) -> str:
    document_tab = tab.get("documentTab") or tab
    content = (document_tab.get("body") or {}).get("content") or []
    lines = []
    for element in content:
        paragraph = element.get("paragraph")
        if not paragraph:
            continue
        chunks = []
        for run_el in paragraph.get("elements") or []:
            if "textRun" not in run_el:
                chunks.append("\ufffc")
                continue
            chunks.append((run_el.get("textRun") or {}).get("content") or "")
        text = " ".join("".join(chunks).split())
        if text:
            lines.append(text)
    return "\n".join(lines)


def planned_plain_text(paragraphs: list[Any]) -> str:
    lines = []
    for paragraph in paragraphs:
        text = " ".join((paragraph.text or "").split())
        if text:
            lines.append(text)
    return "\n".join(lines)
