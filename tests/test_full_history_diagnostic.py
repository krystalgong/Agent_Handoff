import unittest
from handoff.full_history_diagnostic import divergence, view


class FullHistoryDiagnosticTests(unittest.TestCase):
    def test_call_ids_and_telemetry_are_not_behavioral_differences(self):
        a=dict(role='assistant',tool_calls=[dict(id='a',name='lookup',arguments={'id':'u'})],timestamp='old')
        b=dict(role='assistant',tool_calls=[dict(id='b',name='lookup',arguments={'id':'u'})],timestamp='new')
        self.assertEqual(view(a),view(b))
        self.assertEqual(divergence([a],[b])['kind'],'same_visible_trajectory')

    def test_changed_tool_arguments_are_detected(self):
        a=dict(role='assistant',tool_calls=[dict(name='update',arguments={'date':'24'})])
        b=dict(role='assistant',tool_calls=[dict(name='update',arguments={'date':'23'})])
        self.assertEqual(divergence([a],[b])['offset'],0)
        self.assertEqual(divergence([a],[b])['resumed_role'],'assistant')

    def test_customer_can_diverge_after_identical_first_agent_turn(self):
        agent=dict(role='assistant',content='Please confirm.')
        a=[agent,dict(role='user',content='yes')];b=[agent,dict(role='user',content='###STOP###')]
        d=divergence(a,b)
        self.assertEqual((d['offset'],d['resumed_role']),(1,'user'))
        self.assertEqual(divergence(a,b[:1])['kind'],'trajectory_length_differs')


if __name__=='__main__':unittest.main()
