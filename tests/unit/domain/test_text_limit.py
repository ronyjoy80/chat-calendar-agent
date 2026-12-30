"""Long replies and labels are cut to the chat app's limit."""

from __future__ import annotations

import unittest

from agent.constants.replies import ReplyText
from agent.domain.text_limit import TextLimit
from tests.constants.values import SampleText


class TextLimitTest(unittest.TestCase):
    """TextLimit keeps short texts and ends cut ones with "…"."""

    def test_a_text_within_the_limit_is_kept(self) -> None:
        self.assertEqual(SampleText.MESSAGE, TextLimit.fit(SampleText.MESSAGE, len(SampleText.MESSAGE)))

    def test_a_longer_text_is_cut_to_the_limit(self) -> None:
        limit = len(SampleText.MESSAGE) - 1
        fitted = TextLimit.fit(SampleText.MESSAGE, limit)
        self.assertEqual(limit, len(fitted))
        self.assertTrue(fitted.endswith(ReplyText.ELLIPSIS))
