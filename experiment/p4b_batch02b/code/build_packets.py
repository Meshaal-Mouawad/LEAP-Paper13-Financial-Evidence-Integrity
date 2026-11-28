from pathlib import Path
import json,hashlib,random,copy,re,shutil,collections,datetime,sys
B=Path(__file__).resolve().parents[1];A=B.parent/'p4b_batch01'
sys.path.insert(0,str(A/'code'));import closed_schema

def read(p):return json.loads(p.read_text())
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for row in read(A/'provenance/PRE_RUN_FREEZE.json')['files']:
 assert sha(A/row['path'])==row['sha256'],row['path']
common=read(A/'packets/COMMON_CASES.json');refs=read(A/'private_reference/REFERENCE_TARGETS.json')['targets'];mappings=read(A/'private_reference/ROOT_REFERENCE_CHECK.json')['cases'];alt=read(A/'results/ALTERNATIVE_SOURCE_INSPECTION.json')['records']
assert len(common)==len(refs)==len(mappings)==24
conditions=['citations','intact_links','corrupted_links'];faults=['wrong_location','wrong_period','wrong_unit','missing_link'];allocated=[];stress=[];packets={l:[] for l in 'ABC'}
for i,(c,ref,m) in enumerate(zip(common,refs,mappings)):
 cid=c['case_id'];assert cid==m['case_id'] and c['question']==ref['question'];toks={t['id']:t for t in c['source_tokens']}; bindings={x['operand_id']:x for x in ref['bindings']}; source={s['source_id']:s for s in c['sources']}
 panel=[]
 for p in m['operand_token_map']:
  op=p['operand'];b=bindings[op];token=p['source_token'];
  if cid=='C002':token=next(a['token_id'] for a in alt if a['role']==('returned364day' if op=='d364' else 'returned5year'))
  t=toks[token];s=source[t['source_id']];assert s['document']==b['doc_name'] and s['page_index']==b['page_index'] and s['text'][t['start']:t['end']]==t['raw']
  panel.append({'role':op,'period':b['period'],'unit':b['source_unit'],'source_id':t['source_id'],'document':s['document'],'page_index':s['page_index'],'source_token':token})
 cit=[{k:v for k,v in p.items() if k!='source_token'} for p in panel]; corrupt=copy.deepcopy(panel);target=corrupt[0];fault=faults[(i//3)%4]
 if cid=='C002':
  assert fault=='wrong_location';fault='equal_number_cross_role';target['source_token']=panel[1]['source_token'];assert toks[target['source_token']]['value']==toks[panel[0]['source_token']]['value']
 elif fault=='wrong_location':
  used={p['source_token'] for p in panel};v=toks[target['source_token']]['value'];decoy=next(t for t in c['source_tokens'] if t['source_id']==target['source_id'] and t['id'] not in used and t['value']!=v);target['source_token']=decoy['id']
 elif fault=='wrong_period':
  target['period']=re.sub(r'20\d{2}',lambda x:str(int(x[0])-1),target['period'],count=1);assert target['period']!=panel[0]['period']
 elif fault=='wrong_unit':target['unit']={'USD':'USD_million','USD_million':'USD_thousand','USD_thousand':'USD_million','USD_billion':'USD_million','percent':'ratio'}.get(target['unit'],'USD');assert target['unit']!=panel[0]['unit']
 elif fault=='missing_link':target.pop('source_token')
 diff=[(j,k) for j,(p,q) in enumerate(zip(panel,corrupt)) for k in set(p)|set(q) if p.get(k)!=q.get(k)];assert len(diff)==1 and diff[0][0]==0
 stress.append({'case_id':cid,'fault':fault,'changed_field':diff[0][1],'intact':panel,'corrupted':corrupt,'citation':cit})
 for ri,l in enumerate('ABC'):
  cond=conditions[(i+ri)%3]; item=copy.deepcopy(c);item.pop('source_tokens')
  for src in item['sources']:
   raw=src['text'];src['original_text_sha256']=src.pop('sha256')
   for t in sorted((x for x in c['source_tokens'] if x['source_id']==src['source_id']),key=lambda t:t['end'],reverse=True):raw=raw[:t['end']]+'['+t['id']+']'+raw[t['end']:]
   src['text']=raw
  item['evidence_proposals']=copy.deepcopy({'citations':cit,'intact_links':panel,'corrupted_links':corrupt}[cond]);packets[l].append(item);allocated.append({'rater_label':'Rater '+l,'case_id':cid,'condition':cond,'fault_class':fault})
for l,packet in packets.items():
 random.Random(27112621+ord(l)-ord('A')).shuffle(packet);dump(B/f'packets/Rater_{l}.json',packet)
calc=read(A/'packets/CALCULATOR_CASES.json');dump(B/'packets/CALCULATOR_CASES.json',calc)
for l in 'ABC':dump(B/f'schemas/Rater_{l}.schema.json',closed_schema.build_schema(calc))
dump(B/'provenance/ALLOCATION.json',allocated);dump(B/'private_reference/CHALLENGE_REGISTER.json',stress)
# Match source and draft content exactly across arms; ensure one case per condition and equal allocation.
by_case=collections.defaultdict(list)
for l,p in packets.items():
 for c in p:by_case[c['case_id']].append({k:v for k,v in c.items() if k!='evidence_proposals'})
assert all(len(v)==3 and v[0]==v[1]==v[2] for v in by_case.values())
assert all(sum(x['case_id']==cid and x['condition']==co for x in allocated)==1 for cid in by_case for co in conditions)
assert all(sum(x['rater_label']=='Rater '+l and x['condition']==co for x in allocated)==8 for l in 'ABC' for co in conditions)
counts=dict(collections.Counter(r['fault'] for r in stress));assert counts=={'wrong_location':5,'equal_number_cross_role':1,'wrong_period':6,'wrong_unit':6,'missing_link':6}
dump(B/'provenance/PACKET_BUILD_RECEIPT.json',{'prepared_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'cases':24,'assigned_rows':72,'faults':counts,'identical_common_fields':True,'one_modified_field_per_corrupted_case':True,'reference_anchored_proposals':True,'fresh_sessions':0,'returned_ratings':0,'prior_B01_freeze_verified':True});print(counts)
