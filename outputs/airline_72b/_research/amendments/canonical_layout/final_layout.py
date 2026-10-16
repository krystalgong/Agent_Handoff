from pathlib import Path
import json,hashlib,shutil
root=Path('/Users/lianchenggong/Desktop/848N_generative_AI_agent/handoff_message');data=root/'outputs/airline_72b'
assert len(list((data/'agent_A/results').glob('*.json')))==24
assert len(list((data/'agent_B/results').glob('*.json')))==24
config=json.loads((data/'_research/run_config.json').read_text())
layout_archive=data/'_research/amendments/canonical_layout';layout_archive.mkdir(parents=True,exist_ok=True)
shutil.copy2(root/'flight_data/state_workflow.py',layout_archive/'runtime_state_workflow_before.py')
shutil.copy2(data/'_research/run_config.json',layout_archive/'run_config_before.json')
for name,expected in config['source_files'].items():
 for location in [data/'conversations',data/'agent_A/conversations',data/'agent_B/conversations']:
  assert hashlib.sha256((location/name).read_bytes()).hexdigest()==expected
archive=data/'_research/source/original_conversations'
assert not archive.exists()
(data/'conversations').rename(archive)
annotation_research=data/'agent_B/annotations/_research'
assert not annotation_research.exists()
(data/'agent_B/research').rename(annotation_research)
shutil.copy2('/private/tmp/airline_state_v3/final_state_workflow.py',root/'flight_data/state_workflow.py')
for filename in ['README.md','docs/current_state_workflow.md','outputs/airline_72b/README.md']:
 p=root/filename;s=p.read_text();s=s.replace('The 24 raw exports under `outputs/airline_72b/conversations` were supplied by the user.','The canonical 24 raw exports are under `outputs/airline_72b/agent_B/conversations`. The original import is preserved byte-for-byte under `_research/source/original_conversations`.')
 s=s.replace('  conversations/                    # untouched original import; retained for provenance','  _research/source/original_conversations/  # untouched original import archive')
 s=s.replace('The root conversations folder is the untouched original import, retained for provenance.','The original import is preserved under `_research/source/original_conversations`; use `agent_B/conversations` as the canonical raw-history view.')
 s=s.replace('  _research/source/original_conversations/  # untouched original import archive','    source/original_conversations/  # untouched original import archive')
 s=s.replace('    research/model_calls/           # automatic extraction/reconciliation logs','')
 s=s.replace('      source_labels/                # original planted F/U labels, kept separate','      source_labels/                # original planted F/U labels, kept separate\n      _research/                    # extraction/reconciliation logs and quote alignment')
 p.write_text(s)
p=root/'tests/test_state_workflow.py';s=p.read_text().replace('PROJECT / "outputs/airline_72b/conversations"','PROJECT / "outputs/airline_72b/agent_B/conversations"');p.write_text(s)
print('Canonical raw history is agent_B/conversations; original import archived unchanged.')
