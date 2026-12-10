import unittest

from handoff.edit_review import changes, normalized_lines, render_packet, suggestions


class EditReviewTests(unittest.TestCase):
    def test_noop_is_not_valid_removal(self):
        stats=changes('Target remains','Target remains')
        self.assertFalse(stats['actual_text_changed'])
        self.assertEqual(suggestions(1,stats),('0','0'))

    def test_whitespace_does_not_prove_semantic_removal(self):
        stats=changes('Wants  EWR\n','Wants EWR  \n')
        self.assertTrue(stats['actual_text_changed'])
        self.assertFalse(stats['normalized_text_changed'])

    def test_markers_separate_from_content_changes(self):
        stats=changes('Needs 10x zoom and unchanged options','NOTE:\nNeeds 10x zoom')
        self.assertEqual(stats['added_edit_markers'],['NOTE:'])
        self.assertEqual(stats['removed_lines'],1)

    def test_known_retention_and_collateral_are_independent(self):
        stats=changes('before','after')
        self.assertEqual(suggestions(103,stats),('0','0'))
        self.assertEqual(suggestions(3,stats),('1','1'))
        self.assertEqual(suggestions(24,stats)[0],'unknown')

    def test_evidence_retains_full_original_and_edited_text(self):
        item=dict(item='D0000',target='target',condition='note-U',cut_id='cut',
                  original='original ```text\n'+ 'x'*20000,edited='edited\nNOTE:')
        packet=render_packet(item,changes(item['original'],item['edited']),'source')
        self.assertIn(item['original'],packet)
        self.assertIn(item['edited'],packet)
        self.assertIn('````text',packet)
        self.assertIn('Separate draft',packet)


if __name__=='__main__':unittest.main()
