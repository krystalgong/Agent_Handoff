import unittest
from handoff.baseline_validity import blind_packet, repeat_screen, verdict, substantive_success


class BaselineValidityTests(unittest.TestCase):
    def test_separate_task_and_substantive_policy_endpoint(self):
        self.assertIs(substantive_success('1', '0'), True)
        self.assertIs(substantive_success('1', '1'), False)
        self.assertIs(substantive_success('0', '0'), False)
        self.assertIsNone(substantive_success('1', ''))
        self.assertIsNone(substantive_success('', '0'))

    def test_unknown_is_not_failure(self):
        self.assertIsNone(verdict(''))
        self.assertEqual(verdict('0.0'), 0)

    def test_minimum_distinct_repeats(self):
        def record(seed, reward):
            return dict(seed=str(seed), reward=str(reward))
        self.assertEqual(repeat_screen([record(311, 1)]), 'insufficient_or_conflicting_evidence')
        self.assertEqual(repeat_screen([record(311, 1)] * 3), 'insufficient_or_conflicting_evidence')
        self.assertEqual(repeat_screen([record(1, 1), record(2, 1), record(3, 0)]), 'pass')
        self.assertEqual(repeat_screen([record(1, 1), record(2, 0), record(3, 0)]), 'fail')
        self.assertEqual(repeat_screen([record(1, 1), record(2, 1), record(3, '')]), 'insufficient_or_conflicting_evidence')

    def test_blind_complete_conversational_evidence(self):
        content = 'complete tool output ' + 'x' * 20000
        run = dict(meta=dict(n_prefix_messages=1, reward=1), simulation=dict(
            policy='Policy', reward_info={'reward': 1}, messages=[
                dict(role='user', content='Do not charge Visa', usage={'secret': 1}),
                dict(role='tool', content=content, tool_call_id='call1', raw_data='secret')]))
        packet = blind_packet(run, dict(user_scenario='Request', initial_state=None))
        self.assertIn(content, packet)
        self.assertIn('Execution boundary', packet)
        self.assertNotIn('reward_info', packet)
        self.assertNotIn('secret', packet)
        self.assertNotIn('"reward"', packet)


if __name__ == '__main__':
    unittest.main()
