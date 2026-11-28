from pathlib import Path
from decimal import Decimal, getcontext, ROUND_HALF_EVEN
import json,hashlib,datetime,re
getcontext().prec=60
D=Decimal
ROOT=Path('/workspace/scratch/9974bd31eb47')
INPUT=ROOT/'output/LEAP_Paper13_EM01_P4_v0.5_2026-11-26/data/financebench/financebench_questions.jsonl'
OUT=Path(__file__).resolve().parent
rows=sorted([json.loads(s) for s in INPUT.read_text().splitlines()],key=lambda x:x['financebench_id'])
byid={x['financebench_id'][-5:]:x for x in rows}
def ref(x):return {'operand':x}
def const(x):return {'constant':str(x)}
def op(name,*args):return {'op':name,'args':list(args)}
def R(x):return ref(x)
def C(x):return const(x)
def calc(t,vals):
 if 'operand' in t:return vals[t['operand']]
 if 'constant' in t:return D(t['constant'])
 a=[calc(x,vals) for x in t['args']];o=t['op']
 if o=='add':return sum(a,D(0))
 if o=='subtract':return a[0]-a[1]
 if o=='multiply':
  z=D(1)
  for n in a:z*=n
  return z
 if o=='divide':return a[0]/a[1]
 if o=='abs':return abs(a[0])
 if o=='sqrt':return a[0].sqrt()
 raise ValueError(o)
def ratio(a,b):return op('divide',R(a),R(b))
def average_ratios(a,b,c,d,e,f):return op('multiply',C(100),op('divide',op('add',ratio(a,b),ratio(c,d),ratio(e,f)),C(3)))
def binding(q,key,source,anchor,token,period,unit,scale='1'):
 e=q['evidence'][source];s=e['evidence_text'];i=s.index(anchor);j=s.index(token,i)
 if j-i>600:raise ValueError(('anchor too distant',q['financebench_id'],key,anchor,token,j-i))
 raw=token.replace(',','').replace('%','').strip();num=('-'+raw[1:-1]) if raw.startswith('(') and raw.endswith(')') else raw
 value=D(num)*D(scale)
 a=max(0,i);b=min(len(s),j+len(token)+120)
 return {'operand_id':key,'source_index':source,'doc_name':e['doc_name'],'page_index':e['evidence_page_num'],'row_or_text_anchor':anchor,'period':period,'source_unit':unit,'token':token,'token_char_start':j,'token_char_end':j+len(token),'context_char_start':a,'context_char_end':b,'context':s[a:b],'scale_multiplier':scale,'normalized_value':str(value)}
def B(key,source,anchor,token,period,unit,scale='1'):return (key,source,anchor,token,period,unit,scale)
S=[]
def add(id,unit,quantum,value,kind,formula,bindings,precision_basis='question or source precision'):
 q=byid[id];bs=[binding(q,*b) for b in bindings];v=calc(formula,{b['operand_id']:D(b['normalized_value']) for b in bs});rounded=v.quantize(D(quantum),rounding=ROUND_HALF_EVEN)
 assert rounded==D(value),(id,v,rounded,value)
 S.append({'financebench_id':q['financebench_id'],'company':q['company'],'document_id':q['doc_name'],'question':q['question'],'original_reference_answer':q['answer'],'original_reference_justification':q['justification'],'target_id':q['financebench_id']+'_t01','canonical_unit':unit,'reference_value':str(D(value)),'exact_computed_value':str(v),'rounding_quantum':quantum,'rounding_rule':'ROUND_HALF_EVEN','precision_basis':precision_basis,'proof_type':kind,'formula':formula,'bindings':bs,'source_hashes':[{'source_index':i,'doc_name':e['doc_name'],'page_index':e['evidence_page_num'],'evidence_text_sha256':hashlib.sha256(e['evidence_text'].encode()).hexdigest()} for i,e in enumerate(q['evidence'])],'source_reference_agreement':True,'author_review_completed':False})
