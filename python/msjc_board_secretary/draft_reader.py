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

STOP_KINDS = (
    "inline bold, italic, or underline",
    "hyperlink",
    "table",
    "image",
    "footnote",
    "pending suggestion",
    "open comment",
)


class DraftReadError(ValueError):
    """Raised when a live tab cannot be transferred without dropping format."""


def _stop(section_number: int, paragraph_number: int, reason: str) -> None:
    raise DraftReadError(
        f"transfer stopped at {location_label(section_number, paragraph_number, 'body')}: "
        f"{reason}"
    )


def _run_flags(run: dict[str, Any]) -> tuple[bool, bool, bool, bool]:
    style = run.get("textStyle") or {}
    link = bool(style.get("link") or run.get("link"))
    return (
        bool(style.get("bold")),
        bool(style.get("italic")),
        bool(style.get("underline")),
        link,
    )


def _paragraph_runs(paragraph: dict[str, Any]) -> list[dict[str, Any]]:
    runs = []
    for element in paragraph.get("elements") or []:
        if element.get("inlineObjectElement"):
            runs.append({"inlineObject": True})
            continue
        if element.get("footnoteReference"):
            runs.append({"footnote": True})
            continue
        run = element.get("textRun")
        if run:
            runs.append(run)
    return runs


def _whole_italic(runs: list[dict[str, Any]], text: str) -> bool:
    if not text.strip():
        return False
    saw_text = False
    for run in runs:
        content = (run.get("content") or "").rstrip("\n")
        if not content:
            continue
        saw_text = True
        _bold, italic, underline, link = _run_flags(run)
        if link or underline or not italic:
            return False
    return saw_text


def _has_mixed_character_style(runs: list[dict[str, Any]]) -> bool:
    for run in runs:
        content = (run.get("content") or "").rstrip("\n")
        if not content:
            continue
        bold, italic, underline, link = _run_flags(run)
        if link:
            return True
        if bold or italic or underline:
            return True
    return False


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


def _is_enter_motion(text: str) -> bool:
    folded = text.casefold()
    return folded.startswith("motion:") and "executive session" in folded and (
        "enter" in folded or "go into" in folded or "convene" in folded
    )


def _is_leave_motion(text: str) -> bool:
    folded = text.casefold()
    return folded.startswith("motion:") and "executive session" in folded and (
        "leave" in folded or "exit" in folded or "adjourn executive" in folded
    )


def read_minutes_tab(
    tab: dict[str, Any],
    *,
    open_comments: list[dict[str, Any]] | None,
    exclude_executive_session_discussion: bool = True,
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
    in_attendance = False
    in_executive_session = False
    date_text = ""
    organization = ""
    title = ""
    saw_masthead = False

    for element in content:
        if element.get("table"):
            _stop(section_number, paragraph_number, "table")
        paragraph = element.get("paragraph")
        if not paragraph:
            paragraph_number += 1
            continue
        text = paragraph_text(paragraph).rstrip("\n")
        stripped = text.strip()
        named = (paragraph.get("paragraphStyle") or {}).get("namedStyleType") or ""
        runs = _paragraph_runs(paragraph)
        if any(run.get("inlineObject") for run in runs):
            _stop(section_number, paragraph_number, "image")
        if any(run.get("footnote") for run in runs):
            _stop(section_number, paragraph_number, "footnote")
        if any(_run_flags(run)[3] for run in runs if "content" in run):
            _stop(section_number, paragraph_number, "hyperlink")

        if not stripped:
            if in_attendance and attendance_groups:
                items.append(
                    {
                        "kind": "attendance",
                        "label": ATTENDANCE_LABEL,
                        "groups": attendance_groups,
                    }
                )
                attendance_groups = []
                in_attendance = False
            paragraph_number += 1
            continue

        if named == HEADING_NAMED_STYLE:
            if in_attendance and attendance_groups:
                items.append(
                    {
                        "kind": "attendance",
                        "label": ATTENDANCE_LABEL,
                        "groups": attendance_groups,
                    }
                )
                attendance_groups = []
            section_number += 1
            in_attendance = False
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
            paragraph_number += 1
            continue
        if in_attendance:
            if attendance_groups:
                items.append(
                    {
                        "kind": "attendance",
                        "label": ATTENDANCE_LABEL,
                        "groups": attendance_groups,
                    }
                )
            in_attendance = False

        if stripped.startswith("Presented by "):
            items.append({"kind": "presenter", "text": stripped})
            paragraph_number += 1
            continue

        if stripped.startswith("Motion:"):
            if exclude_executive_session_discussion and _is_enter_motion(stripped):
                in_executive_session = True
            body, verdict = _motion_body_and_verdict(stripped)
            motion: dict[str, Any] = {"kind": "motion", "body": body}
            if verdict:
                motion["verdict"] = verdict
            items.append(motion)
            if exclude_executive_session_discussion and _is_leave_motion(stripped):
                in_executive_session = False
            paragraph_number += 1
            continue

        if stripped == "Executive session concluded":
            items.append(
                {
                    "kind": "paragraph",
                    "text": "Executive session concluded",
                    "italic": True,
                }
            )
            in_executive_session = False
            paragraph_number += 1
            continue

        if in_executive_session and exclude_executive_session_discussion:
            paragraph_number += 1
            continue

        is_special = stripped.startswith("Motion:") or stripped.startswith(
            "Presented by "
        )
        if (
            not is_special
            and stripped != "Executive session concluded"
            and _has_mixed_character_style(runs)
            and not _whole_italic(runs, text)
        ):
            # Attendance category bold is handled above. Ordinary body and
            # bullets may not carry inline character styles.
            if paragraph.get("bullet") is None or not stripped.endswith(":"):
                _stop(
                    section_number,
                    paragraph_number,
                    "inline bold, italic, or underline",
                )

        if paragraph.get("bullet") is not None:
            level = int((paragraph.get("bullet") or {}).get("nestingLevel") or 0)
            items.append({"kind": "bullet", "level": level, "text": stripped})
        elif _whole_italic(runs, text):
            items.append({"kind": "paragraph", "text": stripped, "italic": True})
        else:
            items.append({"kind": "paragraph", "text": stripped})
        paragraph_number += 1

    if in_attendance and attendance_groups:
        items.append(
            {
                "kind": "attendance",
                "label": ATTENDANCE_LABEL,
                "groups": attendance_groups,
            }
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
        text = " ".join(paragraph_text(paragraph).split())
        if text:
            lines.append(text)
    return "\n".join(lines)
