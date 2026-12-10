import csv
import tempfile
import unittest
from pathlib import Path

from handoff.baseline_review import DRAFTS, DIMENSIONS, consolidate, procedural_messages, normalize_unknowns


class ConsolidationTests(unittest.TestCase):
    def test_reviewed_unknowns_are_explicit_pending_blanks_preserved(self):
        pending = dict(review_status='pending', human_success='', cause='')
        self.assertEqual(normalize_unknowns(pending), pending)
        reviewed = normalize_unknowns(dict(review_status='reviewed', human_success='', cause=''))
        self.assertTrue(all(reviewed[k] == 'unknown' for k in DIMENSIONS))
        self.assertEqual(reviewed['cause'], 'unknown')
        success = normalize_unknowns(dict(review_status='reviewed', human_success='1', cause=''))
        self.assertEqual(success['cause'], '')

    def sheet(self, root, name, note='Actual reviewer decision', success='1', goal='1', violation='0'):
        path = root / name
        row = dict(item='E0003', packet='E0003.md', goal_reached=goal,
                   substantive_violation=violation, procedural_violation='1', human_success=success,
                   cause='', evidence_references='Messages 12–13, 64', note=note)
        with path.open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(row)); w.writeheader(); w.writerow(row)
        return path

    def test_copied_rows_are_not_separate_reviews(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = self.sheet(root, 'P1.csv')
            copy = self.sheet(root, 'P3.csv', note='COPIED FROM P1 for reference')
            self.assertEqual(len(consolidate([original, copy])), 1)
            self.assertEqual(consolidate([copy]), {})

    def test_conflicts_and_inconsistent_votes_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = self.sheet(root, 'P1.csv')
            conflict = self.sheet(root, 'P2.csv', success='0', goal='0')
            with self.assertRaisesRegex(ValueError, 'Conflicting'):
                consolidate([original, conflict])
            invalid = self.sheet(root, 'invalid.csv', success='1', violation='1')
            with self.assertRaisesRegex(ValueError, 'Inconsistent'):
                consolidate([invalid])

    def test_drafts_cover_exactly_remaining_59(self):
        reviewed = {0, 1, 2, 3, 6, 7, 11, 13, 20, 29}
        self.assertEqual(set(DRAFTS), set(range(69)) - reviewed)
        self.assertEqual(len(DRAFTS), 59)

    def test_procedural_flags_only_b_execution(self):
        run = dict(meta=dict(n_prefix_messages=1), simulation=dict(messages=[
            dict(role='assistant', tool_calls=[{}, {}], content='prefix'),
            dict(role='user', tool_calls=[{}, {}], content='user'),
            dict(role='assistant', tool_calls=[{}], content='narration'),
            dict(role='assistant', tool_calls=[{}], content='')]))
        self.assertEqual(procedural_messages(run), [2])


if __name__ == '__main__':
    unittest.main()
