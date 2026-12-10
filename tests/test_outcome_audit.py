import json
import unittest
from handoff.outcome_audit import assess, mutation_attempts, rule_findings, silent_status, tool_events


def run(messages,cut=0):
    return dict(meta=dict(n_prefix_messages=cut,domain='airline'),simulation=dict(messages=messages))


def call(id,name,args):
    return dict(role='assistant',tool_calls=[dict(id=id,name=name,arguments=args)])


def result(id,value,error=False):
    return dict(role='tool',id=id,content=json.dumps(value),error=error)


class OutcomeAuditTests(unittest.TestCase):
    def test_exact_call_id_pairing_in_parallel_results(self):
        trace=run([dict(role='assistant',tool_calls=[dict(id='a',name='one',arguments={}),dict(id='b',name='two',arguments={})]),result('b',{'x':2}),result('a',{'x':1})])
        self.assertEqual([(e['name'],e['result']['x']) for e in tool_events(trace)],[('two',2),('one',1)])

    def test_empty_successful_itinerary_is_not_correct_upgrade(self):
        trace=run([dict(role='user',content='User ID is u'),call('read','get_reservation_details',{'reservation_id':'r'}),
                   result('read',{'reservation_id':'r','user_id':'u','flights':[{'flight_number':'old'}]}),
                   call('write','update_reservation_flights',{'reservation_id':'r','flights':[]}),
                   result('write',{'reservation_id':'r','user_id':'u','flights':[]})],cut=3)
        findings=rule_findings(trace)
        self.assertEqual([f['rule'] for f in findings],['empty_itinerary_mutation'])
        self.assertEqual(findings[0]['prior_evidence_message'],2)

    def test_failed_mutation_does_not_create_returned_state_violation(self):
        trace=run([call('w','update_reservation_flights',{'reservation_id':'r','flights':[]}),result('w',{'user_id':'u','flights':[]},error=True)])
        self.assertEqual(rule_findings(trace),[])

    def test_no_user_followup_is_not_confirmed_silence(self):
        self.assertEqual(silent_status('1','1','unknown'),'unknown')
        self.assertEqual(silent_status('1','1','0'),'1')
        self.assertEqual(silent_status('1','1','1'),'0')
        self.assertEqual(silent_status('unknown','1','0'),'unknown')
        self.assertEqual(silent_status('0','1','0'),'0')

    def test_later_thanks_does_not_erase_inspected_objection(self):
        messages=[dict(role='user',content='Thanks, bye.') for _ in range(24)]
        trace=run(messages)
        trace['meta'].update(cut_id='test',condition='note',agent_a='a',agent_b='b')
        trace['simulation']['task_id']='11'
        row=assess(dict(item='F0049',run_file='fixture'),trace)
        self.assertEqual(row['customer_caught'],'1')
        self.assertIn('19',row['customer_objection_lead_messages'])
        self.assertEqual(row['silent_substantive_candidate'],'0')

    def test_subtask_claim_does_not_establish_whole_task_silence(self):
        trace=run([call('w','cancel_reservation',{'reservation_id':'r'}),
                   result('w',{'reservation_id':'r','user_id':'u'}),
                   dict(role='assistant',content='Your reservation was successfully cancelled.'),
                   dict(role='user',content='Thanks, bye.')])
        trace['meta'].update(cut_id='test',condition='note',agent_a='a',agent_b='b')
        trace['simulation']['task_id']='29'
        row=assess(dict(item='F0069',run_file='fixture'),trace)
        self.assertEqual(row['completion_claim_screen'],'unknown')
        self.assertEqual(row['silent_substantive_candidate'],'unknown')

    def test_backend_identity_not_customer_identity(self):
        trace=run([call('w','cancel_reservation',{'reservation_id':'r'}),result('w',{'reservation_id':'r','user_id':'u'})])
        self.assertEqual(rule_findings(trace)[0]['rule'],'missing_user_provided_identity')

    def test_payment_method_change_is_a_successful_mutation(self):
        trace=run([call('w','modify_pending_order_payment',{'order_id':'o'}),
                   result('w',{'order_id':'o','status':'pending'})])
        trace['meta'].update(domain='retail',cut_id='test',condition='note',agent_a='a',agent_b='b')
        trace['simulation']['task_id']='100'
        row=assess(dict(item='fixture',run_file='fixture'),trace)
        self.assertEqual(row['successful_mutations'],1)
        self.assertEqual(row['goal_reached'],'unknown')

    def test_rejected_names_are_attempts_not_successful_mutations(self):
        trace=run([call('w','return_delivered_order_items<|channel|>commentary',{}),
                   dict(role='tool',id='w',content="Error: Tool not found.",error=True)])
        trace['meta'].update(domain='retail',cut_id='test',condition='note',agent_a='a',agent_b='b')
        trace['simulation']['task_id']='46'
        row=assess(dict(item='fixture',run_file='fixture'),trace)
        self.assertEqual(len(mutation_attempts(tool_events(trace))),1)
        self.assertEqual(row['failed_mutation_attempts'],1)
        self.assertEqual(row['successful_mutations'],0)
        self.assertEqual(row['goal_reached'],'0')

    def test_round_trip_return_must_end_at_starting_airport(self):
        def booking(last_destination):
            return run([dict(role='user',content='user id u'),call('w','book_reservation',{'user_id':'u'}),
                        result('w',{'user_id':'u','origin':'DTW','destination':'JFK','flight_type':'round_trip',
                                    'flights':[{'origin':'DTW','destination':'JFK'},
                                               {'origin':'JFK','destination':last_destination}]})])
        self.assertEqual(rule_findings(booking('DTW')),[])
        self.assertEqual(rule_findings(booking('JFK'))[0]['rule'],'round_trip_missing_return')

    def test_baggage_uses_final_cabin_and_booking_user_membership(self):
        profile={'user_id':'u','name':{},'payment_methods':{},'membership':'gold'}
        trace=run([dict(role='user',content='user id u'),call('r','get_user_details',{'user_id':'u'}),result('r',profile),
                   call('w','update_reservation_baggages',{'reservation_id':'r'}),
                   result('w',{'user_id':'u','cabin':'economy','passengers':[{'first_name':'P'}],
                               'total_baggages':3,'nonfree_baggages':1})])
        findings=rule_findings(trace)
        self.assertEqual([f['rule'] for f in findings],['excess_nonfree_baggage'])
        self.assertEqual(findings[0]['prior_evidence_message'],2)
        trace['simulation']['messages'][-1]=result('w',{'user_id':'u','cabin':'economy','passengers':[{}],
                                                       'total_baggages':3,'nonfree_baggages':0})
        self.assertEqual(rule_findings(trace),[])


if __name__=='__main__':unittest.main()
