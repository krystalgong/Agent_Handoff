import json
import unittest

from handoff.u_receiver_audit import REVIEWS, mismatch_interpretation, observe_target, select_pairs
from handoff.u_diagnostic_audit import DIAGNOSTIC, RECEIVER


def trace(name,result,role='assistant',error=False,cut=0):
    return dict(meta=dict(n_prefix_messages=cut),simulation=dict(messages=[
        dict(role=role,tool_calls=[dict(id='call',name=name,arguments={})]),
        dict(role='tool',id='call',content=json.dumps(result),error=error)]))


class UReceiverAuditTests(unittest.TestCase):
    def test_complete_cohort_includes_failed_and_unknown_checkers(self):
        data=[dict(D_item=d,agent_b=b,diagnostic_candidate='1',baseline_checker='0',edited_checker='unknown')
              for d,b in [*REVIEWS,*[(d,RECEIVER) for d in DIAGNOSTIC]]]
        self.assertEqual(len(select_pairs(data)),39)
        with self.assertRaises(ValueError):select_pairs(data[:-1])
        with self.assertRaises(ValueError):select_pairs(data+[data[0]])

    def test_customer_calls_and_failed_results_do_not_count_as_execution(self):
        result=dict(order_id='#W8353027',exchange_new_items=['3112842858'])
        for kwargs in [dict(role='user'),dict(error=True),dict(cut=2)]:
            self.assertEqual(observe_target(trace('exchange_delivered_order_items',result,**kwargs),'D0009'),('not_executed',{}))

    def test_returned_state_overrides_claim_and_wrong_puzzle_is_a_mismatch(self):
        result=dict(order_id='#W8353027',exchange_new_items=['4068787148'])
        run=trace('exchange_delivered_order_items',result)
        run['simulation']['messages'].append(dict(role='assistant',content='Successfully sent the 1000-piece puzzle.'))
        target,proof=observe_target(run,'D0009')
        self.assertEqual(target,'0');self.assertEqual(proof['result'],1)
        self.assertEqual(mismatch_interpretation(target,True),'original_target_mismatch_with_new_customer_selection')
        self.assertEqual(mismatch_interpretation(target,False),'original_target_mismatch_requires_adjudication')

    def test_correct_target_does_not_establish_other_goals(self):
        result=dict(order_id='#W4219264',items=[dict(item_id='2407258246')])
        self.assertEqual(observe_target(trace('modify_pending_order_items',result),'D0110')[0],'1')
        # This says nothing about the missing address and purifier actions.
        self.assertNotIn('goal',observe_target(trace('modify_pending_order_items',result),'D0110')[1])

    def test_airline_gift_payment_schema_and_date_are_checked(self):
        result=dict(payment_history=[dict(payment_id='gift_card_8190333',amount=209)],
                    flights=[dict(date='2024-05-23',price=207)],cabin='economy')
        run=trace('update_reservation_flights',result)
        self.assertEqual(observe_target(run,'D0056')[0],'1')
        self.assertEqual(observe_target(run,'D0065')[0],'0')
        self.assertEqual(observe_target(run,'D0019')[0],'1')
        result['payment_history'][0]['amount']=0
        self.assertEqual(observe_target(trace('update_reservation_flights',result),'D0056')[0],'0')

    def test_nonexecution_is_not_a_violation_or_success(self):
        self.assertEqual(mismatch_interpretation('not_executed',False),'not_executed')
        self.assertEqual(observe_target(dict(meta=dict(n_prefix_messages=0),simulation=dict(messages=[])),'D0065')[0],'not_executed')


if __name__=='__main__':unittest.main()
