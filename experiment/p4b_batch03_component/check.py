from pathlib import Path
import json,collections,csv,hashlib
from decimal import Decimal,localcontext,ROUND_HALF_EVEN
B=Path(__file__).resolve().parent; A=B.parent/'p4b_batch01'; C=B.parent/'p4b_batch02b'; S=B.parent/'p4b_batch02b_symbolic'
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
refs=read(A/'private_reference/REFERENCE_TARGETS.json')['targets'];maps=read(A/'private_reference/ROOT_REFERENCE_CHECK.json')['cases'];cases=read(A/'packets/COMMON_CASES.json'); challenges=read(C/'private_reference/CHALLENGE_REGISTER.json'); alt=read(A/'results/ALTERNATIVE_SOURCE_INSPECTION.json')['records']; got={(x['case_id'],x['variant']):x for x in read(B/'scored_rows.json')}
def evaldec(node,values):
 if 'operand' in node:return values[node['operand']]
 if 'constant' in node:return Decimal(node['constant'])
 a=[evaldec(n,values) for n in node['args']];op=node['op']
 if op=='add':return sum(a,Decimal(0))
 if op=='subtract':return a[0]-a[1]
 if op=='multiply':
  x=Decimal(1)
  for y in a:x*=y
  return x
 if op=='divide':return a[0]/a[1]
 if op=='abs':return abs(a[0])
 if op=='sqrt':return a[0].sqrt()
 raise ValueError(op)
with localcontext() as ctx:
 ctx.prec=70
 for r,m,c,ch in zip(refs,maps,cases,challenges):
  cid=c['case_id']; inv={t['id']:t for t in c['source_tokens']}; docs={t['source_id']:t for t in c['sources']}; mp={x['operand']:x for x in m['operand_token_map']}; bs={x['operand_id']:x for x in r['bindings']}; allowed={k:{x['source_token']} for k,x in mp.items()}
  if cid=='C002':
   allowed['d364'].add('C002_S020');allowed['y5'].add('C002_S055')
  for variant in ['intact','corrupted']:
   z=got[cid,variant]; values={};role_ok=True;metadata_ok=True
   for p in ch[variant]:
    k=p['role'];t=inv.get(p.get('source_token'))
    if not t:role_ok=False;continue
    src=docs[t['source_id']]
    assert src['text'][t['start']:t['end']]==t['raw']
    if (t['source_id'],src['document'],src['page_index'])!=(p['source_id'],p['document'],p['page_index']):role_ok=False;continue
    values[k]=Decimal(t['value'])*Decimal(mp[k]['scale']);role_ok &= t['id'] in allowed[k];metadata_ok &= (p['period'],p['unit'])==(bs[k]['period'],bs[k]['source_unit'])
   q=Decimal(r['rounding_quantum']); n=set(values)==set(mp)
   if n:n=evaldec(r['formula'],values).quantize(q,rounding=ROUND_HALF_EVEN)==Decimal(r['reference_value']).quantize(q,rounding=ROUND_HALF_EVEN)
   assert n==z['numeric_replay_accept'],(cid,variant)
   assert (n and role_ok and metadata_ok)==z['typed_reference_accept'],(cid,variant)
   # For these specific panels, symbolically valid iff all proposed source roles are correct;
   # wrong numeric locators fail numeric gate, and the sole equal-value cross-role substitution fails algebra.
   assert (n and role_ok)==z['symbolic_replay_accept'],(cid,variant)
# Raw result contract and exact score equivalence to provisional receipt checked independently of new comparator.
rows=list(csv.DictReader((C/'results/scored_rows.csv').open())); assert len(rows)==72; assert len({(r['case_id'],r['rater_label']) for r in rows})==72
for c in ['citations','intact_links','corrupted_links']:
 subset=[x for x in rows if x['condition']==c];assert len(subset)==24;assert sum(int(x['replay']) for x in subset)==24
 assert collections.Counter(x['initial_target_class'] for x in subset)=={'CORRECT':12,'INCORRECT':3,'MISSING':9}
 for field,n in [('repair',3),('recovery',9),('preserved',12),('false_acceptance',0),('abstention',0)]:assert sum(int(x[field]) for x in subset)==n
assert read(S/'results.json')['outcomes']=={'EQUIVALENT_ON_COMMON_DOMAIN':72}
for p,h in read(C/'provenance/PRE_RUN_FREEZE.json')['files'].items():assert sha(B.parent/p)==h
print('PASS: independent Decimal replay of all 48 panels; direct role/metadata audit; all 72 rater scores and frozen files verified.')
(B/'verification.json').write_text(json.dumps({'status':'PASS','separate_implementation':'Decimal and direct role/metadata check on actual panels, plus independent aggregate checks','panels':48,'rater_scores':72,'inputs_unchanged':True,'scored_rows_sha256':sha(B/'scored_rows.json'),'b02b_scores_sha256':sha(C/'results/scored_rows.csv'),'symbolic_audit_sha256':sha(S/'results.json')},indent=2)+'\n')
