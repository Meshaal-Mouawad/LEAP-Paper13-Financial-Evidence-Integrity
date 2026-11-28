from pathlib import Path
import json,hashlib,collections,csv,datetime,sys
import sympy as s
B=Path(__file__).resolve().parent; A=B.parent/'p4b_batch01'; C=B.parent/'p4b_batch02b'
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
files=[A/'private_reference/REFERENCE_TARGETS.json',A/'private_reference/ROOT_REFERENCE_CHECK.json',A/'packets/COMMON_CASES.json',A/'results/ALTERNATIVE_SOURCE_INSPECTION.json',C/'provenance/ALLOCATION.json',C/'results/scored_rows.csv',*[C/f'raw_ratings/Rater_{l}.json' for l in 'ABC'],B/'PROTOCOL.md',Path(__file__)]
freeze={str(p.relative_to(B.parent)):sha(p) for p in files};dump(B/'freeze.json',freeze)
refs=read(files[0])['targets']; checks=read(files[1])['cases']; cases=read(files[2]); alt=read(files[3])['records']; allocation={(r['rater_label'],r['case_id']):r['condition'] for r in read(files[4])}; prior={(r['rater_label'],r['case_id']):r for r in csv.DictReader(files[5].open())}
assert len(refs)==len(checks)==len(cases)==24 and len(prior)==72

def sym(name,value):
 v=s.Rational(value); return s.Symbol(name,positive=True) if v>0 else s.Symbol(name,negative=True) if v<0 else s.Symbol(name,real=True)
def expr_ref(node,variables):
 if 'operand' in node:return variables[node['operand']]
 if 'constant' in node:return s.Rational(node['constant'])
 a=[expr_ref(x,variables) for x in node['args']];op=node['op']
 return {'add':lambda:s.Add(*a),'subtract':lambda:a[0]-a[1],'multiply':lambda:s.Mul(*a),'divide':lambda:a[0]/a[1],'abs':lambda:s.Abs(a[0]),'sqrt':lambda:s.sqrt(a[0])}[op]()
def expr_rpn(tokens,token_map):
 stack=[]
 for t in tokens:
  if t in token_map:stack.append(token_map[t])
  elif t.startswith('K') and t[1:].isdigit():stack.append(s.Integer(t[1:]))
  elif t in ('NEG','ABS','SQRT'):
   a=stack.pop();stack.append({'NEG':lambda:-a,'ABS':lambda:s.Abs(a),'SQRT':lambda:s.sqrt(a)}[t]())
  else:
   b=stack.pop();a=stack.pop();stack.append({'ADD':lambda:a+b,'SUB':lambda:a-b,'MUL':lambda:a*b,'DIV':lambda:a/b}[t]())
 assert len(stack)==1
 return stack[0]
rows=[]
for c,r,m in zip(cases,refs,checks):
 cid=c['case_id'];assert m['case_id']==cid and c['question']==r['question']; inv={t['id']:t for t in c['source_tokens']}; variables={b['operand_id']:sym('x_'+b['operand_id'],b['normalized_value']) for b in r['bindings']}; token_map={p['source_token']:variables[p['operand']]/s.Rational(p['scale']) for p in m['operand_token_map']}; primary=set(token_map)
 if cid=='C002':
  token_map.update({a['token_id']:variables['d364' if a['role']=='returned364day' else 'y5'] for a in alt if a['role'].startswith('returned')})
 ref=expr_ref(r['formula'],variables)
 for l in 'ABC':
  label=f'Rater {l}'; row=next(x for x in read(C/f'raw_ratings/Rater_{l}.json') if x['case_id']==cid); used=set(row['formula'])&set(inv); extra=sorted(used-set(token_map)); mapping={**token_map,**{t:sym('u_'+t,inv[t]['value']) for t in extra}}
  if not row['formula']:outcome='NO_FORMULA';candidate=None;diff=None;witness=None
  else:
   candidate=expr_rpn(row['formula'],mapping);diff=s.simplify(candidate-ref);witness=None
   if diff==0:outcome='EQUIVALENT_ON_COMMON_DOMAIN'
   else:
    outcome='UNRESOLVED'
    for k in range(1,11):
     subs={v:s.Integer((-1 if v.is_negative else 1)*(5+k+2*j)) for j,v in enumerate(sorted(candidate.free_symbols|ref.free_symbols,key=str))}
     a=s.simplify(candidate.subs(subs));b=s.simplify(ref.subs(subs));d=s.simplify(a-b)
     if a.is_finite is True and b.is_finite is True and a.is_real is True and b.is_real is True and d.is_zero is False:
      outcome='COUNTEREXAMPLE';witness={'operands':{str(v):str(x) for v,x in subs.items()},'candidate':str(a),'reference':str(b),'difference':str(d)};break
  rows.append({'case_id':cid,'rater_label':label,'condition':allocation[(label,cid)],'original_numeric_correct':int(prior[(label,cid)]['correct']),'reference_expression':str(ref),'returned_expression':None if candidate is None else str(candidate),'reduced_difference':None if diff is None else str(diff),'symbolic_outcome':outcome,'unmapped_source_tokens':extra,'counterexample':witness})
assert len(rows)==72
summary={'analysis':'retrospective reference-assisted expression audit','rows':72,'cases':24,'new_ratings':0,'sympy_version':s.__version__,'outcomes':dict(collections.Counter(r['symbolic_outcome'] for r in rows)),'by_condition':{c:dict(collections.Counter(r['symbolic_outcome'] for r in rows if r['condition']==c)) for c in ['citations','intact_links','corrupted_links']},'unmapped_rows':sum(bool(r['unmapped_source_tokens']) for r in rows),'common_domain':'observed operand signs; both expressions defined; preexisting C002 alternative mapping','input_hashes_verified_after':all(sha(B.parent/p)==h for p,h in freeze.items())}
dump(B/'scored_rows.json',rows);dump(B/'results.json',summary);dump(B/'execution_receipt.json',{'executed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'inputs':freeze,'outputs':{p.name:sha(p) for p in [B/'scored_rows.json',B/'results.json']},'new_ratings':0});print(json.dumps(summary,indent=2));print([(r['case_id'],r['rater_label'],r['symbolic_outcome'],r['unmapped_source_tokens'],r['reduced_difference']) for r in rows if r['symbolic_outcome']!='EQUIVALENT_ON_COMMON_DOMAIN'])
