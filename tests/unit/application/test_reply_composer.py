"""The words of the replies: what is proposed, what was done, what is asked, and when."""

from __future__ import annotations

import unittest

from agent.application.reply_composer import ReplyComposer
from agent.constants.calendar import EventColourId
from agent.constants.categories import ChangeKind, ColourWord
from agent.constants.replies import ChangeLine, ReplyText
from agent.constants.time import WhenText
from agent.domain.change_text import ChangeText
from agent.domain.models import EventPatch, EventTiming, ProposedChange
from tests.constants.replies import ReplySample
from tests.constants.values import SampleText, SampleTime
from tests.support.samples import SampleData


class ReplyComposerTest(unittest.TestCase):
    """ReplyComposer describes events the way a person reads them."""

    def setUp(self) -> None:
        self.composer = ReplyComposer()

    def test_timed_event(self) -> None:
        timing = EventTiming(
            SampleData.local(SampleTime.START_LOCAL), SampleData.local(SampleTime.END_LOCAL), None, False
        )
        self.assertEqual(ReplySample.TIMED, self.composer.when(timing))

    def test_all_day_event(self) -> None:
        timing = EventTiming(None, None, SampleData.day(SampleTime.DAY), False)
        self.assertEqual(ReplySample.ALL_DAY, self.composer.when(timing))

    def test_event_without_a_date(self) -> None:
        timing = EventTiming(None, None, SampleData.day(SampleTime.TODAY), True)
        self.assertEqual(WhenText.NEEDS_DATE, self.composer.when(timing))

    def test_proposal_lists_each_change_then_the_clashes(self) -> None:
        changes = [
            ProposedChange(ChangeKind.CREATE, draft=SampleData.draft()),
            ProposedChange(ChangeKind.UPDATE, target=SampleData.entry(), patch=EventPatch(colour_id=EventColourId.TOMATO)),
            ProposedChange(ChangeKind.DELETE, target=SampleData.entry()),
        ]
        lines = self.composer.proposal(changes, [SampleData.busy()]).splitlines()
        colour = ReplyText.CHANGE_COLOUR.format(ColourWord.RED.value)
        expected = [
            ReplyText.PROPOSAL_HEADER,
            ChangeLine.PROPOSED[ChangeKind.CREATE].format(title=SampleText.TITLE, when=ReplySample.TIMED),
            ChangeLine.PROPOSED[ChangeKind.UPDATE].format(title=SampleText.TITLE, when=ReplySample.TIMED, changes=colour),
            ChangeLine.PROPOSED[ChangeKind.DELETE].format(title=SampleText.TITLE, when=ReplySample.TIMED),
            ReplyText.CLASH_HEADER,
            ReplyText.CLASH_LINE.format(title=SampleText.BUSY_TITLE, when=self.composer.when(SampleData.busy().timing)),
            ReplyText.PROPOSAL_FOOTER,
        ]
        self.assertEqual(expected, lines)

    def test_proposal_without_clashes_has_no_clash_header(self) -> None:
        body = self.composer.proposal([ProposedChange(ChangeKind.DELETE, target=SampleData.entry())], [])
        self.assertNotIn(ReplyText.CLASH_HEADER, body)

    def test_done_names_the_event_as_it_was_and_what_changed(self) -> None:
        moved = SampleData.timed(SampleTime.MOVED_START_LOCAL, SampleTime.MOVED_END_LOCAL)
        change = ProposedChange(
            ChangeKind.UPDATE, target=SampleData.entry(), patch=EventPatch(title=SampleText.NEW_TITLE, timing=moved)
        )
        line = self.composer.done_line(change)
        self.assertEqual(
            ChangeLine.DONE[ChangeKind.UPDATE].format(
                title=SampleText.TITLE,
                when=ReplySample.TIMED,
                changes=ChangeText().patch(EventPatch(title=SampleText.NEW_TITLE, timing=moved)),
            ),
            line,
        )
        self.assertEqual([ReplyText.DONE_HEADER, line], self.composer.done([line], added=False).splitlines())
        self.assertEqual(ReplyText.UNDO_HINT, self.composer.done([line], added=True).splitlines()[-1])

    def test_question_and_gone_line(self) -> None:
        self.assertEqual([SampleText.QUESTION, ReplyText.QUESTION_FOOTER], self.composer.question(SampleText.QUESTION).splitlines())
        self.assertEqual(ReplyText.GONE_LINE.format(title=SampleText.TITLE), self.composer.gone_line(SampleData.entry()))

    def test_fixed_replies(self) -> None:
        self.assertEqual(ReplyText.UNDONE.format(3), self.composer.undone(3))
        self.assertEqual(ReplyText.UNDO_NOTHING, self.composer.undo_nothing())
        self.assertEqual(ReplyText.UNSUPPORTED, self.composer.unsupported())
        self.assertEqual(ReplyText.AUDIO_TOO_LONG, self.composer.audio_too_long())
        self.assertEqual(ReplyText.FAILED, self.composer.failed())
        self.assertEqual(ReplyText.DECLINED, self.composer.declined())
        self.assertEqual(ReplyText.NOTHING_WAITING, self.composer.nothing_waiting())
        self.assertEqual(ReplyText.STALE, self.composer.stale())
        self.assertEqual(ReplyText.REPLACED, self.composer.replaced())
        self.assertEqual(ReplyText.NO_TARGET, self.composer.no_target())
        self.assertEqual(ReplyText.BUTTON_UNKNOWN, self.composer.button_unknown())
