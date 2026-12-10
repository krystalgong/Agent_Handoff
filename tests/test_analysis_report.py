import unittest
from handoff.analysis_report import CONDITIONS, TARGETS, baseline_plot_data, resource_plot_data, state, u_plot_data


class AnalysisReportTests(unittest.TestCase):
    def test_unclear_is_preserved_in_baseline_denominator(self):
        records=[dict(item='E1',review_status='reviewed',domain='retail',task_id='1',checker_result='1.0',goal_reached='1',human_success='unknown',fully_compliant_success='0'),
                 dict(item='E2',review_status='reviewed',domain='retail',task_id='1',checker_result='0.0',goal_reached='0',human_success='0',fully_compliant_success='0')]
        data=baseline_plot_data(records)
        yes=next(r for r in data if r['endpoint']=='human_success' and r['status']=='yes')
        unknown=next(r for r in data if r['endpoint']=='human_success' and r['status']=='unclear')
        self.assertEqual((yes['count'],unknown['count'],yes['denominator'],yes['task_clusters']),(0,1,2,1))
        with self.assertRaises(ValueError):baseline_plot_data(records+[records[0]])
        records[0]['review_status']='pending'
        with self.assertRaises(ValueError):baseline_plot_data(records)

    def test_state_rejects_unexpected_values(self):
        self.assertEqual(state('unknown'),'unclear')
        with self.assertRaises(ValueError):state('maybe')

    def test_customer_restatement_and_nonexecution_can_overlap(self):
        record=dict(D_item='D1',agent_b='b',domain='retail',task_id='1',original_target_interpretation=TARGETS[1],
                    live_customer_behavior='live_customer_reelicited',pair_eligibility='exclude_failed_comparator')
        data=u_plot_data([record])
        self.assertEqual(next(r['count'] for r in data if r['panel']=='original_target' and r['status']==TARGETS[1]),1)
        self.assertEqual(next(r['count'] for r in data if r['panel']=='customer_restatement' and r['status']=='restated'),1)
        for panel in ('original_target','customer_restatement','pair_eligibility'):
            self.assertEqual(sum(r['count'] for r in data if r['panel']==panel),1)
        with self.assertRaises(ValueError):u_plot_data([record,record])

    def test_revised_choice_is_not_combined_with_nonexecution(self):
        record=dict(D_item='D1',agent_b='b',domain='retail',task_id='1',original_target_interpretation=TARGETS[2],
                    live_customer_behavior='no_explicit_target_restatement',pair_eligibility='hold_unknown_comparator')
        data=u_plot_data([record])
        self.assertEqual(next(r['count'] for r in data if r['panel']=='original_target' and r['status']==TARGETS[2]),1)
        self.assertEqual(next(r['count'] for r in data if r['panel']=='original_target' and r['status']==TARGETS[1]),0)

    def test_metric_specific_denominators_and_asymmetric_intervals_are_kept(self):
        rows=[dict(condition=c,metric=m,n='9' if m=='delta_execution_tokens' else '10',task_clusters='3',
                   mean='2',ci95_low='3',ci95_high='4') for c in CONDITIONS for m in (
                   'handoff_words_saved','delta_execution_tokens','delta_read_calls','delta_tool_calls','delta_wall_seconds')]
        data=resource_plot_data(rows)
        self.assertEqual(data[1]['n'],'9')
        self.assertEqual(data[1]['ci95_low'],'3')
        with self.assertRaises(ValueError):resource_plot_data(rows[:-1])
        with self.assertRaises(ValueError):resource_plot_data(rows+[rows[0]])
        rows[0]['mean']='nan'
        with self.assertRaises(ValueError):resource_plot_data(rows)


if __name__=='__main__':unittest.main()
