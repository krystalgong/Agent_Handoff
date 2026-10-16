"""Correct research-only context links and migrate compatible cache fingerprint.

No conversation text, B-visible note, generated action or outcome is changed.
"""
import hashlib
import json
import shutil
from pathlib import Path

from flight_data.generate import PROJECT, digest
from flight_data.paired import save
from flight_data.state_workflow import render_state_note, history_input_hash


def finalize(dataset):
    archive = dataset/'_research/amendments/source_context_links'
    archive.mkdir(parents=True,exist_ok=True)
    changes=[]
    for path in sorted((dataset/'agent_B/annotations').glob('*.json')):
        cid=path.stem
        raw=json.loads((dataset/'agent_B/conversations'/path.name).read_text())
        messages=[{'id':f"m{m['idx']+1:04d}",'role':m['role'],'content':m.get('content') or ''} for m in raw['history']]
        record={'conversation_id':cid,'messages':messages}
        annotation=json.loads(path.read_text())
        old_note,old_map=render_state_note(record,raw,annotation)
        folder=dataset/'agent_B/handoff'/cid
        assert old_note==(folder/'full.txt').read_text()
        fixed=[]
        for item in annotation['items']:
            at=next(i for i,m in enumerate(messages) if m['id']==item['message_id'])
            preceding=next((m for m in reversed(messages[:at]) if m['role']=='assistant' and m['content']),None)
            expected=[preceding['id']] if preceding else []
            if item['context_message_ids']!=expected:
                fixed.append({'item_id':item['item_id'],'old_context_ids':item['context_message_ids'],'correct_context_ids':expected})
                item['context_message_ids']=expected
        if fixed:
            for source,dest in [(path,archive/'original_annotations'/path.name),(folder/'research_map.json',archive/'original_maps'/path.name)]:
                dest.parent.mkdir(parents=True,exist_ok=True)
                if not dest.exists():shutil.copy2(source,dest)
            new_note,new_map=render_state_note(record,raw,annotation)
            assert new_note==old_note,'Research-only correction must not change B input'
            save(path,annotation);save(folder/'research_map.json',new_map)
            changes.append({'case':cid,'corrections':fixed,'B_note_unchanged_sha256':hashlib.sha256(new_note.encode()).hexdigest()})
        for condition in ['agent_A','agent_B']:
            episode=json.loads((dataset/condition/'results'/path.name).read_text())
            expected=history_input_hash(raw) if condition=='agent_A' else hashlib.sha256(old_note.encode()).hexdigest()
            assert episode['input_sha256']==expected
    config_path=dataset/'_research/run_config.json';config=json.loads(config_path.read_text());old=config['implementation_sha256']
    current=digest({name:(PROJECT/'flight_data'/name).read_text() for name in ['state_workflow.py','receiver.py','study.py']})
    config['implementation_sha256']=current
    save(config_path,config)
    if (archive/'amendment.json').exists() and not (archive/'amendment_prior_to_final_layout.json').exists():
        shutil.copy2(archive/'amendment.json',archive/'amendment_prior_to_final_layout.json')
    save(archive/'amendment.json',{
        'reason':'Research-only context links after exact quote anchoring are set to the actual preceding assistant turn. Running implementation snapshot and original records preserved. B-visible note bytes, source quotes/item IDs, model actions and outcomes are unchanged. Future cached resume uses the compatible corrected implementation fingerprint.',
        'canonical_layout': 'agent_B/conversations is canonical; original imports archived unchanged, annotation raw calls housed under annotations/_research. No model input content changed.',
        'prior_correction_audit': 'amendment_prior_to_final_layout.json',
        'runtime_implementation_sha256':old,'compatible_current_implementation_sha256':current,
        'changes':changes,'model_inputs_changed':False,'model_episodes_rerun':False})
    print('Research-only context corrections:',len(changes),'cases; all existing A/B input hashes checked')


if __name__=='__main__':
    finalize(PROJECT/'outputs/airline_72b')
