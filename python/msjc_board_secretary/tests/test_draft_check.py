"""Draft-check warnings. Standard library only."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from msjc_board_secretary.draft_check import draft_check_warnings  # noqa: E402
from msjc_board_secretary.schema import load_minutes_document  # noqa: E402

SAMPLE = Path(__file__).resolve().parents[1] / "sample_minutes.json"


def _minutes(*middle: dict, attendance: dict | None = None) -> dict:
    block = attendance or {
        "kind": "attendance",
        "label": "In attendance:",
        "groups": [
            {"category": "Officers", "names": ["Sam Ortiz"]},
            {"category": "Trustees", "names": ["Alex Rivera", "Jordan Hale"]},
            {"category": "Not in attendance", "names": ["Taylor Morgan"]},
            {"category": "Others", "names": ["Rabbi Mendes"]},
        ],
    }
    return {
        "schemaVersion": 1,
        "items": [
            block,
            *middle,
            {"kind": "section", "title": "Old Business"},
            {"kind": "paragraph", "text": "None."},
            {"kind": "section", "title": "New Business"},
            {"kind": "paragraph", "text": "None."},
            {"kind": "section", "title": "Adjournment"},
            {
                "kind": "motion",
                "body": "Alex Rivera moves to adjourn. Jordan Hale seconds. Passed.",
                "verdict": "passes",
            },
        ],
    }


def _warnings(*middle: dict, attendance: dict | None = None) -> tuple[str, ...]:
    doc = load_minutes_document(_minutes(*middle, attendance=attendance))
    return draft_check_warnings(doc)


class DraftCheckTests(unittest.TestCase):
    def test_sample_has_no_warnings(self) -> None:
        doc = load_minutes_document(json.loads(SAMPLE.read_text(encoding="utf-8")))
        self.assertEqual(draft_check_warnings(doc), ())

    def test_filled_minutes_are_not_flagged(self) -> None:
        warnings = _warnings(
            {"kind": "bullet", "level": 0, "text": "Hall rental"},
            {
                "kind": "bullet",
                "level": 1,
                "text": "Jordan Hale said the volunteer schedule covers the hall rental.",
            },
            {
                "kind": "bullet",
                "level": 1,
                "text": "Alex Rivera said the board discussed Taylor Morgan.",
            },
            {
                "kind": "bullet",
                "level": 1,
                "text": "Rabbi Mendes said to leave the guest welcome as announced.",
            },
            {
                "kind": "motion",
                "body": "Alex Rivera moves to accept the March minutes. Jordan Hale seconds. Passed.",
                "verdict": "passes",
            },
            {
                "kind": "motion",
                "body": "Sam Ortiz moves to table the quote. No second.",
            },
        )
        self.assertEqual(warnings, ())

    def test_leftover_skeleton_text_is_a_warning(self) -> None:
        warnings = _warnings({"kind": "bullet", "level": 1, "text": "Hall rental TBD"})
        self.assertTrue(any("leftover skeleton text" in warning for warning in warnings))
        self.assertTrue(any("TBD" in warning for warning in warnings))

    def test_todo_and_unassigned_board_are_skeleton_warnings(self) -> None:
        todo = _warnings({"kind": "paragraph", "text": "TODO fill the dinner count."})
        self.assertTrue(any("TODO" in warning for warning in todo))
        unassigned = _warnings(
            attendance={
                "kind": "attendance",
                "label": "In attendance:",
                "groups": [
                    {
                        "category": "Full board (unassigned)",
                        "names": ["Alex Rivera"],
                    }
                ],
            }
        )
        self.assertTrue(any("Full board (unassigned)" in warning for warning in unassigned))

    def test_ordinary_words_are_not_skeleton_text(self) -> None:
        warnings = _warnings(
            {"kind": "bullet", "level": 1, "text": "The board tabled the rental TBDX item."},
            {"kind": "paragraph", "text": "Delivered by Sam Ortiz."},
        )
        self.assertFalse(any("leftover skeleton text" in warning for warning in warnings))

    def test_motion_with_no_recorded_outcome_is_a_warning(self) -> None:
        warnings = _warnings(
            {
                "kind": "motion",
                "body": "Alex Rivera moves to raise dues. Jordan Hale seconds.",
            }
        )
        self.assertTrue(any("no recorded outcome" in warning for warning in warnings))

    def test_recorded_outcomes_are_not_flagged(self) -> None:
        for body, verdict in (
            ("Alex Rivera moves to raise dues. Jordan Hale seconds. Passed.", "passes"),
            ("Alex Rivera moves to raise dues. Voted down.", "fails"),
            ("Alex Rivera moves to raise dues. No second.", None),
            ("Alex Rivera moves to raise dues. Passed.", None),
        ):
            item = {"kind": "motion", "body": body}
            if verdict:
                item["verdict"] = verdict
            warnings = _warnings(item)
            self.assertFalse(
                any("no recorded outcome" in warning for warning in warnings),
                body,
            )

    def test_unlisted_full_name_credited_with_speaking_is_a_warning(self) -> None:
        warnings = _warnings(
            {"kind": "bullet", "level": 1, "text": "Casey Nguyen said the hall is open."}
        )
        self.assertTrue(any("Casey Nguyen" in warning for warning in warnings))

    def test_unlisted_mover_and_guest_are_warnings(self) -> None:
        mover = _warnings(
            {
                "kind": "motion",
                "body": "Casey Nguyen moves to adjourn. Jordan Hale seconds. Passed.",
                "verdict": "passes",
            }
        )
        self.assertTrue(any("Casey Nguyen" in warning for warning in mover))
        guest = _warnings(
            {"kind": "presenter", "text": "Presented by Casey Nguyen."}
        )
        self.assertTrue(any("Casey Nguyen" in warning for warning in guest))

    def test_listed_speakers_are_not_flagged_after_titles_or_sentence_breaks(self) -> None:
        for text in (
            "Yesterday Alex Rivera said the hall is open.",
            "Rabbi Alex Rivera said the hall is open.",
            "President Sam Ortiz reported the hall is open.",
            "The Education Committee reported the hall is open.",
            "The board spoke to Alex Rivera. Sam Ortiz said the hall is open.",
        ):
            warnings = _warnings({"kind": "bullet", "level": 1, "text": text})
            self.assertFalse(
                any("not in the attendance list" in warning for warning in warnings),
                (text, warnings),
            )

    def test_unlisted_speaker_still_warns_after_a_title_or_filler_word(self) -> None:
        for text in (
            "Casey Nguyen said the hall is open.",
            "Yesterday Casey Nguyen said the hall is open.",
            "Rabbi Casey Nguyen said the hall is open.",
            "Casey Nguyen Jr. said the hall is open.",
            "Casey Nguyen, Jr. said the hall is open.",
        ):
            warnings = _warnings({"kind": "bullet", "level": 1, "text": text})
            self.assertTrue(
                any("Casey Nguyen" in warning for warning in warnings),
                (text, warnings),
            )

    def test_listed_speaker_matches_a_dotted_title_or_leading_adverb(self) -> None:
        attendance = {
            "kind": "attendance",
            "label": "In attendance:",
            "groups": [
                {"category": "Officers", "names": ["Sam Ortiz"]},
                {"category": "Trustees", "names": ["Dr. Alex Rivera", "Jordan Hale"]},
            ],
        }
        for text in (
            "Dr. Alex Rivera said the hall is open.",
            "Alex Rivera said the hall is open.",
            "Recently Alex Rivera said the hall is open.",
            "Previously Jordan Hale said the hall is open.",
            "Currently Sam Ortiz said the hall is open.",
        ):
            warnings = _warnings(
                {"kind": "bullet", "level": 1, "text": text},
                attendance=attendance,
            )
            self.assertFalse(
                any("not in the attendance list" in warning for warning in warnings),
                (text, warnings),
            )

    def test_organization_thanks_are_not_unlisted_speakers(self) -> None:
        for text in (
            "The Jewish Federation thanked the board.",
            "The Community Center thanked the board.",
            "The Hebrew School thanked the board.",
            "The Men's Club thanked the board.",
        ):
            warnings = _warnings({"kind": "bullet", "level": 1, "text": text})
            self.assertFalse(
                any("not in the attendance list" in warning for warning in warnings),
                (text, warnings),
            )

    def test_listed_guest_and_mentions_are_not_flagged(self) -> None:
        listed = _warnings(
            {"kind": "bullet", "level": 1, "text": "Rabbi Mendes said the hall is open."}
        )
        self.assertFalse(any("Rabbi Mendes" in warning for warning in listed))
        mention = _warnings(
            {
                "kind": "bullet",
                "level": 1,
                "text": "Alex Rivera said the board discussed Casey Nguyen.",
            }
        )
        self.assertFalse(any("Casey Nguyen" in warning for warning in mention))
        first_name = _warnings(
            {"kind": "bullet", "level": 1, "text": "Casey said the hall is open."}
        )
        self.assertFalse(any("Casey" in warning for warning in first_name))
        topic = _warnings({"kind": "bullet", "level": 0, "text": "Hall rental"})
        self.assertEqual(topic, ())

    def test_loaded_or_slangy_word_is_a_warning(self) -> None:
        warnings = _warnings(
            {"kind": "bullet", "level": 1, "text": "Jordan Hale said the idea was stupid."}
        )
        self.assertTrue(any("stupid" in warning for warning in warnings))

    def test_ordinary_discussion_is_not_a_loaded_word(self) -> None:
        warnings = _warnings(
            {
                "kind": "bullet",
                "level": 1,
                "text": "Jordan Hale said the classic hall rental is too low.",
            },
            {"kind": "paragraph", "text": "Hello from the events committee."},
        )
        self.assertFalse(any("loaded or slangy" in warning for warning in warnings))

    def test_minutes_style_slang_entries_are_warnings(self) -> None:
        cases = (
            ("Jordan Hale said gimme the hall key.", "gimme"),
            ("Alex Rivera said the quote was dinged.", "dinged"),
            ("Sam Ortiz said not to badger the vendor.", "badger"),
            ("Jordan Hale said the vendor was badgered.", "badgered"),
            ("Alex Rivera said the badgering should stop.", "badgering"),
            ("Sam Ortiz said the fees were nickel-and-diming.", "nickel-and-diming"),
            ("Jordan Hale said the fees were nickel and diming.", "nickel and diming"),
        )
        for text, entry in cases:
            warnings = _warnings({"kind": "bullet", "level": 1, "text": text})
            self.assertTrue(
                any(entry in warning and "loaded or slangy" in warning for warning in warnings),
                text,
            )

    def test_longer_word_containing_a_slang_entry_is_not_flagged(self) -> None:
        warnings = _warnings(
            {
                "kind": "bullet",
                "level": 1,
                "text": "Jordan Hale said the badgeredquote was late.",
            },
            {"kind": "paragraph", "text": "Alex Rivera asked for a gimmee key."},
        )
        self.assertFalse(any("loaded or slangy" in warning for warning in warnings))
