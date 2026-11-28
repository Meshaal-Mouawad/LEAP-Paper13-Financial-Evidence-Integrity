#!/usr/bin/env python3
"""Execute the frozen descriptive scoring, after strict raw-response validation."""
from pathlib import Path
from decimal import Decimal,ROUND_HALF_EVEN
import json,csv,hashlib,datetime,collections
import validate_ratings as contract
B=Path(__file__).resolve().parents[1]
def read(rel):return json.loads((B/rel).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rounded(value,q):return Decimal(value).quantize(Decimal(q),rounding=ROUND_HALF_EVEN)
def write_csv(path,rows):
 with path.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
 started=datetime.datetime.now(datetime.timezone.utc).isoformat()
 freeze=read('provenance/PRE_RUN_FREEZE.json')
 for x in freeze['files']:assert sha(B/x['path'])==x['sha256'],x['path']
 cases=read('packets/CALCULATOR_CASES.json');common={c['case_id']:c for c in read('packets/COMMON_CASES.json')}
 allocation={(x['rater_label'],x['case_id']):x['condition'] for x in read('provenance/ALLOCATION.json')}
 initial={x['case_id']:x for x in read('private_reference/INITIAL_TARGETS.json')['rows']}
 required={x['case_id']:{p['source_token'] for p in x['operand_token_map']} for x in read('private_reference/ROOT_REFERENCE_CHECK.json')['cases']}
 cohort={x['case_id']:x for x in read('provenance/COHORT_FREEZE.json')['cases']}
 refs={x['financebench_id']:x for x in read('private_reference/REFERENCE_TARGETS.json')['targets']}
 scored=[];validation=[]
 for letter in 'ABC':
  label=f'Rater {letter}';path=B/f'raw_ratings/Rater_{letter}.json';raw=path.read_text()
  v=contract.validate_text(raw,cases);assert v['valid_contract']
  arithmetic={x['case_id']:x for x in v['arithmetic']}
  validation.append({'rater_label':label,'path':str(path.relative_to(B)),'sha256':sha(path),'complete_contract':True,'rows':v['case_count'],'extra_fields':0,'surrounding_text':False,'format_retry':False})
  for row in v['rows']:
   cid=row['case_id'];i=initial[cid];q=i['rounding_quantum'];expected=rounded(i['reference_value'],q)
   decision=row['decision'];fv=arithmetic[cid]['formula_value'];fr=None if fv is None else rounded(fv,q)
   if decision=='KEEP':final_value=i['normalized_values'][0] if i['normalized_values'] else None
   elif decision=='REPAIR':final_value=row['correction']
   else:final_value=None
   correct=final_value is not None and rounded(final_value,q)==expected
   replay=bool(correct and fr==expected)
   used=set(row['formula']) & {t['id'] for t in common[cid]['source_tokens']}
   source_map={t['id']:t for t in common[cid]['source_tokens']}
   for token in used:
    s=source_map[token];source=next(x for x in common[cid]['sources'] if x['source_id']==s['source_id'])
    assert source['text'][s['start']:s['end']]==s['raw']
   ref=refs[cohort[cid]['question_id']]
   scored.append({'rater_label':label,'case_id':cid,'question_id':cohort[cid]['question_id'],'document_id':ref['document_id'],'configuration_file':cohort[cid]['configuration_file'],'condition':allocation[(label,cid)],'initial_target_class':i['initial_target_class'],'original_whole_answer_label':i['original_whole_answer_label'],'decision':decision,'reason':row['reason'],'correction':row['correction'],'final_value':final_value,'formula_value':fv,'reference_value':i['reference_value'],'rounding_quantum':q,'correct_final_target':int(bool(correct)),'replay_consistent_final_target':int(replay),'initial_wrong_repaired':int(i['initial_target_class']=='INCORRECT' and decision=='REPAIR' and replay),'initial_missing_recovered':int(i['initial_target_class']=='MISSING' and decision=='REPAIR' and replay),'initial_correct_preserved':int(i['initial_target_class']=='CORRECT' and correct),'wrong_target_kept':int(i['initial_target_class']=='INCORRECT' and decision=='KEEP'),'missing_target_kept':int(i['initial_target_class']=='MISSING' and decision=='KEEP'),'abstained':int(decision=='ABSTAIN'),'formula_source_tokens':len(used),'required_reference_spans_covered':len(required[cid]&used),'required_reference_spans_total':len(required[cid]),'all_required_reference_spans_covered':int(required[cid].issubset(used)),'evidence':json.dumps(row['evidence']),'formula':json.dumps(row['formula'])})
 assert len(scored)==72
 counts=[]
 for condition in ['plain','citations','links']:
  rows=[x for x in scored if x['condition']==condition];assert len(rows)==24
  counts.append({'condition':condition,'cases':24,'correct_final_targets':sum(x['correct_final_target'] for x in rows),'replay_consistent_final_targets':sum(x['replay_consistent_final_target'] for x in rows),'wrong_target_repairs':sum(x['initial_wrong_repaired'] for x in rows),'wrong_target_denominator':3,'missing_target_recoveries':sum(x['initial_missing_recovered'] for x in rows),'missing_target_denominator':9,'correct_target_preservations':sum(x['initial_correct_preserved'] for x in rows),'correct_target_denominator':12,'false_acceptances':sum(x['wrong_target_kept'] for x in rows),'missing_targets_kept':sum(x['missing_target_kept'] for x in rows),'abstentions':sum(x['abstained'] for x in rows),'all_reference_spans_covered':sum(x['all_required_reference_spans_covered'] for x in rows)})
 paired=[]
 for cid in sorted(initial):
  rs={x['condition']:x for x in scored if x['case_id']==cid};assert len(rs)==3
  row={'case_id':cid,'question_id':cohort[cid]['question_id'],'document_id':rs['plain']['document_id'],'initial_target_class':initial[cid]['initial_target_class']}
  for c in ['plain','citations','links']:
   row[c+'_correct']=rs[c]['correct_final_target'];row[c+'_replay']=rs[c]['replay_consistent_final_target'];row[c+'_decision']=rs[c]['decision']
  row['links_minus_citations_correct']=row['links_correct']-row['citations_correct'];row['links_minus_citations_replay']=row['links_replay']-row['citations_replay'];paired.append(row)
 per_rater=[]
 for label in ['Rater A','Rater B','Rater C']:
  for c in ['plain','citations','links']:
   rows=[x for x in scored if x['rater_label']==label and x['condition']==c];assert len(rows)==8
   per_rater.append({'rater_label':label,'condition':c,'cases':8,'correct_final_targets':sum(x['correct_final_target'] for x in rows),'replay_consistent_final_targets':sum(x['replay_consistent_final_target'] for x in rows)})
 summary={'batch':'P4-B01','questions':24,'raters':3,'judgments':72,'source_documents':len(set(x['document_id'] for x in scored)),'original_numeric_target_classes':dict(collections.Counter(x['initial_target_class'] for x in initial.values())),'original_whole_answer_labels':dict(collections.Counter(x['original_whole_answer_label'] for x in initial.values())),'condition_counts':counts,'rater_condition_counts':per_rater,'primary_paired_difference':{'links_minus_citations_correct_count':sum(x['links_minus_citations_correct'] for x in paired),'links_minus_citations_replay_count':sum(x['links_minus_citations_replay'] for x in paired),'paired_cases':24},'first_pass_contract_rows':sum(x['rows'] for x in validation),'extra_fields_admitted':0,'format_retries':0,'new_experimental_rater_sessions':3,'author_review_completed':False,'inference_population':'fixed24-question,three-session workflow; descriptive counts only'}
 (B/'results').mkdir(exist_ok=True)
 write_csv(B/'results/ratings_scored.csv',scored);write_csv(B/'results/condition_counts.csv',counts);write_csv(B/'results/paired_case_outcomes.csv',paired);write_csv(B/'results/rater_condition_counts.csv',per_rater)
 (B/'results/RESULTS.json').write_text(json.dumps(summary,indent=2)+'\n');(B/'results/CONTRACT_RECEIPT.json').write_text(json.dumps(validation,indent=2)+'\n')
 outputs=[p for p in sorted((B/'results').iterdir()) if p.is_file() and p.name!='EXECUTION_RECEIPT.json']
 receipt={'started_utc':started,'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'analysis_code_sha256':sha(Path(__file__)),'protocol_sha256':sha(B/'PROTOCOL.md'),'pre_run_freeze_sha256':sha(B/'provenance/PRE_RUN_FREEZE.json'),'frozen_inputs_unchanged':True,'raw_responses':validation,'outputs':[{'path':str(p.relative_to(B)),'sha256':sha(p)} for p in outputs]}
 (B/'results/EXECUTION_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
 print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