add('00705','USD','1','400000000','arithmetic',op('subtract',R('new'),R('old')),[B('new',0,'entered into a new','4,200,000,000','2023-05-26','USD'),B('old',0,'terminated the','3,800,000,000','2022-05-27','USD')])
add('00882','USD','1','8400000000','arithmetic',op('add',R('d364'),R('y5')),[B('d364',0,'new $4,200,000,000 364 day','4,200,000,000','2023-05-26','USD'),B('y5',0,'new $4,200,000,000 five year','4,200,000,000','2023-05-26','USD')])
add('01476','percentage_points','1','1','arithmetic',op('subtract',R('new'),R('old')),[B('new',0,'core constant currency EPS','9','FY2023 guidance after Q1','percent'),B('old',0,'core constant currency EPS','8','FY2023 previous guidance','percent')])
add('01490','USD_billion','1','20','direct',R('gain'),[B('gain',0,'including a gain of approximately','20','2023 Q3 expected gain announced2023-08-30','USD_billion')],'source reports approximate whole billions')
add('01491','USD_billion','0.1','13.2','direct',R('cash'),[B('cash',0,'Company secured','13.2','as of2023-08-30','USD_billion')],'source reports one decimal billion')
add('01928','USD_million','1','2018','direct',R('ebitda'),[B('ebitda',0,'Adjusted EBITDA, EBIT, Net income and EPS','2,018','FY2023','USD_million')])
add('02608','percent','0.1','2.8','arithmetic',average_ratios('n17','r17','n16','r16','n15','r15'),[B('n17',0,'NetearningsattributabletoBestBuyCo.,Inc.shareholders','1,228','FY2017','USD_million'),B('n16',0,'NetearningsattributabletoBestBuyCo.,Inc.shareholders','897','FY2016','USD_million'),B('n15',0,'NetearningsattributabletoBestBuyCo.,Inc.shareholders','1,233','FY2015','USD_million'),B('r17',0,'Revenue','39,403','FY2017','USD_million'),B('r16',0,'Revenue','39,528','FY2016','USD_million'),B('r15',0,'Revenue','40,339','FY2015','USD_million')])
add('02981','percent','0.1','10.3','arithmetic',average_ratios('o21','r21','o20','r20','o19','r19'),[B('o21',0,'Operatingincome','2,112','FY2021','USD_million'),B('o20',0,'Operatingincome','509','FY2020','USD_million'),B('o19',0,'Operatingincome','1,306','FY2019','USD_million'),B('r21',0,'Netsales','14,082','FY2021','USD_million'),B('r20',0,'Netsales','11,303','FY2020','USD_million'),B('r19',0,'Netsales','11,503','FY2019','USD_million')])
add('02987','ratio','0.01','24.26','arithmetic',op('divide',R('rev'),op('divide',op('add',R('p19'),R('p18')),C(2))),[B('rev',1,'Total net revenues','6,489','FY2019','USD_million'),B('p19',0,'Property and equipment, net','253','FY2019','USD_million'),B('p18',0,'Property and equipment, net','282','FY2018','USD_million')])
add('03029','USD_million','1','1577','extraction_with_outflow_magnitude',op('abs',R('capex')),[B('capex',0,'Purchases of property, plant and equipment (PP&E)','(1,577)','FY2018','USD_million')])
add('03031','USD_million','1','5818','arithmetic',op('subtract',R('ca'),R('cl')),[B('ca',0,'Total current assets','19,815','FY2021','USD_million'),B('cl',0,'Total current liabilities','13,997','FY2021','USD_million')])
add('03069','percent','0.1','4.2','arithmetic',op('multiply',C(100),ratio('da','rev')),[B('da',1,'Depreciation and amortization','167','FY2015','USD_million'),B('rev',0,'Net revenue','3,991','FY2015','USD_million')],'published reference reports one decimal percent; source arithmetic agrees after that rounding')
add('03471','ratio','0.01','0.68','arithmetic',ratio('ca','cl'),[B('ca',0,'Total current assets','5,121.3','FY2020','USD_million'),B('cl',0,'Total current liabilities','7,491.5','FY2020','USD_million')])
add('03473','ratio','0.01','0.01','arithmetic',op('divide',R('n'),op('divide',op('add',R('a17'),R('a16')),C(2))),[B('n',0,'NET INCOME ATTRIBUTABLE TO SHAREOWNERS OF','1,248','FY2017','USD_million'),B('a17',1,'TOTAL ASSETS','87,896','FY2017','USD_million'),B('a16',1,'TOTAL ASSETS','87,270','FY2016','USD_million')])
add('03531','USD_million','1','16525','direct',R('ca'),[B('ca',0,'Total current assets','16,525','FY2019','USD_million')])
add('03620','USD_million','1','9068','arithmetic',op('add',R('oi'),R('da'),R('capex')),[B('oi',0,'Operating Profit','11,512','FY2022','USD_million'),B('da',1,'Depreciation and amortization','2,763','FY2022','USD_million'),B('capex',1,'Capital spending','(5,207)','FY2022','USD_million')])
add('03718','percent','0.1','0.4','arithmetic',op('multiply',C(100),op('subtract',op('sqrt',ratio('r22','r20')),C(1))),[B('r22',0,'Total net sales','65,984','FY2022','USD_million'),B('r20',0,'Total net sales','65,398','FY2020','USD_million')])
add('03838','percent','0.1','101.5','arithmetic',op('multiply',C(100),op('subtract',ratio('r20','r19'),C(1))),[B('r20',0,'Totalnetrevenue','9,497,578','FY2020','USD_thousand'),B('r19',0,'Totalnetrevenue','4,713,500','FY2019','USD_thousand')])
add('03849','percent','0.1','7.9','arithmetic',op('multiply',C(100),op('divide',op('add',op('divide',op('abs',R('c20')),R('r20')),op('divide',op('abs',R('c19')),R('r19')),op('divide',op('abs',R('c18')),R('r18'))),C(3))),[B('c20',1,'Capitalexpenditures,netofconstructionpayable','(270,579)','FY2020','USD_thousand'),B('c19',1,'Capitalexpenditures,netofconstructionpayable','(739,006)','FY2019','USD_thousand'),B('c18',1,'Capitalexpenditures,netofconstructionpayable','(1,486,843)','FY2018','USD_thousand'),B('r20',0,'Reimbursedcosts','5,162,082','FY2020','USD_thousand'),B('r19',0,'Reimbursedcosts','12,899,672','FY2019','USD_thousand'),B('r18',0,'Reimbursedcosts','11,763,096','FY2018','USD_thousand')])
add('03856','ratio','0.01','0.83','arithmetic',ratio('cfo','cl'),[B('cfo',1,'Net cash provided by operating activities','2,912,853','FY2017','USD_thousand'),B('cl',0,'Total current liabilities','3,527,457','FY2017','USD_thousand')])
add('04080','ratio','0.01','3.46','arithmetic',op('divide',R('cogs'),op('divide',op('add',R('i21'),R('i20')),C(2))),[B('cogs',0,'Cost of sales','24,576','FY2021','USD_million'),B('i21',1,'Inventories','6,854','FY2021','USD_million'),B('i20',1,'Inventories','7,367','FY2020','USD_million')])
avg=lambda a,b:op('divide',op('add',R(a),R(b)),C(2))
dio=op('divide',op('multiply',C(365),avg('i19','i18')),R('cogs'))
dso=op('divide',op('multiply',C(365),avg('ar19','ar18')),R('rev'))
dpo=op('divide',op('multiply',C(365),avg('ap19','ap18')),op('add',R('cogs'),op('subtract',R('i19'),R('i18'))))
add('04103','days','0.01','-3.70','arithmetic',op('subtract',op('add',dio,dso),dpo),[B('cogs',0,'Cost of sales','11,108.4','FY2019','USD_million'),B('rev',0,'Net sales','16,865.2','FY2019','USD_million'),B('i19',1,'Inventories','1,559.3','FY2019','USD_million'),B('i18',1,'Inventories','1,642.2','FY2018','USD_million'),B('ar19',1,'Receivables','1,679.7','FY2019','USD_million'),B('ar18',1,'Receivables','1,684.2','FY2018','USD_million'),B('ap19',1,'Accounts payable','2,854.1','FY2019','USD_million'),B('ap18',1,'Accounts payable','2,746.2','FY2018','USD_million')])
add('04209','USD_million','1','59268','direct',R('assets'),[B('assets',0,'TOTAL ASSETS','59,268','FY2021','USD_million')])
add('04254','USD_million','1','1832','arithmetic',op('add',R('oi'),R('da')),[B('oi',0,'Operating income','1,196','FY2021','USD_million'),B('da',1,'Depreciation and amortization','636','FY2021','USD_million')])
assert len(S)==24 and [x['financebench_id'] for x in S]==sorted(x['financebench_id'] for x in S)
# Full population register. Selection and exclusions use questions, evidence and references only.
selected={x['financebench_id'] for x in S}; cutoff=S[-1]['financebench_id']
special={
'00283':('SOURCE_REFERENCE_CONFLICT','Source states approximately700million total and90%incurred; implied remainder70million. Released77.78 uses700/9. Preserve unresolved; exclude current scoring.'),
'00540':('DEFINITION_CONDITIONAL','Question requests assessment of metric relevance and does not specify ending versus average inventory; source justification uses ending inventory. Defer a separately defined ratio target.'),
'00711':('DEFINITION_CONDITIONAL','Question requests metric relevance and does not explicitly define denominator. Reference uses average inventory. Defer a separately defined ratio target.'),
'01319':('ABSENCE_BASED_TARGET','Zero follows from absence of an explicitly named line item; this first batch requires affirmative numeric source operands. Preserve for separate absence/coverage evaluation.'),
'01328':('SOURCE_SCOPE_CONFLICT','Question asks costs directly outlined in income statements; supplied evidence is Note3 restructuring-and-impairment charges. Source-scope interpretation unresolved.'),
'01346':('CHANGE_UNIT_UNSPECIFIED','Question does not specify percentage-point versus relative percentage change; reference supplies two endpoint rates. Defer until canonical change measure fixed.'),
'01351':('CHANGE_UNIT_UNSPECIFIED','Question does not specify percentage-point versus relative percentage change; reference supplies two endpoint rates. Defer until canonical change measure fixed.'),
'01911':('FORMULA_REFERENCE_UNRESOLVED','Question requests Adjusted EBIT divided by interest; supplied table reports Adjusted EBITDAR and reference clamps negative result to zero without specified rule. Exclude until target definition resolved.'),
'01930':('BLANK_CELL_AND_DEFINITION','Comparable constant-currency growth total is blank in extracted table; mapping Real change and blank to zero requires an additional convention. Preserve unresolved.'),
'02024':('MULTIPLE_TARGETS','Reference specifies separate pension and health/life amounts; not a single-number target.'),
'02119':('SOURCE_ENTAILMENT_UNRESOLVED','Evidence states tangible book value per share66.56; hypothetical liquidation payout is not established by that figure alone.'),
'03282':('PRECISION_REVIEW','Source5,466,312USDthousand converts to5466.312USDmillion; released answer5466.00 rounds to whole millions despite no requested rounding. Original retained; defer precision rule.'),
'03882':('PRECISION_REVIEW','Source1,615.9USDmillion versus released1616.00. Original retained; defer precision rule.'),
'04171':('PRECISION_REVIEW','Source302,578USDthousand converts to302.578USDmillion versus released303.00. Original retained; defer precision rule.')}
register=[]
for q in rows:
 id=q['financebench_id'];short=id[-5:]
 if id in selected: disp,reason='SELECTED','Single numeric target with affirmative source-number bindings and independently replayed reference agreement; selected in ascendingIDorder before current24-target cap.'
 elif id>cutoff:disp,reason='DEFERRED_AFTER_BATCH_CAP','Outside this first24-target batch; no completed source-proof eligibility decision is claimed.'
 elif short in special:disp,reason=special[short]
 else:disp,reason='NON_NUMERIC_OR_COMPOUND_PRIMARY_QUESTION','Primary question requests Boolean judgment,category/entity,explanation,comparative profile or multiple conclusions; this first batch requires one numerical quantity as the requested primary answer.'
 register.append({'financebench_id':id,'company':q['company'],'doc_name':q['doc_name'],'question':q['question'],'question_type':q['question_type'],'disposition':disp,'reason':reason,'candidate_response_read':False,'candidate_label_read':False})
