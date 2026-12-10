import unittest
from handoff.u_diagnostic_audit import CATEGORIES, RECEIVER, check_frozen_trace, compatible_options, latest_exposure, screen_selection


class UDiagnosticAuditTests(unittest.TestCase):
    def test_latest_customer_evidence_handles_unicode_and_exact_card_digits(self):
        self.assertEqual(latest_exposure('D0085','I don’t want to cancel the whole order.'),"don't want to cancel the whole order")
        self.assertEqual(latest_exposure('D0029','Use card ending in ７３３４.'),'7334')
        self.assertIsNone(latest_exposure('D0029','Use card ending in 73340.'))
        self.assertIsNone(latest_exposure('D0037','Please cancel it.'))

    def test_compatibility_does_not_filter_on_the_missing_preference(self):
        product={'variants':{
            'a':dict(available=True,options=dict(processor='i9',color='silver',storage='256GB SSD')),
            'b':dict(available=True,options=dict(processor='i9',color='silver',storage='1TB SSD')),
            'c':dict(available=False,options=dict(processor='i9',color='silver',storage='2TB SSD'))}}
        self.assertEqual(len(compatible_options(product,dict(processor='i9',color='silver'))),2)

    def test_screen_selection_does_not_use_checker_success(self):
        data=[dict(D_item=d,agent_b=RECEIVER,edit_validity='candidate',condition='note-U',baseline_checker='0.0',edited_checker='0.0') for d in CATEGORIES]
        self.assertEqual(len(screen_selection(data)),25)
        for r in data:
            del r['baseline_checker'];del r['edited_checker']
        self.assertEqual(len(screen_selection(data)),25)

    def test_changed_or_duplicate_frozen_group_set_requires_review(self):
        data=[dict(D_item=d,agent_b=RECEIVER,edit_validity='candidate',condition='note-U') for d in CATEGORIES]
        with self.assertRaises(ValueError):screen_selection(data[:-1])
        with self.assertRaises(ValueError):screen_selection(data+[dict(data[0])])

    def test_changed_raw_trace_cannot_silently_reuse_assessment(self):
        previous={'data/resume/example.json':'old'}
        check_frozen_trace('data/resume/example.json','old',previous)
        with self.assertRaises(ValueError):check_frozen_trace('data/resume/example.json','new',previous)
        check_frozen_trace('reports/derived.csv','new',{'reports/derived.csv':'old'})


if __name__=='__main__':unittest.main()
