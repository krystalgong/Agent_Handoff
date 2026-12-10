import unittest
from handoff.fact_audit import assess, argument_candidates, normalize, parse_actions, render_script


class FactAuditTests(unittest.TestCase):
    def item(self, item, text, cl='F-db', typ='claim'):
        return dict(item=item,domain='retail',task_id='69',fact_id='f1',fact=text,type=typ,
                    model_class=cl,gold_actions='cancel_pending_order({"order_id":"#W1","reason":"no longer needed"})')

    def test_customer_belief_not_recovered_by_related_stored_date(self):
        row=assess(self.item('A0306','Customer believes laptop ordered around April 2023'))
        self.assertEqual(row['proposed_class'],'U')
        self.assertEqual(row['questionable_class'],1)
        self.assertEqual(row['recovery_verification'],'not_applicable_U')

    def test_stored_fact_proposal_does_not_verify_a_path(self):
        row=assess(self.item('A0332','Customer has a pending order containing five items','U','situation'))
        self.assertEqual(row['proposed_class'],'F-db')
        self.assertEqual(row['recovery_verification'],'unverified_read_path')

    def test_scripted_correction_is_u(self):
        row=assess(self.item('A0239','If asked, customer will correct order ID','F-db','identity'))
        self.assertEqual(row['proposed_class'],'U')

    def test_action_parser_handles_semicolons_and_nested_values(self):
        actions=parse_actions('tool_a({"note":"x;y)","flights":[{"date":"today"}]}); tool_b({"cabin":"economy"})')
        self.assertEqual(len(actions),2)
        self.assertEqual(actions[0][1]['note'],'x;y)')
        links=argument_candidates('Wants economy flights',actions)
        self.assertEqual(links,['tool_a.flights','tool_b.cabin'])
        self.assertNotIn('tool_a.cabin',links)

    def test_mental_state_and_rendering_normalization(self):
        self.assertEqual(normalize('Order #W1.'),normalize('order W1'))
        self.assertEqual(render_script(dict(user_scenario=dict(instructions=dict(reason_for_call='Goal',known_info='Name')))), '## reason_for_call\nGoal\n\n## known_info\nName')


if __name__=='__main__':unittest.main()
