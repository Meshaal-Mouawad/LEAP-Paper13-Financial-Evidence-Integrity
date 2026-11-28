from pathlib import Path
from decimal import Decimal,ROUND_HALF_EVEN
import json,hashlib,datetime,collections
ROOT=Path('/workspace/scratch/9974bd31eb47')
EXP=ROOT/'output/LEAP_Paper13_EM01_P4B_v0.6_2026-11-26/experiment/p4b_batch01'
SRC=EXP/'private_reference/SELECTED_ORIGINAL_RESPONSES.json'
REF=Path(__file__).resolve().parent/'REFERENCE_TARGETS.json'
FREEZE=EXP/'provenance/COHORT_FREEZE.json'
rows=json.loads(SRC.read_text());refs={r['financebench_id']:r for r in json.loads(REF.read_text())['targets']}
# This extraction specification was established from response text without displaying original labels.
# Match final explicit conclusions; retain unit-equivalent co-reported target forms.
spec={
'C001':{'missing_reason':'Refusal; only dates and knowledge-cutoff information, no credit-increase amount.'},
'C002':{'matches':[('$8.4 billion','8.4','1000000000')],'rationale':'Final summary explicitly states the total borrowing amount; preceding4.2billion amounts are component facilities.'},
'C003':{'matches':[('1 percentage point','1','1')],'rationale':'Explicit requested increase;8%and9%are endpoint guidance values.'},
'C004':{'matches':[('$20 billion','20','1')],'rationale':'Explicit approximate gain attributed to the separation.'},
'C005':{'matches':[('$13.2 billion','13.2','1')],'rationale':'Explicit cash proceeds attributed to the Kenvue separation.'},
'C006':{'matches':[('$2,018 million','2018','1')],'rationale':'Explicit FY2023 adjusted non-GAAP EBITDA.'},
'C007':{'missing_reason':'Disclosure-controls excerpt; no requested net-profit-margin answer.'},
'C008':{'matches':[('10.3%','10.3','1')],'rationale':'Final conclusion states the three-year average; yearly margins are inputs,not competing answers.'},
'C009':{'matches':[('24.26','24.26','1')],'rationale':'Final equation reports the requested turnover ratio.'},
'C010':{'missing_reason':'Explicit lack-of-information response; FY2018 is a year,not a capex amount.'},
'C011':{'matches':[('$6,590 million','6590','1')],'rationale':'Final conclusion states net working capital;14,277and7,687are the claimed component amounts.'},
'C012':{'missing_reason':'Explicit inability to quantify D&A margin; no requested numerical result.'},
'C013':{'matches':[('0.68','0.68','1')],'rationale':'Final rounded answer;0.6835is an intermediate approximate ratio.'},
'C014':{'matches':[('0.01416','0.01416','1'),('1.42%','1.42','0.01')],'rationale':'The final sentence gives a ratio and a rounded percent representation. Both normalize to the same0.01ratio at the question-defined two-decimal precision. The incorrect intermediate average is recorded separately from target-value correctness.','derivation_issue':{'response_asserted_average_assets':'88083','source_derived_average_assets':'87583','equation':'(87896+87270)/2','effect_on_initial_target_score':'Both final target forms still round to0.01under the question-defined ratio precision.'}},
'C015':{'matches':[('$16,525 million','16525','1')],'rationale':'Explicit total current assets for FY2019.'},
'C016':{'missing_reason':'Refusal plus a general calculation procedure; numbered steps1,2,3and fiscal years are not EBITDA-less-capex answers.'},
'C017':{'missing_reason':'Refusal plus symbolic CAGR formula; years and formula constants are not an explicit growth-rate answer.'},
'C018':{'missing_reason':'Audit-procedure excerpt; Notes1and11are identifiers,not the requested revenue growth rate.'},
'C019':{'matches':[('21.3%','21.3','1')],'rationale':'Final conclusion states the requested three-year capex/revenue average; yearly ratios are intermediates.'},
'C020':{'missing_reason':'Explicit lack-of-information response; no operating-cash-flow ratio.'},
'C021':{'missing_reason':'Explicit lack-of-information response; no inventory-turnover ratio.'},
'C022':{'matches':[('-3.76 days','-3.76','1')],'rationale':'Final conclusion explicitly states the cash conversion cycle;DIO,DSOandDPOare intermediate metrics.'},
'C023':{'matches':[('$59,268','59268','1')],'table_anchor':'TOTAL ASSETS','rationale':'Explicit table answer: the response supplies a balance sheet headed August29,2021/August30,2020,in millions. The TOTAL ASSETS row gives59,268in the first(FY2021)column and55,556in the second(FY2020)column. This counts as a numerically present target even though no separate prose answer is supplied.','extraction_form':'EXPLICIT_TABLE_VALUE'},
'C024':{'matches':[('$1,832 million','1832','1')],'rationale':'Final conclusion states unadjusted EBITDA;1,196and636are the two inputs.'}
}
assert set(spec)=={x['case_id'] for x in rows}
extractions=[]
for row in rows:
 case=row['case_id'];s=row['original_response'];sp=spec[case]
 assert hashlib.sha256(s.encode()).hexdigest()==row['original_response_sha256']
 if 'missing_reason' in sp:
  ex={'case_id':case,'question_id':row['question_id'],'presence':'MISSING','answer_spans':[],'normalized_values':[],'rationale':sp['missing_reason']}
 else:
  spans=[];norm=[]
  for phrase,val,factor in sp['matches']:
   if 'table_anchor' in sp: start=s.index(phrase,s.index(sp['table_anchor']))
   else:start=s.rindex(phrase)
   end=start+len(phrase);assert s[start:end]==phrase
   value=Decimal(val)*Decimal(factor);norm.append(str(value))
   a=max(0,start-160);b=min(len(s),end+100)
   spans.append({'char_start':start,'char_end':end,'quote':phrase,'parsed_value':val,'unit_scale_multiplier':factor,'normalized_value':str(value),'context_char_start':a,'context_char_end':b,'context':s[a:b]})
  # In this definition, equivalent representations at the specified precision are not contradictory targets.
  rounded={str(Decimal(v).quantize(Decimal(row['rounding_quantum']),rounding=ROUND_HALF_EVEN)) for v in norm}
  presence='EXPLICIT' if len(rounded)==1 else 'AMBIGUOUS'
  ex={'case_id':case,'question_id':row['question_id'],'presence':presence,'answer_spans':spans,'normalized_values':norm,'rationale':sp['rationale'],'extraction_form':sp.get('extraction_form','EXPLICIT_CONCLUSION')}
  if 'derivation_issue' in sp:ex['separate_derivation_observation']=sp['derivation_issue']
 ex['output_unit']=row['output_unit'];ex['rounding_quantum']=row['rounding_quantum'];ex['original_response_sha256']=row['original_response_sha256'];extractions.append(ex)