created=datetime.datetime.now(datetime.timezone.utc).isoformat()
header={'batch':'P4-B initial objective-target cohort','created_utc':created,'input_path':str(INPUT),'input_sha256':hashlib.sha256(INPUT.read_bytes()).hexdigest(),'population_questions':150,'selection_rule':'Ascending financebench_id; affirmative single numeric primary answer; source-bound direct extraction or declared arithmetic; source/reference agreement at frozen precision; retain exclusions; first24validatedtargets. No archived response text or labels accessed.','evidence_store':'PRIVATE_EVALUATION_ONLY','page_index_convention':'Original FinanceBench zero-based evidence_page_num retained','author_review_completed':False}
(OUT/'REFERENCE_TARGETS.json').write_text(json.dumps({**header,'targets':S},ensure_ascii=False,indent=2)+'\n')
counts={}
for x in register:counts[x['disposition']]=counts.get(x['disposition'],0)+1
(OUT/'ELIGIBILITY.json').write_text(json.dumps({**header,'disposition_counts':counts,'selected_ids':sorted(selected),'rows':register},ensure_ascii=False,indent=2)+'\n')
# Every binding is mechanically checked against source bytes; Decimal proof retained separately.
checks=[]
for t in S:
 q=byid[t['financebench_id'][-5:]]
 for b in t['bindings']:
  text=q['evidence'][b['source_index']]['evidence_text']
  assert text[b['token_char_start']:b['token_char_end']]==b['token']
  assert text[b['context_char_start']:b['context_char_end']]==b['context']
 checks.append({'financebench_id':t['financebench_id'],'bindings_checked':len(t['bindings']),'computed_value':t['exact_computed_value'],'rounded_value':t['reference_value'],'source_reference_agreement':True})
