import unittest
from handoff.ablation_views import MODELS, section_rows, transition, transition_rows


def pair(name,base,edited,checks='1'):
    return dict(run_file=name,condition='note-U',recorded_pair_checks_pass=checks,
                baseline_checker=base,edited_checker=edited,domain='retail',task_id='1')


class AblationViewTests(unittest.TestCase):
    def test_preserves_both_failures_and_both_transition_directions(self):
        records=[pair('a','1','1'),pair('b','1','0'),pair('c','0','1'),pair('d','0','0')]
        rows=transition_rows(records,['note-U'])
        self.assertEqual({r['state']:r['count'] for r in rows},
            dict(both_pass=1,pass_to_fail=1,fail_to_pass=1,both_fail=1))
        self.assertEqual(sum(r['percent'] for r in rows),100)
        self.assertEqual({r['task_clusters'] for r in rows},{1})

    def test_unknown_outcomes_are_not_filled_as_failures(self):
        records=[pair('a','unknown','1'),pair('b','1','1'),pair('c','0.5','0')]
        rows=transition_rows(records,['note-U'])
        self.assertEqual({r['n_total'] for r in rows},{3})
        self.assertEqual({r['n_valid'] for r in rows},{1})
        self.assertEqual({r['n_unknown'] for r in rows},{2})
        self.assertEqual(sum(r['count'] for r in rows),1)
        self.assertIsNone(transition('pending','0'))

    def test_duplicate_and_unmatched_pairs_cannot_be_counted(self):
        r=pair('a','1','0')
        with self.assertRaises(ValueError):transition_rows([r,r],['note-U'])
        with self.assertRaises(ValueError):transition_rows([pair('b','1','1','0')],['note-U'])

    def test_hatching_uses_interval_inclusion_including_boundary_zero(self):
        data=[dict(block='Section removal',ablation=c,receiver=b,metric=m,
                   diff='1',ci95_low='0',ci95_high='2',n_pairs='9')
              for c in ('struct-C','struct-T','struct-P') for b in MODELS for m in ('passed','repeated lookups')]
        rows=section_rows(data)
        self.assertEqual(len(rows),24)
        self.assertTrue(all(r['ci_includes_zero']==1 for r in rows))
        data[0]['ci95_low']='0.1'
        self.assertEqual(section_rows(data)[0]['ci_includes_zero'],0)
        with self.assertRaises(ValueError):section_rows(data+[data[0]])
        with self.assertRaises(ValueError):section_rows(data[:-1])


if __name__=='__main__':unittest.main()