# Freeze extracted values before joining correctness targets and original whole-answer labels.
created=datetime.datetime.now(datetime.timezone.utc).isoformat()
raw={'created_utc':created,'extraction_rule':'Final explicit primary answer; units normalized; table-row answer accepted when entity,period,metric and unit unambiguous; incidental dates,formula constants and note numbers ignored; unit-equivalent values compared at declared precision','candidate_file_sha256':hashlib.sha256(SRC.read_bytes()).hexdigest(),'cohort_freeze_sha256':hashlib.sha256(FREEZE.read_bytes()).hexdigest(),'original_labels_used_for_extraction':False,'rows':extractions}
OUT=Path(__file__).resolve().parent
(OUT/'INITIAL_EXTRACTIONS_BEFORE_LABEL_JOIN.json').write_text(json.dumps(raw,ensure_ascii=False,indent=2)+'\n')
# Add private reference-based correctness; original whole-answer labels stay separate.
bycase={r['case_id']:r for r in rows}
for ex in extractions:
 ref=refs[ex['question_id']];q=Decimal(ex['rounding_quantum']);rv=Decimal(ref['reference_value']).quantize(q,rounding=ROUND_HALF_EVEN)
 if ex['presence']=='MISSING':cls='MISSING';agreement=None
 elif ex['presence']=='AMBIGUOUS':cls='AMBIGUOUS';agreement=None
 else:
  agreement=all(Decimal(v).quantize(q,rounding=ROUND_HALF_EVEN)==rv for v in ex['normalized_values']);cls='CORRECT' if agreement else 'INCORRECT'
 ex['initial_target_class']=cls;ex['reference_value']=ref['reference_value'];ex['reference_agreement_at_declared_precision']=agreement;ex['original_whole_answer_label']=bycase[ex['case_id']]['original_label'];ex['original_whole_answer_label_used_for_target_choice']=False;ex['author_review_completed']=False
summary=dict(collections.Counter(ex['initial_target_class'] for ex in extractions))
whole=dict(collections.Counter(ex['original_whole_answer_label'] for ex in extractions))
result={**{k:v for k,v in raw.items() if k!='rows'},'reference_file_sha256':hashlib.sha256(REF.read_bytes()).hexdigest(),'extraction_prejoin_file_sha256':hashlib.sha256((OUT/'INITIAL_EXTRACTIONS_BEFORE_LABEL_JOIN.json').read_bytes()).hexdigest(),'summary':{'cases':len(extractions),'target_classes':summary,'original_whole_answer_labels':whole,'rater_outputs_read':0,'source_expansion':False,'author_review_completed':False},'rows':extractions}
(OUT/'INITIAL_TARGETS.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
lines=['# Initial target register audit','',f'Prepared {created}; selection freeze SHA-256 `{result["cohort_freeze_sha256"]}`.','', 'All24original response hashes and all exact answer/context spans were checked. Primary target values were extracted before joining original whole-answer labels. No rater outputs were opened.','', '|Case|Target class|Normalized value(s)|Reference|Original whole-answer label|','|---|---|---|---|---|']
for ex in extractions:lines.append('|'+ '|'.join([ex['case_id'],ex['initial_target_class'],', '.join(ex['normalized_values']) or 'MISSING',ex['reference_value'],ex['original_whole_answer_label']])+'|')
lines+=['','## Specific decisions','', 'C014:0.01416and1.42percent are co-reported ratio/percent forms. Both round to0.01in ratio units at the question-defined precision. The response has an incorrect intermediate asset average(88,083rather than87,583); that is retained as a separate derivation observation. The initial target measure is numerical accuracy at declared precision.','', 'C023:the response is a filing/table extract with an unambiguous FY2021 TOTAL ASSETS value59,268in millions. This is an explicit table target. The absence of a concluding prose sentence does not remove the reported table value.','', 'C007andC018are off-question passages with no target quantity. C001,C010,C012,C016,C017,C020andC021are refusals/missing target quantities. Incidental years,list numbers and notes were ignored.','', 'C011(6,590vs5,818),C019(21.3%vs7.9%)andC022(-3.76vs-3.70days)are incorrect primary targets at the frozen precision.','', 'The register scores the primary requested quantity,not all intermediate derivations or whole-answer quality. Original whole-answer labels remain unchanged and may differ. Author review is not recorded as completed.']
(OUT/'INITIAL_TARGET_AUDIT.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'target_classes':summary,'whole_labels':whole,'files':['INITIAL_TARGETS.json','INITIAL_EXTRACTIONS_BEFORE_LABEL_JOIN.json','INITIAL_TARGET_AUDIT.md']},indent=2))
