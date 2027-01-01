"""Live-tab proofread. Standard library only."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from msjc_board_secretary.text_check import proofread_paragraph  # noqa: E402


class TextCheckTests(unittest.TestCase):
    def _check(self, text: str, *, bullet: bool = False) -> list[str]:
        return proofread_paragraph(
            text,
            section_number=2,
            paragraph_number=8,
            kind="bullet" if bullet else "body",
            is_bullet=bullet,
        )

    def test_clean_sentence_is_quiet(self) -> None:
        self.assertEqual(
            self._check("Jordan Hale said the hall rental covers 2026. Next year is later."),
            [],
        )

    def test_abbreviations_decimals_and_urls_are_not_missing_spaces(self) -> None:
        self.assertEqual(
            self._check("See Mr. Ortiz at 3.5 percent, e.g. the 9 a.m. slot."),
            [],
        )
        self.assertEqual(self._check("The packet is at https://example.test/a.b"), [])
        self.assertEqual(self._check("J. K. Hale said the hall is open."), [])
        self.assertEqual(self._check("Write to clerk@example.test today."), [])
        self.assertEqual(self._check("US flags were posted."), [])

    def test_quoted_policy_we_is_exempt(self) -> None:
        self.assertEqual(
            self._check('The policy says "we will post the schedule."'),
            [],
        )

    def test_apostrophes_do_not_hide_first_person(self) -> None:
        findings = self._check("Don't hide we between apostrophes, the board said.")
        self.assertTrue(any("first-person wording" in item for item in findings))

    def test_mechanical_errors_are_flagged_without_the_sentence(self) -> None:
        findings = self._check(" The board  agreed,, and and we left.", bullet=True)
        joined = "\n".join(findings)
        self.assertIn("section 2 paragraph 8", joined)
        self.assertIn("leading space", joined)
        self.assertIn("double space", joined)
        self.assertIn("repeated punctuation", joined)
        self.assertIn("repeated adjacent word", joined)
        self.assertIn("first-person wording", joined)
        self.assertNotIn("board", joined)

    def test_empty_bullet_is_flagged(self) -> None:
        findings = self._check("   ", bullet=True)
        self.assertTrue(any("empty bullet" in item for item in findings))

    def test_missing_space_after_period_is_flagged(self) -> None:
        findings = self._check("going forward.and into the filings.")
        self.assertTrue(any("missing space after punctuation" in item for item in findings))
        self.assertFalse(any("going forward" in item for item in findings))


if __name__ == "__main__":
    unittest.main()
