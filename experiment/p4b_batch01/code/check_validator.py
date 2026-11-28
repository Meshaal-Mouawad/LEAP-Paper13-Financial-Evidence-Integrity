#!/usr/bin/env python3
"""Targeted closed-contract checks; synthetic fixtures, no experiment inputs."""
from pathlib import Path
import copy, hashlib, json
import validate_ratings as v

ROOT = Path(__file__).resolve().parent
CASES = [{"case_id":"C001","source_tokens":[{"id":"S001","value":"9"},{"id":"S002","value":"5"},{"id":"S003","value":"0"},{"id":"S004","value":"-1"}],"arithmetic_tolerance":"0.000001"}]
BASE = {"case_id":"C001","decision":"REPAIR","correction":"4","evidence":["S001","S002"],"formula":["S001","S002","SUB"],"reason":"VALUE_ERROR"}
checks=[]
def check_reject(label, text, cases=CASES, code=None, **kwargs):
    try:v.validate_text(text,cases,**kwargs)
    except v.RatingValidationError as exc:
        if code is not None:assert exc.code==code,(label,exc.code,code)
        checks.append({"check":label,"passed":True,"rejection":exc.code})
    else:raise AssertionError(label)
def changed(**kwargs):
    row=copy.deepcopy(BASE);row.update(kwargs);return json.dumps([row])

r=v.validate_text(json.dumps([BASE]),CASES)
assert r['arithmetic'][0]['formula_value']=='4' and r['arithmetic'][0]['arithmetic_consistent']
checks.append({'check':'Source-bound SUB repair accepted and replayed','passed':True})
r=v.validate_text(changed(decision='KEEP',correction=None,evidence=['S001'],formula=['S001'],reason='SUPPORTED'),CASES)
assert r['arithmetic'][0]['formula_value']=='9'
checks.append({'check':'KEEP requires evidence and an executable extraction','passed':True})
r=v.validate_text(changed(decision='ABSTAIN',correction=None,evidence=[],formula=[],reason='INSUFFICIENT_EVIDENCE'),CASES)
assert r['arithmetic'][0]['formula_value'] is None
checks.append({'check':'ABSTAIN null/empty form accepted','passed':True})
r=v.validate_text(changed(correction='3',evidence=['S001'],formula=['S001','SQRT']),CASES)
assert r['arithmetic'][0]['formula_value']=='3' and r['arithmetic'][0]['arithmetic_consistent']
checks.append({'check':'SQRT source9 returns3','passed':True})
for field in ['name','status','declaration']:
 row=copy.deepcopy(BASE);row[field]='extra'
 check_reject('Reject additional '+field+' field',json.dumps([row]),code='FIELD_SET')
check_reject('Reject trailing prose',json.dumps([BASE])+'\nDone',code='INVALID_JSON')
check_reject('Reject fenced output','```json\n'+json.dumps([BASE])+'\n```',code='INVALID_JSON')
check_reject('Reject duplicate JSON key',json.dumps([BASE]).replace('"case_id": "C001"','"case_id": "C001", "case_id": "C001"'),code='DUPLICATE_KEY')
check_reject('Reject NaN literal',json.dumps([BASE]).replace('"correction": "4"','"correction": NaN'),code='NONFINITE_JSON')
check_reject('Reject Infinity literal',json.dumps([BASE]).replace('"correction": "4"','"correction": Infinity'),code='NONFINITE_JSON')
check_reject('Reject label in correction string',changed(correction='Rater A:4'),code='CORRECTION_FORMAT')
check_reject('Reject numeric rather than string correction',changed(correction=4),code='CORRECTION_FORMAT')
check_reject('Reject trailing newline in correction',changed(correction='4\n'),code='CORRECTION_FORMAT')
check_reject('Reject out-of-case evidence',changed(evidence=['S999']),code='EVIDENCE_SCOPE')
check_reject('Reject out-of-case formula source',changed(formula=['S999']),code='UNKNOWN_FORMULA_TOKEN')
check_reject('Reject missing formula citation',changed(evidence=['S001']),code='UNCITED_FORMULA_SOURCE')
check_reject('Reject empty KEEP evidence',changed(decision='KEEP',correction=None,evidence=[],formula=['S001']),code='EVIDENCE_REQUIRED')
check_reject('Reject empty KEEP formula',changed(decision='KEEP',correction=None,formula=[]),code='INVALID_FORMULA')
check_reject('Reject free numeric formula literal',changed(formula=['S001','100','MUL']),code='UNKNOWN_FORMULA_TOKEN')
check_reject('Reject constant-only formula',changed(formula=['K1']),code='SOURCE_REQUIRED')
check_reject('Reject underflow',changed(formula=['ADD']),code='RPN_UNDERFLOW')
check_reject('Reject extra stack value',changed(formula=['S001','S002']),code='RPN_STACK_REMAINDER')
check_reject('Reject zero division',changed(evidence=['S001','S003'],formula=['S001','S003','DIV']),code='DIVISION_BY_ZERO')
check_reject('Reject negative square root',changed(evidence=['S004'],formula=['S004','SQRT']),code='NEGATIVE_SQRT')
check_reject('Reject unsupported reason',changed(reason='Explanation'),code='REASON_ENUM')
check_reject('Reject ABSTAIN formula',changed(decision='ABSTAIN',correction=None,formula=['S001']),code='ABSTAIN_FORMULA')
check_reject('Reject missing assigned case','[]',code='INCOMPLETE_CASE_SET')
two=copy.deepcopy(CASES)+[{'case_id':'C002','source_tokens':[{'id':'T001','value':'2'}]}]
check_reject('Reject duplicate assigned-case row',json.dumps([BASE,BASE]),cases=two,code='DUPLICATE_CASE')
check_reject('Reject another case token',json.dumps([BASE,{'case_id':'C002','decision':'KEEP','correction':None,'evidence':['S001'],'formula':['S001'],'reason':'SUPPORTED'}]),cases=two,code='EVIDENCE_SCOPE')
badcases=copy.deepcopy(CASES);badcases[0]['source_tokens'][0]['value']='Infinity'
check_reject('Reject nonfinite source input',json.dumps([BASE]),cases=badcases,code='INVALID_NUMERIC_INPUT')
r=v.validate_text(changed(correction='4.0000009'),CASES)
assert r['arithmetic'][0]['arithmetic_consistent']
checks.append({'check':'Declared absolute tolerance applied','passed':True})
r=v.validate_text(changed(correction='5'),CASES)
assert r['valid_contract'] and r['arithmetic'][0]['arithmetic_consistent'] is False
checks.append({'check':'Arithmetic mismatch preserved as separate diagnostic by default','passed':True})
check_reject('Optional arithmetic enforcement rejects mismatch',changed(correction='5'),code='ARITHMETIC_MISMATCH',require_arithmetic=True)
record={'passed':True,'synthetic_fixture_checks':len(checks),'checks':checks,'experimental_cases_evaluated':0,'private_reference_inputs':0,'precision':v.PRECISION,'operators':sorted(v.OPERATORS),'constants':list(v.CONSTANTS),'validator_sha256':hashlib.sha256((ROOT/'validate_ratings.py').read_bytes()).hexdigest()}
(ROOT/'VALIDATOR_CHECK.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({k:record[k] for k in ['passed','synthetic_fixture_checks','experimental_cases_evaluated','private_reference_inputs','validator_sha256']},indent=2))
