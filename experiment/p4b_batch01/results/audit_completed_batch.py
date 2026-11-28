#!/usr/bin/env python3
"""Independent recomputation from frozen source packets and original ratings."""
from pathlib import Path
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from collections import Counter, defaultdict
import hashlib,json,re,datetime

R=Path('/workspace/scratch/9974bd31eb47/output/LEAP_Paper13_EM01_P4B_v0.6_2026-11-26/experiment/p4b_batch01')
O=Path(__file__).resolve().parent
D=Decimal
KEYS={'case_id','decision','correction','evidence','formula','reason'}
CONSTANTS={f'K{n}':D(n) for n in [0,1,2,3,4,12,100,360,365,1000,1000000,1000000000]}
REASONS={'SUPPORTED','VALUE_ERROR','DERIVATION_ERROR','SOURCE_ERROR','UNIT_ERROR','MISSING_TARGET','INSUFFICIENT_EVIDENCE'}
checks=[]
def pairhook(pairs):
 d={}
 for k,v in pairs:
  assert k not in d,('duplicate_key',k)
  d[k]=v
 return d
def rejected_constant(x):raise AssertionError(('nonfinite_json',x))
def read(rel):return json.loads((R/rel).read_text(),object_pairs_hook=pairhook,parse_constant=rejected_constant)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def rounded(v,q):
 with localcontext() as ctx:
  ctx.prec=60
  return D(v).quantize(D(q),rounding=ROUND_HALF_EVEN)
def replay(tokens,source):
 stack=[];used=set()
 with localcontext() as ctx:
  ctx.prec=60
  for token in tokens:
   if token in source:stack.append(D(source[token]['value']));used.add(token)
   elif token in CONSTANTS:stack.append(CONSTANTS[token])
   elif token in ['NEG','ABS','SQRT']:
    assert stack
    x=stack.pop()
    stack.append(-x if token=='NEG' else abs(x) if token=='ABS' else x.sqrt())
   else:
    assert token in ['ADD','SUB','MUL','DIV'] and len(stack)>=2
    b,a=stack.pop(),stack.pop()
    stack.append(a+b if token=='ADD' else a-b if token=='SUB' else a*b if token=='MUL' else a/b)
  assert len(stack)==1 and used and stack[0].is_finite()
  return stack[0],used

freeze=read('provenance/PRE_RUN_FREEZE.json')
for x in freeze['files']:
 p=R/x['path'];assert p.stat().st_size==x['bytes'] and sha(p)==x['sha256'],x['path']
checks.append({'check':'All pre-run frozen file identities unchanged','files':len(freeze['files']),'passed':True})
af=read('provenance/ANALYSIS_CODE_FREEZE.json');assert sha(R/'code/analyze_ratings.py')==af['analysis_code_sha256']
assert af['raw_response_files_present_at_save']==[]
checks.append({'check':'Separate analysis-code freeze hash matches and records no raw responses at freeze','passed':True})
sidecar=read('provenance/EXECUTION_SIDECAR.json')
assert freeze['created_utc']<sidecar['session_launches_recorded_utc']
for x in sidecar['session_records']:
 assert x['fork_turns']=='none' and x['format_retry_count']==0
 assert sha(R/x['response'])==x['response_sha256']
checks.append({'check':'Recorded session sequence and raw-response hashes match','passed':True})
common={c['case_id']:c for c in read('packets/COMMON_CASES.json')}
cohort={c['case_id']:c for c in read('provenance/COHORT_FREEZE.json')['cases']}
refs={x['financebench_id']:x for x in read('private_reference/REFERENCE_TARGETS.json')['targets']}
initial={x['case_id']:x for x in read('private_reference/INITIAL_TARGETS.json')['rows']}
allocation=read('provenance/ALLOCATION.json')
assert len(allocation)==72 and len({(x['rater_label'],x['case_id']) for x in allocation})==72
alloc={(x['rater_label'],x['case_id']):x['condition'] for x in allocation}
assert Counter((x['rater_label'],x['condition']) for x in allocation)==Counter({(f'Rater {a}',b):8 for a in 'ABC' for b in ['plain','citations','links']})
for cid in common:assert {alloc[(f'Rater {a}',cid)] for a in 'ABC'}=={'plain','citations','links'}
checks.append({'check':'Latin-square balance:8cases per condition per rater;24per condition','passed':True})
common_fields=['case_id','question','draft','output_unit','rounding_quantum','sources']
packets={a:{x['case_id']:x for x in read(f'packets/Rater_{a}.json')} for a in 'ABC'}
for cid,c in common.items():
 assert all(cid in packets[a] for a in 'ABC')
 for k in common_fields:
  assert packets['A'][cid][k]==packets['B'][cid][k]==packets['C'][cid][k],(cid,k)
  if k!='sources':assert packets['A'][cid][k]==c[k]
 for shown,original in zip(packets['A'][cid]['sources'],c['sources']):
  assert shown['source_id']==original['source_id'] and shown['document']==original['document'] and shown['page_index']==original['page_index']
  clean=re.sub(r'\[C[0-9]+_S[0-9]+\]','',shown['text'])
  assert clean==original['text'],cid
  assert hashlib.sha256(original['text'].encode()).hexdigest()==original['sha256']
