from pathlib import Path
import json, hashlib, csv, collections, datetime
from decimal import Decimal,localcontext,ROUND_HALF_EVEN
import sympy as s
B=Path(__file__).resolve().parent; A=B.parent/'p4b_batch01'; C=B.parent/'p4b_batch02b'
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
paths=[A/'private_reference/REFERENCE_TARGETS.json',A/'private_reference/ROOT_REFERENCE_CHECK.json',A/'packets/COMMON_CASES.json',A/'results/ALTERNATIVE_SOURCE_INSPECTION.json',C/'private_reference/CHALLENGE_REGISTER.json',B/'PROTOCOL.md',Path(__file__)]
freeze={str(p.relative_to(B.parent)):sha(p) for p in paths};dump(B/'freeze.json',freeze)
refs=read(paths[0])['targets']; checks=read(paths[1])['cases']; cases=read(paths[2]); alt=read(paths[3])['records']; challenges=read(paths[4]); assert len(refs)==len(checks)==len(cases)==len(challenges)==24

def expr(node,vals):
 if 'operand' in node:return vals[node['operand']]
 if 'constant' in node:return s.Rational(node['constant'])
 a=[expr(x,vals) for x in node['args']]; op=node['op']
 return {'add':lambda:s.Add(*a),'subtract':lambda:a[0]-a[1],'multiply':lambda:s.Mul(*a),'divide':lambda:a[0]/a[1],'abs':lambda:s.Abs(a[0]),'sqrt':lambda:s.sqrt(a[0])}[op]()
def sym(name,val):
 x=s.Rational(val);return s.Symbol(name,positive=True) if x>0 else s.Symbol(name,negative=True) if x<0 else s.Symbol(name,real=True)
def quant(x,q):
 with localcontext() as c:
  c.prec=70
  return Decimal(str(s.N(x,65))).quantize(Decimal(q),rounding=ROUND_HALF_EVEN)
rows=[]
for c,r,m,ch in zip(cases,refs,checks,challenges):
 cid=c['case_id'];assert m['case_id']==ch['case_id']==cid and c['question']==r['question']
 inv={t['id']:t for t in c['source_tokens']}; src={t['source_id']:t for t in c['sources']}; bindings={b['operand_id']:b for b in r['bindings']}; mp={p['operand']:p for p in m['operand_token_map']}; assert set(bindings)==set(mp)
 var={k:sym('x_'+k,b['normalized_value']) for k,b in bindings.items()}; token_roles={p['source_token']:k for k,p in mp.items()}; allowed={k:{p['source_token']} for k,p in mp.items()}
 if cid=='C002':
  for a in alt:
   if a['role'].startswith('returned'):
    k='d364' if a['role']=='returned364day' else 'y5';token_roles[a['token_id']]=k;allowed[k].add(a['token_id'])
 ref=expr(r['formula'],var); target=Decimal(r['reference_value']).quantize(Decimal(r['rounding_quantum']),rounding=ROUND_HALF_EVEN)
 for variant in ['intact','corrupted']:
  panel=ch[variant]; numeric={}; symbolic={}; errors=[]; typed_errors=[]
  for z in panel:
   k=z['role'];t=z.get('source_token');b=bindings[k];p=mp[k]
   if t not in inv:
    errors.append(k+':missing_or_unknown_token');typed_errors.append(k+':unauthorized_token');continue
   tok=inv[t];doc=src[tok['source_id']]
   if tok['source_id']!=z['source_id'] or doc['document']!=z['document'] or doc['page_index']!=z['page_index'] or not (0<=tok['start']<tok['end']<=len(doc['text'])) or doc['text'][tok['start']:tok['end']]!=tok['raw']:
    errors.append(k+':locator_mismatch');continue
   scale=s.Rational(p['scale']);numeric[k]=s.Rational(tok['value'])*scale
   orig=token_roles.get(t);symbolic[k]=(var[orig]*scale/s.Rational(mp[orig]['scale']) if orig is not None else sym('u_'+t,tok['value'])*scale)
   if t not in allowed[k]:typed_errors.append(k+':unauthorized_role_token')
   if z['document']!=b['doc_name'] or z['page_index']!=b['page_index']:typed_errors.append(k+':document_or_page')
   if z['period']!=b['period']:typed_errors.append(k+':period')
   if z['unit']!=b['source_unit']:typed_errors.append(k+':unit')
  complete=set(numeric)==set(bindings) and len(panel)==len(bindings) and not errors
  nv=None;nr=None;diff=None;eq=False
  if complete:
   try:
    nv=expr(r['formula'],numeric)
    if nv.is_finite is True and nv.is_real is True:nr=quant(nv,r['rounding_quantum'])
    diff=s.simplify(expr(r['formula'],symbolic)-ref);eq=diff==0
   except (ValueError,ArithmeticError,TypeError):errors.append('calculation_failure')
  a=complete and not errors and nr==target; b=bool(a and eq); t=bool(b and not typed_errors)
  rows.append({'case_id':cid,'document_id':r['document_id'],'variant':variant,'fault_class':ch['fault'],'target':str(target),'replayed':None if nr is None else str(nr),'symbolic_difference':None if diff is None else str(diff),'locator_errors':errors,'typed_errors':typed_errors,'numeric_replay_accept':bool(a),'symbolic_replay_accept':b,'typed_reference_accept':t})
assert len(rows)==48
policies=['numeric_replay_accept','symbolic_replay_accept','typed_reference_accept'];summary={'scope':'exploratory reference-assisted component comparison on actual B02b proposal panels','pairs':24,'panels':48,'new_ratings':0,'by_policy':{p:{'intact_accepted':sum(x[p] for x in rows if x['variant']=='intact'),'corrupted_rejected':sum(not x[p] for x in rows if x['variant']=='corrupted'),'corrupted_accepted':sum(x[p] for x in rows if x['variant']=='corrupted')} for p in policies},'by_fault':{f:{'n':sum(x['variant']=='corrupted' and x['fault_class']==f for x in rows),**{p:sum(not x[p] for x in rows if x['variant']=='corrupted' and x['fault_class']==f) for p in policies}} for f in sorted({r['fault_class'] for r in rows})},'input_hashes_verified_after':all(sha(B.parent/p)==h for p,h in freeze.items()),'sympy_version':s.__version__}
dump(B/'scored_rows.json',rows);dump(B/'results.json',summary)
with (B/'scored_rows.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
dump(B/'execution_receipt.json',{'executed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'inputs':freeze,'outputs':{f:sha(B/f) for f in ['scored_rows.json','scored_rows.csv','results.json']},'new_ratings':0})
print(json.dumps(summary,indent=2));print('Intact failures:',[(r['case_id'],r['locator_errors'],r['typed_errors'],r['replayed']) for r in rows if r['variant']=='intact' and not r['typed_reference_accept']])
