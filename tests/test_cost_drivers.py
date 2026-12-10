import unittest
from handoff.cost_drivers import build_observation, outcome_group, relative_saving


def scored(prompt=100,completion=10,reads=3,repeated=1):
    return dict(b_prompt_tokens=str(prompt),b_completion_tokens=str(completion),b_reads=str(reads),
                redundant_reads=str(repeated),wall_s='20',b_empty_resamples='0')


def pair(delta='-20'):
    return dict(free_form_run='a',structured_run='b',delta_tokens=delta,free_form_checker='1',structured_checker='1',
                cut_id='c',domain='retail',task_id='1',agent_a='a',agent_b='b',stage='early')


class CostDriverTests(unittest.TestCase):
    def test_decomposition_is_additive_on_same_pairs(self):
        r=build_observation(pair(),{'a':scored(),'b':scored(prompt=80,reads=2,repeated=0)})
        self.assertEqual(r['free_tokens']-r['structured_tokens'],20)
        self.assertEqual(r['free_tokens']-r['structured_tokens'],
                         r['free_prompt']-r['structured_prompt']+r['free_completion']-r['structured_completion'])
        self.assertEqual(r['free_reads'],r['free_repeated']+r['free_other_reads'])
        self.assertEqual(r['structured_reads'],r['structured_repeated']+r['structured_other_reads'])

    def test_unknown_costs_are_not_zero_and_inconsistent_accounting_is_rejected(self):
        a,b=scored(),scored(prompt=80)
        b['b_empty_resamples']='1'
        self.assertIsNone(build_observation(pair(),{'a':a,'b':b}))
        with self.assertRaises(ValueError):build_observation(pair('999'),{'a':a,'b':scored(prompt=80)})
        with self.assertRaises(ValueError):build_observation(pair(),{'a':a,'b':scored(prompt=80,reads=1,repeated=2)})

    def test_both_transition_directions_are_kept_and_unknown_is_not_failure(self):
        self.assertEqual(outcome_group('1','0'),'free_pass_struct_fail')
        self.assertEqual(outcome_group('0','1'),'free_fail_struct_pass')
        self.assertEqual(outcome_group('0','0'),'both_fail')
        self.assertIsNone(outcome_group('unknown','0'))

    def test_relative_reduction_is_ratio_of_sums_not_mean_of_individual_ratios(self):
        records=[dict(domain='retail',task_id='1',free_tokens=10,structured_tokens=0),
                 dict(domain='retail',task_id='2',free_tokens=90,structured_tokens=90)]
        r=relative_saving(records,'tokens',100)
        self.assertEqual(r['mean'],10)
        self.assertEqual(r['tasks'],2)
        self.assertLessEqual(r['ci_low'],r['mean']);self.assertGreaterEqual(r['ci_high'],r['mean'])
        records[1]['task_id']='1'
        self.assertEqual(relative_saving(records,'tokens',100)['ci_low'],'unknown')


if __name__=='__main__':unittest.main()
