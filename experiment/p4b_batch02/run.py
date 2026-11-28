from pathlib import Path
import json, hashlib, csv, copy
from decimal import Decimal
from collections import defaultdict
B=Path(__file__).resolve().parent; A=B.parent/'p4b_batch01'
def load(p): return json.loads(p.read_text())
def dump(p,x): p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
refs=A/'private_reference/REFERENCE_TARGETS.json'; cases=A/'packets/COMMON_CASES.json'; alt=A/'results/ALTERNATIVE_SOURCE_INSPECTION.json'
targets=load(refs)['targets']; common=load(cases); alternatives=load(alt)['records']; assert len(targets)==len(common)==24
rows=[]; allowed={}; sources={}
for t,c in zip(targets,common):
 assert t['question']==c['question']; cid=c['case_id']; sources[cid]=c
 for b in t['bindings']:
  key=(cid,b['operand_id']); allowed[key]=[copy.deepcopy(b)]
  s=c['sources'][b['source_index']]; assert s['document']==b['doc_name'] and s['page_index']==b['page_index']; assert s['text'][b['token_char_start']:b['token_char_end']]==b['token']
  def add(kind,valid,x): rows.append({'case_id':cid,'operand_id':b['operand_id'],'fault':kind,'valid':valid,'binding':x})
  add('intact',True,copy.deepcopy(b))
  for kind,changes in [('wrong_location',{'token_char_start':len(s['text'])+1,'token_char_end':len(s['text'])+1+len(b['token'])}),('wrong_period',{'period':'CONSTRUCTED_WRONG_PERIOD'}),('wrong_unit',{'source_unit':'CONSTRUCTED_WRONG_UNIT'})]:
   x=copy.deepcopy(b); x.update(changes); add(kind,False,x)
  add('missing_binding',False,None)
  if cid=='C002':
   role='returned364day' if b['operand_id']=='d364' else 'returned5year'; other='returned5year' if role=='returned364day' else 'returned364day'
   for kind,valid,r in [('equivalent_location',True,role),('irrelevant_equal_number',False,other)]:
    a=next(q for q in alternatives if q['role']==r); x=copy.deepcopy(b); x.update(token_char_start=a['start'],token_char_end=a['end']); assert s['text'][a['start']:a['end']]==b['token']; add(kind,valid,x)
    if valid: allowed[key].append(x)
assert sum(len(t['bindings']) for t in targets)==64
for i,r in enumerate(rows): r['id']=f'B02-{i+1:04d}'
dump(B/'frozen_cases.json',rows)
dump(B/'freeze.json',{str(p.relative_to(B.parent.parent)):sha(p) for p in [refs,cases,alt,B/'PROTOCOL.md',B/'run.py',B/'frozen_cases.json']})
# Numeric occurrence checks the raw numeric token, ignoring its role. Locator adds exact source identity and span. Typed checks the frozen authorized binding contract.
fields=['source_index','doc_name','page_index','token','token_char_start','token_char_end','period','source_unit','scale_multiplier','normalized_value']
for r in rows:
 b=r['binding']; c=sources[r['case_id']]; numeric=locator=typed=False
 if b is not None:
  numeric=any(tok['raw']==b['token'] for tok in c['source_tokens']) or any(b['token'] in s['text'] for s in c['sources'])
  s=c['sources'][b['source_index']]; start,end=b['token_char_start'],b['token_char_end']; locator=numeric and s['document']==b['doc_name'] and s['page_index']==b['page_index'] and 0<=start<end<=len(s['text']) and s['text'][start:end]==b['token']
  typed=locator and any(all(b[k]==a[k] for k in fields) for a in allowed[(r['case_id'],r['operand_id'])])
 r.update(numeric=numeric,locator=locator,typed=typed)
summary={}
for policy in ['numeric','locator','typed']:
 summary[policy]={'valid_preserved':sum(r['valid'] and r[policy] for r in rows),'invalid_rejected':sum(not r['valid'] and not r[policy] for r in rows),'by_fault':{k:{'n':sum(r['fault']==k for r in rows),'accepted':sum(r['fault']==k and r[policy] for r in rows)} for k in sorted({r['fault'] for r in rows})}}
result={'records':len(rows),'valid':sum(r['valid'] for r in rows),'invalid':sum(not r['valid'] for r in rows),'policies':summary,'rater_judgments_new':0,'evidence_type':'constructed operand-level deterministic component challenge'}
dump(B/'results.json',result); dump(B/'scored_rows.json',rows)
with (B/'scored_rows.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=['id','case_id','operand_id','fault','valid','numeric','locator','typed'],extrasaction='ignore'); w.writeheader(); w.writerows(rows)
print(json.dumps(result,indent=2))