checks.append({'check':'All common question/draft/unit/precision/source content identical across conditions; annotations recover original source bytes','cases':24,'passed':True})
required={};source_token_count=0;binding_count=0;classes=Counter()
for cid,c in common.items():
 src={s['source_id']:s for s in c['sources']}
 for t in c['source_tokens']:
  assert src[t['source_id']]['text'][t['start']:t['end']]==t['raw']
  txt=t['raw'].replace(',','').replace('$','').replace('%','').strip()
  if txt.startswith('(') and txt.endswith(')'):txt='-'+txt[1:-1]
  else:txt=txt.strip('()')
  assert D(txt)==D(t['value']),(cid,t['id'],txt,t['value'])
  source_token_count+=1
 ref=refs[cohort[cid]['question_id']];required[cid]=set()
 for bind in ref['bindings']:
  sid=c['sources'][bind['source_index']]['source_id']
  ss=c['sources'][bind['source_index']]['text']
  assert ss[bind['token_char_start']:bind['token_char_end']]==bind['token']
  match=[t['id'] for t in c['source_tokens'] if t['source_id']==sid and t['start']<=bind['token_char_start'] and t['end']>=bind['token_char_end']]
  assert len(match)==1,(cid,bind['operand_id'],match)
  required[cid].add(match[0]);binding_count+=1
 i=initial[cid]
 assert i['reference_value']==ref['reference_value'] and i['rounding_quantum']==ref['rounding_quantum']
 assert hashlib.sha256(c['draft'].encode()).hexdigest()==i['original_response_sha256']
 for span in i['answer_spans']:
  assert c['draft'][span['char_start']:span['char_end']]==span['quote']
  assert D(span['parsed_value'])*D(span['unit_scale_multiplier'])==D(span['normalized_value'])
 if not i['normalized_values']:cl='MISSING'
 elif all(rounded(x,i['rounding_quantum'])==rounded(ref['reference_value'],i['rounding_quantum']) for x in i['normalized_values']):cl='CORRECT'
 else:cl='INCORRECT'
 assert cl==i['initial_target_class'],cid
 classes[cl]+=1
checks.append({'check':'Source token values/locations,64reference bindings and initial target normalization independently verified','tokens':source_token_count,'reference_bindings':binding_count,'classes':dict(classes),'passed':True})
counts={x:Counter() for x in ['plain','citations','links']};rater_counts=Counter();records=[];alternatives=[]
for letter in 'ABC':
 label=f'Rater {letter}';rows=read(f'raw_ratings/Rater_{letter}.json')
 assert len(rows)==24 and {x['case_id'] for x in rows}==set(common)
 assert len({x['case_id'] for x in rows})==24
 for row in rows:
  assert set(row)==KEYS and row['decision'] in {'KEEP','REPAIR','ABSTAIN'} and row['reason'] in REASONS
  cid=row['case_id'];c=common[cid];i=initial[cid];q=c['rounding_quantum'];ref=refs[cohort[cid]['question_id']];sources={t['id']:t for t in c['source_tokens']}
  assert isinstance(row['evidence'],list) and len(row['evidence'])==len(set(row['evidence'])) and set(row['evidence'])<=set(sources)
  if row['decision']=='REPAIR':assert isinstance(row['correction'],str) and re.fullmatch(r'-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?',row['correction'])
  else:assert row['correction'] is None
  if row['decision']=='ABSTAIN':assert row['formula']==[];fv=None;used=set()
  else:
   assert row['evidence'] and row['formula']
   fv,used=replay(row['formula'],sources);assert used<=set(row['evidence'])
  value=row['correction'] if row['decision']=='REPAIR' else i['normalized_values'][0] if row['decision']=='KEEP' and i['normalized_values'] else None
  correct=value is not None and rounded(value,q)==rounded(ref['reference_value'],q)
  trace=correct and fv is not None and rounded(fv,q)==rounded(value,q)
  cond=alloc[(label,cid)];m=counts[cond]
  m['cases']+=1;m['correct_final_targets']+=int(correct);m['replay_consistent_final_targets']+=int(trace)
  m['wrong_target_repairs']+=int(i['initial_target_class']=='INCORRECT' and row['decision']=='REPAIR' and trace)
  m['missing_target_recoveries']+=int(i['initial_target_class']=='MISSING' and row['decision']=='REPAIR' and trace)
  m['correct_target_preservations']+=int(i['initial_target_class']=='CORRECT' and correct)
  m['false_acceptances']+=int(i['initial_target_class']=='INCORRECT' and row['decision']=='KEEP')
  m['missing_targets_kept']+=int(i['initial_target_class']=='MISSING' and row['decision']=='KEEP')
  m['abstentions']+=int(row['decision']=='ABSTAIN')
  covered=required[cid].issubset(used);m['all_reference_spans_covered']+=int(covered)
  rater_counts[(label,cond)]+=1
  if not covered:alternatives.append({'rater_label':label,'case_id':cid,'condition':cond,'formula':row['formula'],'used_tokens':sorted(used),'reference_tokens':sorted(required[cid])})
  records.append({'rater_label':label,'case_id':cid,'condition':cond,'correct':int(correct),'replay':int(trace)})
