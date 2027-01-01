"""Draft tab reader. Standard library only."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from msjc_board_secretary.draft_reader import DraftReadError, read_minutes_tab  # noqa: E402


def _para(
    text: str,
    *,
    named: str = "NORMAL_TEXT",
    bullet: dict | None = None,
    style: dict | None = None,
) -> dict:
    run = {"textRun": {"content": text + "\n", "textStyle": style or {}}}
    paragraph = {"paragraphStyle": {"namedStyleType": named}, "elements": [run]}
    if bullet is not None:
        paragraph["bullet"] = bullet
    return {"paragraph": paragraph}


def clean_tab() -> dict:
    return {
        "tabProperties": {"title": "Minutes", "tabId": "tab-minutes"},
        "documentTab": {
            "body": {
                "content": [
                    {"sectionBreak": {}},
                    _para("April 12, 2026"),
                    _para(
                        "Example Community Center\vBoard of Trustees – April 2026 Meeting Minutes"
                    ),
                    _para("In attendance:"),
                    _para(
                        "Officers: Sam Ortiz",
                        bullet={"listId": "att", "nestingLevel": 0},
                    ),
                    _para(
                        "Trustees: Alex Rivera, Jordan Hale",
                        bullet={"listId": "att", "nestingLevel": 0},
                    ),
                    _para(
                        "Not in attendance: Taylor Morgan",
                        bullet={"listId": "att", "nestingLevel": 0},
                    ),
                    _para(""),
                    _para("Accept Minutes", named="HEADING_3"),
                    _para("Presented by Alex Rivera.", style={"italic": True}),
                    _para(
                        "Motion: Alex Rivera moves to accept the March minutes. Jordan Hale seconds. Passed. Motion Passes."
                    ),
                    _para(""),
                    _para("Old Business", named="HEADING_3"),
                    _para("None."),
                    _para(""),
                    _para("New Business", named="HEADING_3"),
                    _para("None."),
                    _para(""),
                    _para("Adjournment", named="HEADING_3"),
                    _para("None."),
                ]
            }
        },
    }


class DraftReaderTests(unittest.TestCase):
    def test_clean_tab_parses_to_schema(self) -> None:
        raw = read_minutes_tab(clean_tab(), open_comments=[])
        kinds = [item["kind"] for item in raw["items"]]
        self.assertEqual(raw["schemaVersion"], 1)
        self.assertIn("masthead", kinds)
        self.assertIn("attendance", kinds)
        self.assertEqual(kinds.count("section"), 4)

    def test_inline_bold_stops_with_section_and_paragraph(self) -> None:
        tab = clean_tab()
        tab["documentTab"]["body"]["content"].insert(
            9,
            _para("Hall rental", bullet={"listId": "body"}, style={"bold": True}),
        )
        with self.assertRaises(DraftReadError) as caught:
            read_minutes_tab(tab, open_comments=[])
        message = str(caught.exception)
        self.assertIn("section", message)
        self.assertIn("paragraph", message)
        self.assertNotIn("Hall rental", message)

    def test_bold_bullet_ending_in_colon_still_stops(self) -> None:
        tab = clean_tab()
        tab["documentTab"]["body"]["content"].insert(
            9,
            _para("Hall rental:", bullet={"listId": "body"}, style={"bold": True}),
        )
        with self.assertRaises(DraftReadError):
            read_minutes_tab(tab, open_comments=[])

    def test_pending_suggestion_and_open_comment_stop(self) -> None:
        tab = clean_tab()
        tab["documentTab"]["body"]["content"][1]["paragraph"]["elements"][0]["textRun"][
            "suggestedInsertionIds"
        ] = ["sug-fictional-1"]
        with self.assertRaises(DraftReadError) as caught:
            read_minutes_tab(tab, open_comments=[])
        self.assertIn("pending suggestions", str(caught.exception))
        with self.assertRaises(DraftReadError) as comments:
            read_minutes_tab(clean_tab(), open_comments=[{"id": "c1"}])
        self.assertIn("open comments", str(comments.exception))

    def test_table_and_smart_chip_stop(self) -> None:
        tab = clean_tab()
        tab["documentTab"]["body"]["content"].append({"table": {"tableRows": []}})
        with self.assertRaises(DraftReadError) as caught:
            read_minutes_tab(tab, open_comments=[])
        self.assertIn("table", str(caught.exception))

        chip = clean_tab()
        chip["documentTab"]["body"]["content"][9]["paragraph"]["elements"].insert(
            0, {"person": {"personId": "fictional"}}
        )
        with self.assertRaises(DraftReadError) as chip_caught:
            read_minutes_tab(chip, open_comments=[])
        self.assertIn("smart chip", str(chip_caught.exception))

    def test_flat_attendance_names_are_kept(self) -> None:
        tab = {
            "documentTab": {
                "body": {
                    "content": [
                        _para("April 12, 2026"),
                        _para(
                            "Example Community Center\vBoard of Trustees – April 2026 Meeting Minutes"
                        ),
                        _para("In attendance:"),
                        _para(
                            "Sam Ortiz, Alex Rivera",
                            bullet={"listId": "att", "nestingLevel": 0},
                        ),
                        _para(""),
                        _para("Accept Minutes", named="HEADING_3"),
                        _para("Presented by Alex Rivera.", style={"italic": True}),
                        _para(
                            "Motion: Alex Rivera moves to accept the March minutes. Jordan Hale seconds. Passed. Motion Passes."
                        ),
                        _para(""),
                        _para("Old Business", named="HEADING_3"),
                        _para("None."),
                        _para(""),
                        _para("New Business", named="HEADING_3"),
                        _para("None."),
                        _para(""),
                        _para("Adjournment", named="HEADING_3"),
                        _para("None."),
                    ]
                }
            }
        }
        raw = read_minutes_tab(tab, open_comments=[])
        attendance = next(item for item in raw["items"] if item["kind"] == "attendance")
        self.assertEqual(attendance["names"], ["Sam Ortiz", "Alex Rivera"])

    def test_executive_session_discussion_stops_transfer(self) -> None:
        tab = clean_tab()
        content = tab["documentTab"]["body"]["content"]
        index = next(
            i
            for i, element in enumerate(content)
            if (element.get("paragraph") or {})
            .get("elements", [{}])[0]
            .get("textRun", {})
            .get("content", "")
            .startswith("Old Business")
        )
        content[index:index] = [
            _para(
                "Motion: Alex Rivera moves into executive session. Jordan Hale seconds. Passed. Motion Passes."
            ),
            _para("Confidential topic", bullet={"listId": "body", "nestingLevel": 0}),
            _para(
                "Motion: Alex Rivera moves to leave executive session. Jordan Hale seconds. Passed. Motion Passes."
            ),
            _para("Executive session concluded", style={"italic": True}),
        ]
        with self.assertRaises(DraftReadError) as caught:
            read_minutes_tab(tab, open_comments=[])
        self.assertIn("executive-session", str(caught.exception))
        self.assertNotIn("Confidential", str(caught.exception))

    def test_placeholder_is_left_for_shape_checks(self) -> None:
        tab = clean_tab()
        tab["documentTab"]["body"]["content"].insert(9, _para("___"))
        raw = read_minutes_tab(tab, open_comments=[])
        self.assertTrue(any(item.get("text") == "___" for item in raw["items"]))


if __name__ == "__main__":
    unittest.main()
