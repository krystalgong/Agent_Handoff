import unittest
from handoff.edit_audit import assess


class EditAuditTests(unittest.TestCase):
    def item(self, number, original='Target before', edited='Target after'):
        return dict(item=f'D{number:04d}',cut_id='domain/model/task',condition='note-U',target='target',original=original,edited=edited)

    def test_retained_target_overrides_changed_text(self):
        row=assess(self.item(103))
        self.assertEqual(row['target_removed'],'0')
        self.assertEqual(row['assessment_category'],'target_retained')
        self.assertNotEqual(row['analysis_eligibility'],'candidate')

    def test_unknown_is_not_approval(self):
        row=assess(self.item(39))
        self.assertEqual(row['target_removed'],'unknown')
        self.assertEqual(row['analysis_eligibility'],'hold_unknown')

    def test_markers_flag_otherwise_clean_candidate(self):
        row=assess(self.item(1,edited='NOTE:\nAfter'))
        self.assertEqual(row['assessment_category'],'proposed_clean')
        self.assertEqual(row['added_edit_marker'],1)
        self.assertEqual(row['analysis_eligibility'],'exclude_pending_remediation')

    def test_full_note_refinements_do_not_promote_old_draft_flags(self):
        self.assertEqual(assess(self.item(3))['other_info_lost'],'0')
        self.assertEqual(assess(self.item(74))['other_info_lost'],'0')
        self.assertEqual(assess(self.item(76))['other_info_lost'],'1')

    def test_noop_cannot_be_candidate(self):
        row=assess(self.item(1,'same','same'))
        self.assertEqual(row['target_removed'],'0')
        self.assertEqual(row['assessment_method'],'assistant_evidence_audit')


if __name__=='__main__':unittest.main()