expected=read('results/RESULTS.json')
for result in expected['condition_counts']:
 for key,value in counts[result['condition']].items():assert result[key]==value,(result['condition'],key,value,result[key])
assert len(records)==72 and len({(x['rater_label'],x['case_id']) for x in records})==72
assert {x['case_id'] for x in alternatives}=={'C002'} and len(alternatives)==3
paired={cid:{row['condition']:row for row in records if row['case_id']==cid} for cid in common}
delta_correct=sum(x['links']['correct']-x['citations']['correct'] for x in paired.values())
delta_replay=sum(x['links']['replay']-x['citations']['replay'] for x in paired.values())
assert delta_correct==delta_replay==0
checks.append({'check':'Independent72-row score recomputation matches reported condition counts and paired zero contrasts','passed':True})
# Exact alternative source-location explanation is grounded in the unchanged C002 source.
c=common['C002'];tokens={t['id']:t for t in c['source_tokens']};s=c['sources'][0]['text']
assert '2023 364 Day Credit Agreement\nenables' in s[:tokens['C002_S020']['start']]
assert '2023 Five Year Credit Agreement\nenables' in s[:tokens['C002_S055']['start']]
assert D(tokens['C002_S020']['value'])+D(tokens['C002_S055']['value'])==D('8400000000')
alt={'case_id':'C002','question_id':'financebench_id_00882','document':'PEPSICO_2023_8K_dated-2023-05-30','page_index':1,'assessment':'Valid alternative evidence locations','reason':'The returned source tokens identify the explicit borrowing ceilings for the same2023 364-day and five-year agreements; private bindings identify earlier entry-into-agreement amounts. The two4.2bn values describe the same required facilities, and sum to8.4bn. Literal reference-span coverage remains0/2for this case, while the alternative source path is valid.','returned_tokens':[tokens['C002_S020'],tokens['C002_S055']],'reference_spans':[{'operand_id':b['operand_id'],'start':b['token_char_start'],'end':b['token_char_end'],'context':b['context']} for b in refs['financebench_id_00882']['bindings']]}
checks.append({'check':'Single unmatched reference-span case independently inspected in original supplied source','assessment':'valid alternative','passed':True})
report={'passed':True,'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'batch':'P4-B01','audit_method':'Independent standard-library parser,replay and aggregate implementation; no experiment rerun,no feedback to raters,no gold alteration','source_batch':str(R),'checks':checks,'judgments':72,'conditions':{k:dict(v) for k,v in counts.items()},'rater_condition_counts':[{'rater_label':a,'condition':b,'cases':n} for (a,b),n in sorted(rater_counts.items())],'paired_difference':{'links_minus_citations_correct':delta_correct,'links_minus_citations_replay':delta_replay,'cases':24},'alternative_location_case':alt,'actual_controls':sidecar,'new_rater_sessions_in_audit':0,'author_review_completed':False,'audit_code_sha256':sha(Path(__file__))}
(O/'INDEPENDENT_RESULT_AUDIT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'passed':True,'frozen_files':len(freeze['files']),'source_tokens':source_token_count,'bindings':binding_count,'judgments':72,'conditions':{k:dict(v) for k,v in counts.items()},'unmatched_case':'C002 valid alternative','paired_differences':[delta_correct,delta_replay]},indent=2))
