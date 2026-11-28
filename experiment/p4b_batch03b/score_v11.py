from pathlib import Path
from decimal import Decimal as D, ROUND_HALF_EVEN
import json,hashlib,csv,collections,re
B=Path(__file__).resolve().parent; A=B.parent/'p4b_batch01'; C=B.parent/'p4b_batch02b'
def load(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
OUT=B/"amended";OUT.mkdir(exist_ok=True)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
cs=load(B/'source_inputs.json'); fits=load(B/'fits.json'); cand=load(B/'candidate_inputs.json'); panels=load(C/'private_reference/CHALLENGE_REGISTER.json');assert [c['case_id'] for c in cs]==[f['case_id'] for f in fits]==[p['case_id'] for p in panels]==[x['case_id'] for x in cand]
# Verification stage never uses evaluation references or classes.
outputs=[];proposals=[]
for c,f,d,p in zip(cs,fits,cand,panels):
 cid=c['case_id']; q=D(c['rounding_quantum']); vals=d['normalized_values']; rounded={D(v).quantize(q,rounding=ROUND_HALF_EVEN) for v in vals}; initial=next(iter(rounded)) if len(rounded)==1 else None
 # Explicit alternate locators are derived only from the same agreement's own borrowing-limit clause.
 aliases={}
 if cid=='C002':
  src=next(s for s in c['sources'] if s['source_id']=='D01'); text=src['text']
  for role,description in [('d364','364 Day'),('y5','Five Year')]:
   pattern=r'The 2023 '+description+r' Credit Agreement\s+enables PepsiCo and its borrowing subsidiaries to borrow up to \$([\d,]+)'
   ms=list(re.finditer(pattern,text,re.I)); assert len(ms)==1
   start,end=ms[0].span(1); ts=[t for t in c['source_tokens'] if t['source_id']=='D01' and t['start']==start and t['end']==end]
   assert len(ts)==1 and D(ts[0]['value'])==D(f['bindings'][role]['value'])
   aliases[role]={ts[0]['id']}
 authority=D(f['value']) if f['value'] is not None else None
 common={'case_id':cid,'initial':str(initial) if initial is not None else None,'fit':f['value'],'fit_error':f['error']}
 for pol in ['direct','source_recompute','typed_refit_intact','typed_refit_corrupted']:
  if pol=='direct':out=initial;decision='ACCEPT' if initial is not None else 'ABSTAIN'
  elif authority is None:out=None;decision='ABSTAIN'
  elif initial is None or initial!=authority:out=authority;decision='REPAIR'
  else:out=initial;decision='KEEP'
  outputs.append(dict(common,policy=pol,final=None if out is None else str(out),decision=decision))
 for variant in ['intact','corrupted']:
  violations=[];missing=[]
  for z in p[variant]:
   role=z['role']; binding=f['bindings'].get(role)
   if binding is None:missing.append(role+':unresolved_authority');continue
   if not z.get('source_token'):missing.append(role+':missing_link');continue
   for k,v in [('source_token','token'),('source_id','source_id'),('document','document'),('page_index','page_index'),('period','period'),('unit','unit')]:
    if z.get(k)!=binding[v] and not (k=='source_token' and z.get(k) in aliases.get(role,set())):violations.append(role+':'+k)
  if f['value'] is None:missing.append('incomplete_fit')
  verdict='REJECT' if violations else 'ABSTAIN' if missing else 'ACCEPT'
  proposals.append({'case_id':cid,'variant':variant,'fault':p['fault'],'fit_complete':f['value'] is not None,'verdict':verdict,'violations':violations,'missing':missing,'refit_value':f['value']})
# Save unscored outputs before loading private evaluation truth.
save(OUT/'unscored_outputs.json',outputs);save(OUT/'proposal_verdicts.json',proposals)
refs=load(A/'private_reference/REFERENCE_TARGETS.json')['targets'];truth=load(A/'private_reference/INITIAL_TARGETS.json')['rows']; assert len(refs)==len(truth)==24
ref={c['case_id']:(D(r['reference_value']).quantize(D(c['rounding_quantum']),rounding=ROUND_HALF_EVEN),t['initial_target_class']) for c,r,t in zip(cs,refs,truth)}
rows=[]
for x in outputs:
 target,cl=ref[x['case_id']];ok=x['final'] is not None and D(x['final'])==target;rows.append(dict(x,reference=str(target),initial_class=cl,correct=ok,false_accept=x['final'] is not None and not ok))
summary={}
for pol in ['direct','source_recompute','typed_refit_intact','typed_refit_corrupted']:
 rr=[r for r in rows if r['policy']==pol];summary[pol]={'n':len(rr),'correct':sum(r['correct'] for r in rr),'abstain':sum(r['final'] is None for r in rr),'wrong_final':sum(r['false_accept'] for r in rr),'by_initial_class':{k:{'n':sum(r['initial_class']==k for r in rr),'correct':sum(r['correct'] and r['initial_class']==k for r in rr)} for k in ['CORRECT','INCORRECT','MISSING']}}
prop={v:dict(collections.Counter(r['verdict'] for r in proposals if r['variant']==v)) for v in ['intact','corrupted']}
by_fault={f:dict(collections.Counter(r['verdict'] for r in proposals if r['variant']=='corrupted' and r['fault']==f)) for f in sorted({r['fault'] for r in proposals})}
fit_matches=[]
for c,f,r in zip(cs,fits,refs):
 rr={b['operand_id']:b for b in r['bindings']}; ts={t['id']:t for t in c['source_tokens']};m=[]
 for role,b in f['bindings'].items():
  if role not in rr:continue
  o=rr[role];t=ts[b['token']];same=(b['document']==o['doc_name'] and b['page_index']==o['page_index'] and t['start']==o['token_char_start'] and t['end']==o['token_char_end'] and b['period']==o['period'] and b['unit']==o['source_unit']);m.append({'role':role,'same_reference_binding':same})
 fit_matches.append({'case_id':c['case_id'],'fit_complete':f['value'] is not None,'value_correct':f['value'] is not None and D(f['value'])==ref[c['case_id']][0],'n_ref_bindings':len(rr),'matches':m})
result={'scope':'local source-only targeted adapters; reused pre-label candidate extraction, no new model calls; not literal published method runs','fits_complete':sum(f['value'] is not None for f in fits),'fits_correct':sum(f['value_correct'] for f in fit_matches),'fit_errors':{f['case_id']:f['error'] for f in fits if f['error']},'policies':summary,'proposal_verdicts':prop,'corrupted_by_fault':by_fault,'binding_matches':{'exact':sum(m['same_reference_binding'] for f in fit_matches for m in f['matches']),'extracted':sum(len(f['matches']) for f in fit_matches),'reference_total':sum(f['n_ref_bindings'] for f in fit_matches)},'unscored_outputs_sha256':digest(OUT/'unscored_outputs.json'),'proposal_verdicts_sha256':digest(OUT/'proposal_verdicts.json')}
save(OUT/'scored_outputs.json',rows);save(OUT/'fit_binding_comparison.json',fit_matches);save(OUT/'results.json',result)
print(json.dumps(result,indent=2))
