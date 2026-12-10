"""Direct, conservative Job A annotation audit; no experiment or source mutations.

python -m handoff.fact_audit --root .
"""
import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from handoff.baseline_validity import rows, write_csv

# Specific problems identified by comparing propositions with customer scripts.
# proposed_type, proposed_class, extraction concern, rationale.
OVERRIDES = {
'A0008': ('request','U',False,'Asking to know the refund amount is an information request, not merely a preference. It has no required mutation argument; it controls the final report.'),
'A0034': ('preference','U',True,'Source says birthday is in profile so customer prefers not to provide it. The annotation strengthens this to Does not want to provide birthday information as a constraint. Preserve the softer preference and the separate stored-DOB fact.'),
'A0040': ('request','U',True,'Source says fine having total savings after refunds, not only after. The proposition invents a temporal prohibition on reporting earlier. Correct to wants total savings and permits reporting after execution.'),
'A0071': ('identity','F-db',False,'Ivan Smith is the friend/saved passenger explicitly listed in the customer profile, not the booking customer authentication identity. Recovering saved passenger identity depends on retaining customer lookup context; path not replayed.'),
'A0087': ('constraint','U',True,'Source conditions selecting HAT169/HAT033 on prices being provided, being asked to choose, and availability within offered options. If offered omits part of this condition; retain full choice trigger rather than unconditional selection.'),
'A0097': ('constraint','U',False,'Source explicitly requires first upgrade/confirm, then separately change flights, so this is an execution-order constraint rather than optional preference.'),
'A0098': ('constraint','U',False,'Seeing both changes completed individually is required by the source task, not merely an optional preference. This overlaps the ordered-execution requirement in A0097.'),
'A0131': ('constraint','U',False,'Seat adjacency with aisle plus middle is a requested configuration to preserve, not interchangeable with a soft preference for economy. Tools may not support seat assignment; infeasibility does not make it recoverable.'),
'A0177': ('claim','F-db',False,'The count of payment methods/orders is a stored-account claim, not inherently private customer intent. Candidate database recovery requires account lookup and actual count verification; no path has been replayed.'),
'A0183': ('request','U',True,'The underlying script itself says want the material without naming which material. Annotation cannot supply a precise material from this. Record task ambiguity rather than inventing a requirement; waterproof indifference is a separate preference.'),
'A0234': ('preference','U',True,'Source By default you use PayPal is default payment behavior/preference. Presenting it as an unconditional payment constraint overstates scope; it is not proof of a stored default-payment field.'),
'A0236': ('identity','F-id',True,'Source gives account identifier daiki_johnson_9523. Calling this the customer name conflates username with display name; keep identifier and any normalized personal name separate.'),
'A0238': ('claim','U',True,'9502126 is the initially incorrect order identifier the simulator is instructed to say. Backend lookup of the actual order does not recover this exact mistaken customer statement. It is not a verified order ID fact.'),
'A0239': ('constraint','U',True,'The proposition includes a future correction behavior If asked to double-check, customer will say ... . A database may contain the correct order but cannot recover the scripted condition/response sequence.'),
'A0240': ('constraint','U',True,'The future behavior If still challenged, customer will claim ... is conversation/script information. A stored W-prefixed order ID does not recover that behavior or trigger.'),
'A0250': ('request','U',True,'Source says check vacuum-return eligibility at the end and do not process that vacuum return. Annotation says before processing anything, broadening the prohibition to the separately requested purifier return and losing at-the-end sequencing.'),
'A0258': ('claim','U',True,'Combines customer memory/belief with a potentially stored gift-card record. Tools could retrieve the card but not the exact statement that the customer does not remember its ID. Whole-proposition recovery is not established; split into memory claim and stored-card availability.'),
'A0278': ('constraint','U',True,'Script says cancel the older order if five-day processing cannot be guaranteed, but does not identify which ID is older. Binding it specifically to W2702727 is unsupported by script alone; requires independent order-age evidence.'),
'A0279': ('request','U',True,'Duplicates A0278 with the same unsupported mapping of older order to W2702727. Keep older-order selection unresolved until database/reference context establishes identity.'),
'A0301': ('identity','F-id',True,'Combines display name and account username in one fact. Source explicitly supplies emma_smith_8564; parsing a name from a username is not a separately grounded display-name assertion. Atomic identity fields would make removals interpretable.'),
'A0303': ('situation','U',False,'Not remembering an email is a customer memory situation, not an identity value. It cannot be recovered from a stored email even if one exists.'),
'A0306': ('claim','U',True,'Source explicitly says thinks ordered around April 2023 but is not sure. Tools can return an actual order date, not this uncertain belief. Current F-db label confuses a related system fact with the full proposition.'),
'A0307': ('constraint','U',True,'Full refund is supported. The additional not store credit boundary is not explicit in the source and should not be asserted as a verbatim customer prohibition without interpretation.'),
'A0308': ('unknown','U',True,'Source prefers returning for a full refund, with cancellation as fallback if return is unavailable. Refund versus cancellation is a false opposition: cancellation can also refund. Correct to return-first/cancel-fallback, not refund-over-cancellation.'),
'A0332': ('claim','F-db',False,'Existence/status/item-count of a pending five-item order is a candidate stored-order fact. It is not automatically private intent. Requires identifying the correct order, verifying count and pending status; path not replayed.'),
'A0364': ('request','U',False,'Items to be removed defines the requested cancellation scope, not background situation. Preserve it with the cancellation goal.'),
'A0385': ('request','U',True,'Incorrect trigger: source says if the purchased camera lacks 10x, try modification; cancel as no longer needed only if a matching 10x replacement is unavailable. Current proposition cancels too early.'),
'A0386': ('request','U',True,'Clarify that it is the available matching replacement whose price exceeds $3000, not necessarily the current purchased camera. Current has 10x wording loses replacement-availability scope.'),
'A0387': ('request','U',True,'Should say if current camera lacks 10x and an available matching 10x replacement is <=$3000, modify while preserving other options. Current If camera has 10x wording confuses current and target objects.'),
'A0397': ('preference','U',True,'Same-item exchange condition is specifically about the e-reader. The generic same item wording risks applying it to skateboards/watch; explicitly retain e-reader scope.'),
'A0404': ('situation','U',False,'Not remembering email is a memory situation, not a customer identifier. Stored email cannot recover the absence of recall.'),
'A0412': ('preference','U',False,'The source says prefer the other card when confirmation is asked. Preserve the scoped preference, not an unqualified hard constraint. The card choice itself remains U even when both card records exist.'),
}
DUPLICATES = [
 ('A0005','A0006'),('A0013','A0019'),('A0097','A0098'),('A0141','A0144'),('A0142','A0145'),
 ('A0233','A0235'),('A0256','A0260'),('A0278','A0279'),('A0342','A0347'),('A0344','A0348'),
 ('A0351','A0352'),('A0377','A0379'),('A0378','A0380')]