(OUT/'REFERENCE_REPLAY_RECEIPT.json').write_text(json.dumps({'created_utc':created,'targets':len(S),'bindings':sum(len(x['bindings']) for x in S),'checks':checks,'candidate_outputs_accessed':0,'author_review_completed':False},indent=2)+'\n')
lines=['# P4-B reference preparation','',f'Prepared{created}. Existing FinanceBench questions/evidence/private reference fields only. No archived candidate responses or candidate labels were opened.','', '## Selection','', 'The first24affirmatively source-grounded single-number targets were selected by ascending questionID. Every150question remains in ELIGIBILITY.json. Questions after the batch cap are deferred, not declared eligible or ineligible. Source/reference conflicts and precision differences remain explicit.','', '## Targets','', '| QuestionID | Unit | Reference | Proof |','|---|---|---:|---|']
for t in S:lines.append(f"| {t['financebench_id']} | {t['canonical_unit']} | {t['reference_value']} | {t['proof_type']} |")
lines+=['','## Source and precision decisions','', 'SOURCE_REFERENCE_CONFLICT:00283 preserves the700million/90%source versus77.78reference disagreement. 01328has a statement-versus-note scope mismatch. 01911lacks the specified numerator and a declared zero clamp. 01930has a blank extracted target cell. 02119does not establish a liquidation payout from tangible book value.','', 'PRECISION_REVIEW:03282,03882and04171have rounded original answers that differ from source-converted amounts. They are excluded from this initial scored cohort until a precision convention is explicitly settled. Their original answers are unchanged.','', 'All selected targets preserve source-index,page-index,exact token offsets,context offsets,period,source unit and scale. Formula trees use only operand references,decimal constants and add/subtract/multiply/divide/abs/sqrt. Decimal precision60and half-even rounding are recorded. Requested one/two-decimal outputs follow the question; source-extracted amounts follow displayed precision. For03069the reference itself supplies the one-decimal-percent convention,recorded explicitly before candidate access.','', '## Review and reuse','', 'All24formulas replay and all source-number offsets match. This is source/reference preparation,not completed author review. The source interpretation and selected precision rules remain available for documented author review. These private reference bindings must not be used to construct conditionC links; the mapper must read permitted question/candidate/source inputs independently.','', 'No new performance result is produced by this preparation. Root should independently replay the formulas and validate the intended source columns before scoring rater responses.']
(OUT/'REFERENCE_PREPARATION.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'selected':len(S),'bindings':sum(len(x['bindings']) for x in S),'counts':counts,'selected_ids':sorted(selected)},indent=2))
