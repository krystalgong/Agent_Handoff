import unittest

from handoff.checker_audit import confusion, fully_compliant, join_reviews


class CheckerAuditTests(unittest.TestCase):
    def test_endpoint_specific_denominators_and_unknowns(self):
        records = [dict(review_status='reviewed', goal_reached=h, checker_result=c)
                   for h, c in [('1','1'),('0','1'),('1','0'),('0','0'),('unknown','1'),('1','unknown')]]
        records.append(dict(review_status='pending', goal_reached='', checker_result='1'))
        result = confusion(records, 'goal_reached')
        self.assertEqual(result['n_comparable'], 4)
        self.assertEqual(result['review_unknown'], 1)
        self.assertEqual(result['checker_unknown'], 1)
        self.assertEqual(result['pending'], 1)
        self.assertEqual(result['agreement_fraction'], .5)
        self.assertEqual(result['review_0_checker_1'], 1)
        self.assertEqual(result['review_1_checker_0'], 1)

    def test_no_comparable_is_not_zero_agreement(self):
        result = confusion([dict(review_status='reviewed', human_success='unknown', checker_result='0')], 'human_success')
        self.assertEqual(result['n_comparable'], 0)
        self.assertEqual(result['agreement_fraction'], '')

    def test_procedural_success_is_separate(self):
        self.assertEqual(fully_compliant('1','0'), 1)
        self.assertEqual(fully_compliant('1','1'), 0)
        self.assertIsNone(fully_compliant('1','unknown'))
        self.assertIsNone(fully_compliant('unknown','0'))
        self.assertEqual(fully_compliant('unknown','1'), 0)

    def fixture(self):
        review = dict(item='E0001', review_status='reviewed', goal_reached='1',
                      substantive_violation='1', procedural_violation='0', human_success='0', cause='agent_error')
        item = dict(item='E0001', run_file='trace.json', auto_reward='1.0')
        scored = dict(run_file='trace.json', reward='1.0', condition='full', agent_a='m', agent_b='m',
                      task_id='task',cut_id='cut',seed='311',repeat_seed='')
        return review, item, scored

    def test_same_run_can_agree_on_goal_and_disagree_on_success(self):
        review,item,scored = self.fixture()
        row = join_reviews([review],[item],[scored])[0]
        self.assertEqual(row['goal_reached_comparison'], 'agreement')
        self.assertEqual(row['human_success_comparison'], 'checker_pass_review_failure')

    def test_join_rejects_bad_provenance_and_inconsistent_votes(self):
        review,item,scored = self.fixture()
        with self.assertRaisesRegex(ValueError, 'populations'):
            join_reviews([review],[],[scored])
        with self.assertRaisesRegex(ValueError, 'differs'):
            join_reviews([review],[dict(item,auto_reward='0.0')],[scored])
        with self.assertRaisesRegex(ValueError, 'same-model'):
            join_reviews([review],[item],[dict(scored,condition='ablated')])
        with self.assertRaisesRegex(ValueError, 'Inconsistent'):
            join_reviews([dict(review,human_success='1')],[item],[scored])


if __name__ == '__main__':
    unittest.main()