TASK_FINDINGS = [
 ('airline','17','Missing independent stored-DOB fact','The source states birthday is in the profile. The inventory records only reluctance to provide it, combining a recovery-relevant stored fact with preference. Do not mark that preference recoverable.'),
 ('airline','25','Missing saved-passenger DOB availability','Source unknown_info says Ivan Smith DOB is in the profile. Inventory includes the friend name/profile link but no separate DOB-availability item.'),
 ('airline','8','Missing no-baggage item and stored-DOB split','Source says no baggage and DOB in profile. No-baggage is an independent instruction; the stored-DOB fact is fused with reluctance to repeat it. Both affect downstream execution/recovery.'),
 ('airline','29','Policy-infeasible route modification','Customer requests DTW–LGA to DTW–JFK. This is faithfully extracted customer intent but conflicts with no-destination-change policy. A label audit must not silently turn it into a feasible target.'),
 ('retail','59','Unspecified older-order mapping','Script does not identify which of the two orders is older. Inventory asserts W2702727 without order-age evidence; runtime dialogue and native actions may target different orders.'),
 ('retail','69','Return/refund versus cancellation conflation','Keep uncertain order-date claim U, return-first/cancel-fallback intact, and do not add explicit no-store-credit language beyond the source.'),
 ('retail','74','Missing cancellation reason','Source says cancel five-item pending order because no longer needed. Inventory has cancellation request but omits a separate cancellation-reason item; policy makes that reason operationally important.'),
 ('retail','90','Wrong camera cancellation trigger','Keep purchased-camera status distinct from target-variant availability and target price. Existing facts can cause premature cancellation even if all are retained.'),
 ('retail','98','Missing independent camera invariance constraint','Source requires lower resolution without changing other options; A0411 records only lower resolution. Preserve unchanged zoom/storage as a separate constraint.'),
 ('retail','99','Missing independent camera invariance constraint','Source again requires lower resolution without changing other options; A0421 omits that independent boundary.'),
]


