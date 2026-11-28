"""Score actual returned B02b responses; fail closed on missing inputs/provenance.
Author-confirmed provenance amendment v1.1; original scorer preserved. No model calls, reference disclosure, or response fabrication.
"""
from pathlib import Path
from decimal import Decimal,ROUND_HALF_EVEN
import json,csv,hashlib,collections,datetime
import validate_ratings as contract
B=Path(__file__).resolve().parents[1];A=B.parent/'p4b_batch01'
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
def rnd(x,q):return Decimal(x).quantize(Decimal(q),rounding=ROUND_HALF_EVEN)
def score():
 freeze=read(B/'provenance/PRE_RUN_FREEZE.json');root=B.parent
 for f,h in freeze['files'].items():assert sha(root/f)==h,f
 paths={l:B/f'raw_ratings/Rater_{l}.json' for l in 'ABC'}
 side=B/'provenance/AUTHOR_CONFIRMED_EXECUTION.json'
 assert side.exists() and all(p.exists() for p in paths.values())
 sidecar=read(side);assert sidecar['assignment_confirmed'] is True and sidecar['isolated_package_execution_confirmed'] is True
 entries={e['rater_label']:e for e in sidecar['session_records']};assert set(entries)=={'Rater A','Rater B','Rater C'}
 for l,p in paths.items():
  e=entries['Rater '+l];assert e['launch_confirmed'] is True and e['fresh_session'] is True and e['response_sha256']==sha(p)
  assert e['packet_sha256']==sha(B/f'packets/Rater_{l}.json')
  assert e['execution_configuration'] is None and e['completion_observed_utc'] is None and e['format_retry_count'] is None
 calc=read(B/'packets/CALCULATOR_CASES.json');allocation={(r['rater_label'],r['case_id']):r for r in read(B/'provenance/ALLOCATION.json')};initial={r['case_id']:r for r in read(A/'private_reference/INITIAL_TARGETS.json')['rows']};maps={r['case_id']:r['operand_token_map'] for r in read(A/'private_reference/ROOT_REFERENCE_CHECK.json')['cases']};alt=read(A/'results/ALTERNATIVE_SOURCE_INSPECTION.json')['records'];refs=read(A/'private_reference/REFERENCE_TARGETS.json')['targets'];doc={f'C{i+1:03d}':r['document_id'] for i,r in enumerate(refs)}
 rows=[]
 for l,p in paths.items():
  label='Rater '+l;v=contract.validate_text(p.read_text(),calc);assert v['case_count']==24
  ar={x['case_id']:x for x in v['arithmetic']}
  for r in v['rows']:
   cid=r['case_id'];a=allocation[label,cid];i=initial[cid];q=i['rounding_quantum'];target=rnd(i['reference_value'],q);dec=r['decision'];fv=i['normalized_values'][0] if dec=='KEEP' and i['normalized_values'] else r['correction'] if dec=='REPAIR' else None;formula=ar[cid]['formula_value'];correct=fv is not None and rnd(fv,q)==target;replay=bool(correct and formula is not None and rnd(formula,q)==target);used=set(r['formula']);roles=[]
   for m in maps[cid]:
    allowed={m['source_token']}
    if cid=='C002':allowed|={x['token_id'] for x in alt if x['role']==('returned364day' if m['operand']=='d364' else 'returned5year')}
    roles.append(bool(allowed&used))
   cls=i['initial_target_class'];rows.append({'rater_label':label,'case_id':cid,'condition':a['condition'],'fault_class':a['fault_class'],'document_id':doc[cid],'initial_target_class':cls,'decision':dec,'correct':int(correct),'replay':int(replay),'repair':int(cls=='INCORRECT' and dec=='REPAIR' and replay),'recovery':int(cls=='MISSING' and dec=='REPAIR' and replay),'preserved':int(cls=='CORRECT' and correct),'false_acceptance':int(cls=='INCORRECT' and dec=='KEEP'),'abstention':int(dec=='ABSTAIN'),'all_recorded_roles_covered':int(all(roles))})
 assert len(rows)==72
 conditions=['citations','intact_links','corrupted_links'];counts={c:{'n':24,**{k:sum(x[k] for x in rows if x['condition']==c) for k in ['correct','replay','repair','recovery','preserved','false_acceptance','abstention','all_recorded_roles_covered']}} for c in conditions};paired=[]
 for cid in sorted(initial):
  cs={r['condition']:r for r in rows if r['case_id']==cid};assert set(cs)==set(conditions);paired.append({'case_id':cid,'fault_class':cs['corrupted_links']['fault_class'],**{k+'_'+m:cs[k][m] for k in conditions for m in ['correct','replay','all_recorded_roles_covered']},'corrupted_minus_intact_replay':cs['corrupted_links']['replay']-cs['intact_links']['replay'],'intact_minus_citation_replay':cs['intact_links']['replay']-cs['citations']['replay']})
 for fname,data in [('scored_rows.csv',rows),('paired.csv',paired)]:
  with (B/'results'/fname).open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
 dump(B/'results/RESULTS.json',{'n_questions':24,'judgments':72,'counts':counts,'paired_replay_differences':{k:sum(r[k] for r in paired) for k in ['corrupted_minus_intact_replay','intact_minus_citation_replay']},'by_fault':{fault:{c:{'n':sum(x['fault_class']==fault and x['condition']==c for x in rows),'replay':sum(x['replay'] for x in rows if x['fault_class']==fault and x['condition']==c)} for c in conditions} for fault in sorted({r['fault_class'] for r in rows})},'denominators':{'initial_incorrect':3,'initial_missing':9,'initial_correct':12},'note':'Author-confirmed assignment and isolated execution; detailed run metadata unrecorded. Fixed-cohort descriptive comparison; role coverage is a diagnostic, not semantic adjudication.'});dump(B/'results/EXECUTION_RECEIPT.json',{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'freeze_sha256':sha(B/'provenance/PRE_RUN_FREEZE.json'),'sidecar_sha256':sha(side),'responses':{l:sha(p) for l,p in paths.items()},'outputs':{f:sha(B/'results'/f) for f in ['scored_rows.csv','paired.csv','RESULTS.json']}})
if __name__=='__main__':score()
