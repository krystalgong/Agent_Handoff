import unittest
from handoff.presentation_figures import MODELS, common_groups, metric, paired_resource_observations, unique_index


class PresentationFiguresTests(unittest.TestCase):
    def test_duplicate_identity_is_not_silently_overwritten(self):
        row=dict(cut_id='c',agent_a='a',agent_b='b',condition='full',reward='1')
        with self.assertRaises(ValueError):unique_index([row,row])

    def test_all_conditions_use_same_matched_population_without_success_filter(self):
        records=[dict(cut_id=cut,agent_a='a',agent_b='b',condition=c,reward='0')
                 for cut,conds in [('complete',['full','note','struct']),('partial',['full','note'])] for c in conds]
        groups=common_groups(unique_index(records),'b')
        self.assertEqual(len(groups),1)
        self.assertEqual({r['cut_id'] for r in groups[0].values()},{'complete'})

    def test_missing_tokens_and_resample_cost_are_not_zero(self):
        self.assertIsNone(metric(dict(b_prompt_tokens='',b_completion_tokens='100'),'tokens'))
        self.assertIsNone(metric(dict(b_prompt_tokens='100',b_completion_tokens='10',b_empty_resamples='1'),'tokens'))
        self.assertEqual(metric(dict(b_prompt_tokens='0',b_completion_tokens='10',b_empty_resamples='0'),'tokens'),10)
        self.assertIsNone(metric(dict(wall_s='nan'),'seconds'))


    def test_distribution_keeps_metric_specific_population_and_extreme_tails(self):
        records=[]
        for cut in ('complete','partial_usage'):
            for c,value in [('full',100),('note',1000100),('struct',50)]:
                records.append(dict(cut_id=cut,agent_a='a',agent_b=MODELS[0],condition=c,reward='0',
                    b_prompt_tokens=str(value) if not (cut=='partial_usage' and c=='struct') else '',
                    b_completion_tokens='0',b_empty_resamples='0',wall_s='10',domain='retail',task_id='1',run_file=cut+c))
        data=paired_resource_observations(unique_index(records))
        tokens=[r for r in data if r['metric']=='tokens']
        self.assertEqual(len(tokens),2)
        self.assertEqual({r['cut_id'] for r in tokens},{'complete'})
        self.assertEqual(next(r['delta'] for r in tokens if r['condition']=='note'),1000000)
        self.assertEqual(len([r for r in data if r['metric']=='seconds']),4)
        self.assertEqual({r['baseline_run_file'] for r in tokens},{'completefull'})


if __name__=='__main__':unittest.main()