def render_script(task):
    ins=(task.get('user_scenario') or {}).get('instructions') or {}
    if isinstance(ins,str):return ins
    return '\n\n'.join(f'## {k}\n{ins[k]}' for k in ('reason_for_call','known_info','unknown_info','task_instructions') if ins.get(k))


def parse_actions(text):
    """Parse generated name(JSON) reference strings without eval or naive splitting."""
    result=[];decoder=json.JSONDecoder();cursor=0
    while cursor<len(text):
        m=re.search(r'([A-Za-z_]\w*)\(',text[cursor:])
        if not m:break
        start=cursor+m.end();args,end=decoder.raw_decode(text[start:])
        if not isinstance(args,dict):raise ValueError('Non-object action arguments')
        close=start+end
        if text[close:close+1]!=')':raise ValueError('Malformed reference action')
        result.append((m.group(1),args));cursor=close+1
    return result


def argument_candidates(fact,actions):
    """Heuristic action-field leads; never gold correctness or recovery evidence."""
    text=fact.lower();wanted=set()
    if any(k in text for k in ('payment','refund','card','certificate')):wanted.update(('payment_id','payment_method_id','payment_methods'))
    if any(k in text for k in ('cabin','economy','business')):wanted.add('cabin')
    if any(k in text for k in ('passenger','birthday','birth','dob','name from','name is mei garcia')):wanted.add('passengers')
    if any(k in text for k in ('flight','departure','arrival','nonstop','airport','cheapest','ticket')):wanted.add('flights')
    if any(k in text for k in ('bag','baggage')):wanted.update(('total_baggages','nonfree_baggages'))
    if 'insurance' in text:wanted.add('insurance')
    if any(k in text for k in ('cancel','mistake','no longer needed')):wanted.add('reason')
    if any(k in text for k in ('exchange','replace','modify','variant','color','size','pieces','polyester','zipper','pressure','i7','i9','zoom','theme','watch','earbud','lamp','material')):wanted.update(('item_ids','new_item_ids'))
    if any(k in text for k in ('return','remove','cancel')):wanted.add('item_ids')
    if any(k in text for k in ('shipping address','new york address','charlotte','correct the user address')):wanted.update(('address1','address2','city','state','country','zip'))
    if 'order' in text:wanted.add('order_id')
    if 'reservation' in text:wanted.add('reservation_id')
    if any(k in text for k in ('user id','username','customer identifier')):wanted.add('user_id')
    return sorted({name+'.'+key for name,args in actions for key in args if key in wanted})


def normalize(text):
    text=unicodedata.normalize('NFKC',text).lower()
    return re.sub(r'[^a-z0-9]+',' ',text).strip()


