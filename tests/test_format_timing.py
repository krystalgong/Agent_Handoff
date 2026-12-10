import unittest
from handoff.format_timing import STAGES, complete_groups, interaction, prepare, summarize, value


def row(stage,condition,source='conversation',receiver='b',reward='0',length=None):
    return dict(cut_id=source+'__'+stage,cut_policy=stage,agent_a='a',agent_b=receiver,condition=condition,
                reward=reward,n_prefix_messages=str(length or {'early':4,'mid':8,'pre_commit':12}[stage]),
                domain='retail',task_id='1',run_file=source+stage+condition+receiver,
                user_model='u',judge_model='j',grace_enabled='True',stop_check_enabled='True')


def cohort(source='conversation',full=True):
    return [row(s,c,source=source) for s in STAGES for c in (('note','struct','full') if full else ('note','struct'))]


class FormatTimingTests(unittest.TestCase):
    def test_direct_matches_retain_failed_comparators_and_flag_known_mismatch(self):
        data=cohort();pairs,excluded=prepare(data)
        self.assertEqual(len(pairs),3);self.assertFalse(excluded)
        self.assertTrue(all(value(p['note'],'checker')==0 for p in pairs))
        data[1]['user_model']='different'
        pairs,excluded=prepare(data)
        self.assertEqual(len(pairs),2)
        self.assertEqual(excluded[0]['reason'],'recorded_configuration_mismatch')

    def test_complete_cohort_never_substitutes_a_different_conversation(self):
        data=[row('early',c,source='one') for c in ('note','struct')]
        data += [row(s,c,source='two') for s in ('mid','pre_commit') for c in ('note','struct')]
        pairs,_=prepare(data);complete,excluded=complete_groups(pairs)
        self.assertEqual(complete,[]);self.assertEqual(len(excluded),2)

    def test_complete_groups_require_distinct_increasing_stages(self):
        data=cohort();pairs,_=prepare(data)
        self.assertEqual(len(complete_groups(pairs)[0]),1)
        for r in data:
            if r['cut_policy']=='mid':r['n_prefix_messages']='4'
        pairs,_=prepare(data)
        self.assertEqual(complete_groups(pairs)[0],[])
        self.assertEqual(complete_groups(pairs)[1][0]['reason'],'nonincreasing_or_missing_prefix_lengths')

    def test_interaction_is_a_within_group_difference_of_differences(self):
        data=cohort()
        for r in data:
            if (r['cut_policy'],r['condition']) in [('early','note'),('pre_commit','struct')]:r['reward']='1'
        pairs,_=prepare(data);group=complete_groups(pairs)[0][0]
        self.assertEqual(interaction(group,'pre_commit','early'),2)
        self.assertEqual(interaction(group,'early','pre_commit'),-2)
        group['pre_commit']['struct']['reward']='unknown'
        self.assertIsNone(interaction(group,'pre_commit','early'))

    def test_full_history_controls_require_all_stages_not_a_mixture(self):
        data=cohort();data=[r for r in data if not (r['cut_policy']=='mid' and r['condition']=='full')]
        pairs,_=prepare(data)
        self.assertEqual(len(complete_groups(pairs)[0]),1)
        self.assertEqual(complete_groups(pairs,True)[0],[])
        self.assertEqual(complete_groups(pairs,True)[1][0]['reason'],'missing_or_unknown_full_history_control')

    def test_missing_metrics_and_single_task_uncertainty_remain_unknown(self):
        r=row('early','note');r['b_questions']=''
        self.assertIsNone(value(r,'questions'))
        r['b_questions']='0';self.assertEqual(value(r,'questions'),0)
        r['reward']='0.5';self.assertIsNone(value(r,'checker'))
        result=summarize([(('retail','1'),1),(('retail','1'),-1)],20)
        self.assertEqual(result['mean'],0);self.assertEqual(result['ci_low'],'unknown')


if __name__=='__main__':unittest.main()
