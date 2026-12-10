import json
import unittest
from handoff.paired_outcomes import CASES, RECEIVER, compatible_backpacks, eligibility, explicit_choice_pointer, object_transition, outcome, recovery_observed, select_cohort


def trace(value,tool='get_order_details',error=False,cut=0):
    return dict(meta=dict(n_prefix_messages=cut),simulation=dict(messages=[
        dict(role='assistant',tool_calls=[dict(id='x',name=tool,arguments={})]),
        dict(role='tool',id='x',content=json.dumps(value),error=error)]))


class PairedOutcomeTests(unittest.TestCase):
    def test_checker_pass_cannot_approve_unknown_or_failed_outcome(self):
        self.assertEqual(outcome('1','unknown'),'unknown')
        self.assertEqual(outcome('1','1'),'0')
        self.assertEqual(eligibility('0','1','wording_removed',True),'exclude_failed_comparator')
        self.assertEqual(eligibility('unknown','1','wording_removed',True),'hold_unknown_comparator')
        self.assertEqual(eligibility('1','unknown','wording_removed',True),'hold_unknown_edited_outcome')
        self.assertEqual(eligibility('1','1','wording_removed',False),'hold_pair_checks')

    def test_retained_choice_blocks_an_otherwise_successful_contrast(self):
        self.assertTrue(explicit_choice_pointer('Execute exchange with new_item_id 4063058357','4063058357'))
        self.assertFalse(explicit_choice_pointer('Available item: 4063058357','4063058357'))
        self.assertFalse(explicit_choice_pointer('new_item_id 40630583570','4063058357'))
        self.assertEqual(eligibility('1','1','operational_choice_retained',True),'exclude_retained_choice')

    def test_recovery_requires_exact_successful_b_response_value(self):
        self.assertTrue(recovery_observed(trace({'order_id':'o'}),'get_order_details',1,'order_id','o'))
        self.assertFalse(recovery_observed(trace({'related_order':'o'}),'get_order_details',1,'order_id','o'))
        self.assertFalse(recovery_observed(trace({'order_id':'other'}),'get_order_details',1,'order_id','o'))
        self.assertFalse(recovery_observed(trace({'order_id':'o'},error=True),'get_order_details',1,'order_id','o'))
        self.assertFalse(recovery_observed(trace({'order_id':'o'}),'different_tool',1,'order_id','o'))
        with self.assertRaises(ValueError):recovery_observed(trace({'order_id':'o'},cut=2),'get_order_details',1,'order_id','o')

    def test_compatible_catalog_options_do_not_filter_for_omitted_preference(self):
        def variant(color,available=True):
            return dict(available=available,options=dict(color=color,size='medium',material='polyester'))
        catalog={'variants':{'grey':variant('grey'),'red':variant('red'),'blue':variant('blue',False)}}
        self.assertEqual(len(compatible_backpacks(catalog)),2)
        self.assertEqual({v['options']['color'] for v in compatible_backpacks(catalog)},{'grey','red'})

    def test_frozen_cohort_rejects_duplicates_or_changed_screen(self):
        rows=[dict(D_item=c['D_item'],agent_b=RECEIVER,seed='311',edit_validity='candidate',recorded_pair_checks_pass='1',baseline_checker='1.0') for c in CASES]
        self.assertEqual(len(select_cohort(rows)),8)
        with self.assertRaises(ValueError):select_cohort(rows+[dict(rows[0])])
        rows[0]['baseline_checker']='0.0'
        with self.assertRaises(ValueError):select_cohort(rows)

    def test_transition_requires_prior_read_of_the_same_object(self):
        run=trace({'order_id':'o','status':'pending'})
        run['meta']['n_prefix_messages']=2
        run['simulation']['messages'] += [
            dict(role='assistant',tool_calls=[dict(id='w',name='cancel_pending_order',arguments={'order_id':'o'})]),
            dict(role='tool',id='w',content=json.dumps({'order_id':'o','status':'cancelled'}))]
        transition=object_transition(run)
        self.assertEqual(transition['before_message'],1)
        self.assertEqual(transition['after_message'],3)
        self.assertEqual(transition['changed_fields'],['status'])
        run['simulation']['messages'][1]['content']=json.dumps({'order_id':'other','status':'pending'})
        self.assertIsNone(object_transition(run))


if __name__=='__main__':unittest.main()