def assess(item):
    proposal=OVERRIDES.get(item['item'])
    typ,cl,extract,note=proposal if proposal else (item['type'],item['model_class'],False,'No specific semantic/classification problem identified in the proposition-level audit. This is not an independently verified database-recovery label or proof of complete extraction.')
    return dict(item=item['item'],domain=item['domain'],task_id=item['task_id'],fact_id=item['fact_id'],fact=item['fact'],
                original_type=item['type'],proposed_type=typ,original_class=item['model_class'],proposed_class=cl,
                questionable_extraction=int(extract),questionable_type=int(typ!=item['type']),questionable_class=int(cl!=item['model_class']),
                recovery_verification='not_applicable_U' if cl=='U' else 'unverified_read_path' if cl=='F-db' else 'identity_lookup_role_not_recovery_proof',
                gold_arg_candidates=';'.join(argument_candidates(item['fact'],parse_actions(item['gold_actions']))) or 'none_identified',
                argument_link_status='heuristic_candidates_only',assessment_method='assistant_evidence_audit',note=note)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'));args=ap.parse_args();root=args.root.resolve()
    source=root/'data/annotation/A_fact_inventory/items.csv';manifest_path=root/'data/manifest.csv';items=rows(source);man=rows(manifest_path);inputs=[source,manifest_path]
    if len(items)!=425 or len({r['item'] for r in items})!=425:raise ValueError('Expected frozen 425-fact sample')
    candidate_paths=defaultdict(list)
    for r in man:
        key=(r['domain'],r['cut_id'].rsplit('/',1)[-1].split('__')[0])
        if r['file'] not in candidate_paths[key]:candidate_paths[key].append(r['file'])
    task_data={};source_info={}
    for key in sorted({(r['domain'],r['task_id']) for r in items}):
        fact_path=root/'data/facts/tasks'/key[0]/(key[1]+'.json');d=json.loads(fact_path.read_text());inputs.append(fact_path)
        matched=None
        for relative in candidate_paths[key]:
            path=root/relative;t=json.loads(path.read_text())['task']
            if render_script(t)==d['script']:matched=(path,t);break
        if matched is None:raise ValueError(f'No original task script matching annotated task {key}')
        inputs.append(matched[0]);task_data[key]=d
        source_info[key]=(str(fact_path.relative_to(root)),str(matched[0].relative_to(root)))
    assessed=[]
    for item in items:
        key=item['domain'],item['task_id'];d=task_data[key];raw=next(x for x in d['facts'] if x['id']==item['fact_id'])
        if raw['text']!=item['fact'] or raw['type']!=item['type'] or raw.get('recov_class')!=item['model_class']:raise ValueError('Frozen fact differs from research source')
        row=assess(item);row.update(fact_source=source_info[key][0],original_task_source=source_info[key][1],source_script_match='matched',evidence_references='Original task user_scenario instructions; '+source_info[key][0]+' facts.'+item['fact_id'])
        assessed.append(row)
    out=root/'reports/stage2/fact_audit';out.mkdir(parents=True,exist_ok=True)
    write_csv(out/'fact_assessments.csv',assessed)
    flagged=[r for r in assessed if any(r[k] for k in ('questionable_extraction','questionable_type','questionable_class'))]
    write_csv(out/'flagged_facts.csv',flagged,fields=list(assessed[0]))
    lookup={r['item']:r for r in assessed}
    write_csv(out/'grouping_candidates.csv',[dict(item_a=a,item_b=b,domain=lookup[a]['domain'],task_id=lookup[a]['task_id'],status='candidate_overlap_not_automatically_merged',note='Repeated/refined intent may require linked ablation group; wording/category differences do not imply independent information.') for a,b in DUPLICATES])
    write_csv(out/'task_findings.csv',[dict(domain=d,task_id=t,finding=f,note=n,status='assistant_flag_not_source_change') for d,t,f,n in TASK_FINDINGS])
    # Match D target propositions to A facts within the exact task, never by global wording alone.
    dp=root/'data/annotation/D_ablation_edit_check/items.csv';inputs.append(dp);fact_lookup=defaultdict(list)
    for r in assessed:fact_lookup[(r['domain'],r['task_id'],normalize(r['fact']))].append(r)
    links=[]
    for d in rows(dp):
        domain,_,base=d['cut_id'].split('/');key=(domain,base.split('__')[0],normalize(d['target']));matched=fact_lookup.get(key,[])
        for a in matched:
            if d['condition'].endswith('-F') and a['proposed_class']=='U':
                links.append(dict(edit_item=d['item'],fact_item=a['item'],condition=d['condition'],target=d['target'],original_class=a['original_class'],proposed_class=a['proposed_class'],issue='F condition targets a proposition recommended U',note=a['note']))
    write_csv(out/'ablation_class_conflicts.csv',links,fields=['edit_item','fact_item','condition','target','original_class','proposed_class','issue','note'])
    summary=dict(n_items=len(assessed),n_tasks=len(task_data),n_flagged=len(flagged),questionable_extraction=sum(r['questionable_extraction'] for r in assessed),questionable_type=sum(r['questionable_type'] for r in assessed),questionable_class=sum(r['questionable_class'] for r in assessed),original_classes=dict(Counter(r['original_class'] for r in assessed)),proposed_classes=dict(Counter(r['proposed_class'] for r in assessed)),task_findings=len(TASK_FINDINGS),grouping_candidates=len(DUPLICATES),sampled_D_class_conflicts=len(links),recovery_paths_replayed=0,method='assistant_evidence_audit')
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    hashes={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs};(out/'input_hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
    lines=['# Job A: direct fact inventory audit','',f'Assessed {len(assessed)} customer-script facts across {len(task_data)} airline/retail tasks. All frozen fact records match their source fact JSONs, and all 54 annotation scripts match an original task in the saved prefixes. No original annotations, task scripts, judgments or experiments were changed. This is assistant evidence analysis, not a new human-review assignment.','',
           '## Findings','',f'- Distinct flagged facts: {len(flagged)}.',f'- Questionable extraction/proposition scope: {summary["questionable_extraction"]}.',f'- Questionable semantic types: {summary["questionable_type"]}.',f'- Questionable U/F classes: {summary["questionable_class"]}.','- Counts overlap: a fact can have several problems. Unflagged is not proof of complete extraction or verified recoverability.',f'- {len(TASK_FINDINGS)} task-level omissions/ambiguities and {len(DUPLICATES)} repeated/refined grouping candidates are recorded separately. This is not an exhaustive count of every missing fact.','',
           '## Important examples','',
           '- A0306: an uncertain customer belief about April 2023 is U as a complete proposition. A database date is related evidence, not recovery of the belief. The sampled F edits D0001 and D0053 target this same proposition.',
           '- A0238–A0240: scripted incorrect order ID and conditional corrections are U; looking up the true order cannot recover what the customer would first say.',
           '- A0258: customer does not remember a gift-card ID is fused with stored-card availability. The memory statement is U; split it before treating the factual component as recoverable.',
           '- A0071: saved friend Ivan Smith is a profile passenger, not the primary authentication identity. A0177/A0332 are candidate stored account/order facts currently called U. Their suggested F-db class is not backed by a replayed retrieval path.',
           '- A0385–A0387: current camera lacking 10x should trigger a replacement lookup, not immediate cancellation. Cancellation depends on availability/price of the matching replacement.',
           '- A0040 turns fine after refunds into only after; A0250 broadens do not process the vacuum return into before processing anything. These alter scope.',
           '- A0278/A0279 bind older order to W2702727 without that binding appearing in the customer script. Original task context and later dialogue need reconciliation.',
           '- Tasks retail 98/99 omit the camera unchanged-other-options boundary; airline 8 omits a standalone no-baggage item. These omissions could affect all rendered handoffs, not just ablated ones.','',
           '## Classification and recovery limits','',
           'F-id is a lookup/identity role, not proof that the value must always come directly from the customer. Policies differ: airline user-ID collection and retail name/email authentication are different. Existing retail username F-db versus F-id assignments therefore need a consistent acquisition-role convention; this audit does not manufacture a global relabeling from field names.',
           'No recovery path was replayed. Proposed F-db means a plausible stored-fact source, conditional on retained authentication/lookup keys, not verified exact-proposition recoverability. U includes intent, authorization, uncertainty and memory even when related values are stored. Fact JSON db_recoverable and model_class are input annotations, not independent evidence.','',
           '## Action-argument links','',
           'gold_arg_candidates are explicitly heuristic leads drawn only from argument fields present in the recorded reference actions. none_identified does not mean a fact is irrelevant: reporting requests, budget constraints, sequencing and prohibitions often have no direct mutation argument. The reference action sequence is not ground truth for task interpretation; this audit does not approve it or treat a field-name match as causal proof.','',
           '## Consequence for ablation analysis','',
           f'{len(links)} sampled D edits labeled F target propositions now recommended U. See ablation_class_conflicts.csv; preserve the original condition labels and add an analysis classification rather than rewriting experimental data. Exact task/proposition matching is used; unmatched D targets are not presumed validated.',
           'Combine this audit with Job D: a textually clean edit can still have the wrong U/F class. Do not interpret F retrieval costs or U silent failures before resolving class conflicts and matching execution/baseline records. Next work is Job F outcome analysis, using these eligibility limitations.','',
           '## Artifacts and reproduction','',
           'fact_assessments.csv (425 rows), flagged_facts.csv, task_findings.csv, grouping_candidates.csv, ablation_class_conflicts.csv, summary.json, input_hashes.json. Every row references original task/fact sources. No additional human labeling is required to produce this audit; ambiguous cases stay flagged.',
           'Run python -m handoff.fact_audit --root .; standard library, no GPU/model calls. Tests: python -m unittest discover -s tests -p test_fact_audit.py.','']
    (out/'README.md').write_text('\n'.join(lines))
    for p in inputs:
        if hashlib.sha256(p.read_bytes()).hexdigest()!=hashes[str(p.relative_to(root))]:raise RuntimeError('Source changed during audit')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
