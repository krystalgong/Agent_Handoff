import unittest
from handoff.paired_audit import compare_config, CONFIG_FIELDS, delta, handoff_snapshot, number, pair_key, prefix_view, unique_comparator, usage_status


class PairedAuditTests(unittest.TestCase):
    def test_delta_is_edited_minus_base_and_missing_is_unknown(self):
        self.assertEqual(delta(125,100),25)
        self.assertEqual(delta('0','3'),-3)
        for bad in (None,'','unknown','NaN','inf',True):
            self.assertEqual(delta(bad,5),'unknown')
            self.assertIsNone(number(bad))

    def test_pair_key_keeps_writer_receiver_seed_and_cut(self):
        row=dict(cut_id='r/w/1',agent_a='w',agent_b='b',seed='311',repeat_seed='',condition='note-U')
        self.assertEqual(pair_key(row,'note'),('r/w/1','w','b','311','note'))
        self.assertNotEqual(pair_key(row),pair_key(dict(row,agent_b='other')))
        self.assertNotEqual(pair_key(row),pair_key(dict(row,repeat_seed='312')))

    def test_missing_or_duplicate_comparators_are_not_silently_selected(self):
        row=dict(cut_id='r/w/1',agent_a='w',agent_b='b',seed='311',condition='note-U')
        baseline=dict(row,condition='note')
        index={pair_key(row):[row]}
        self.assertIsNone(unique_comparator(index,row))
        index[pair_key(baseline)]=[baseline]
        self.assertEqual(unique_comparator(index,row),baseline)
        index[pair_key(baseline)].append(dict(baseline))
        self.assertIsNone(unique_comparator(index,row))

    def test_handoff_snapshot_preserves_internal_separator_and_grace_note(self):
        note='First line\n---\nSecond line'
        exported='cut x\n--- HANDOFF shown to B (5 words) ---\n'+note+'\n---\nNOTE: grace turn used\n\n[000] AGENT: Hi\n'
        self.assertEqual(handoff_snapshot(exported),note)
        self.assertIsNone(handoff_snapshot('No exported handoff'))
        self.assertIsNone(handoff_snapshot('--- HANDOFF shown to B (0 words) ---\n'))

    def test_configuration_absence_is_not_a_match(self):
        a={k:'same' for k in CONFIG_FIELDS};b=dict(a)
        self.assertEqual(compare_config(a,b),([],[]))
        del b['prompt_version'];b['grace_enabled']='different'
        missing,mismatches=compare_config(a,b)
        self.assertEqual(missing,['prompt_version'])
        self.assertEqual(mismatches,['grace_enabled'])

    def test_usage_missing_completions_or_unsaved_retry_is_partial(self):
        def run(usage,retries=0):
            return dict(meta=dict(n_prefix_messages=0,b_empty_resamples=retries),simulation=dict(messages=[dict(role='assistant',content='done',usage=usage)]))
        self.assertEqual(usage_status(run({'prompt_tokens':10,'completion_tokens':2})),'complete_for_saved_calls')
        self.assertEqual(usage_status(run({'prompt_tokens':10})),'partial_or_missing_saved_usage')
        self.assertEqual(usage_status(run({'prompt_tokens':10,'completion_tokens':2},1)),'partial_unsaved_resample_usage')

    def test_prefix_comparison_ignores_timing_but_preserves_tool_arguments(self):
        def run(time,arg):
            return dict(meta=dict(n_prefix_messages=1),simulation=dict(messages=[dict(role='assistant',timestamp=time,tool_calls=[dict(id='x',name='get_order_details',arguments={'order_id':arg})])]))
        self.assertEqual(prefix_view(run('t1','o')),prefix_view(run('t2','o')))
        self.assertNotEqual(prefix_view(run('t1','o')),prefix_view(run('t1','other')))


if __name__=='__main__':unittest.main()
