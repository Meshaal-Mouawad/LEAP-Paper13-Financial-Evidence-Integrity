#!/usr/bin/env python3
"""Verify the saved batch and the concrete parser/provenance contracts."""
from pathlib import Path
import argparse, csv, datetime, hashlib, importlib.util, json

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);a=p.parse_args();r=a.root
    spec=importlib.util.spec_from_file_location('batch',r/'code/run_batch.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    checks=[]
    for text in ['add(__import__(os), 1)','add(#0, 1)','divide(1, 0)','unsafe(1, 2)','add(1, 2) trailing']:
        try:m.execute(text,[])
        except Exception:checks.append({'check':'Reject '+text,'status':'PASS'})
        else:raise AssertionError(text)
    assert m.normalized(m.execute('subtract(857679, 760000), divide(#0, 760000)',[])[0])=='0.12852'
    assert m.normalized(m.execute('divide(57, 320)',[])[0])=='0.17812'
    checks.append({'check':'Exact-decimal tie handling reproduces both documented boundary cases','status':'PASS'})
    result=json.loads((r/'results/RESULTS.json').read_text());rows=list(csv.DictReader((r/'results/controlled_challenge.csv').open()))
    assert len(rows)==160 and len(set(x['dataset_id'] for x in rows))==20
    assert result['replay']['all']['records']==2030 and result['replay']['all']['upstream_reference_agreement']==2030
    assert sum(int(x['expected_record_valid']) for x in rows)==41
    checks.append({'check':'Full2030-record audit and all160 challenge candidates retained','status':'PASS'})
    assert all(x['reference_answer_plus_arithmetic_and_source_bindings']==x['expected_record_valid'] for x in rows)
    checks.append({'check':'All corrected challenge labels agree with source-bound contract, including equivalent-program controls','status':'PASS'})
    cases=json.loads((r/'results/controlled_cases.json').read_text());sources=json.loads((r/'results/controlled_sources.json').read_text());lookup={x['case_id']:x for x in rows}
    for x in cases:
        c=x['candidate'];assert not any(k in c for k in ['construction','expected_record_valid','reference_answer'])
        verdict=m.candidate_verdict(c,sources[c['dataset_id']],x['reference_answer'])
        assert all(str(v)==lookup[x['case_id']][k] for k,v in verdict.items())
    checks.append({'check':'Checker inputs exclude fault labels; persisted candidates reproduce persisted decisions','status':'PASS'})
    initial=list(csv.DictReader((r/'history/initial_execution/controlled_challenge.csv').open()));before={x['case_id']:x for x in initial}
    for row in rows:
        old=before[row['case_id'].replace('valid_equivalent_operator_change','wrong_derivation')]
        for key in ['reference_answer_agreement','reference_answer_plus_arithmetic_replay','reference_answer_plus_arithmetic_and_source_bindings']:assert old[key]==row[key]
    checks.append({'check':'A01 changes one construction label; no checker decision or candidate count changed','status':'PASS'})
    record={'status':'PASS','date_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'checks':checks,'new_model_calls':0,'new_human_participants':0,'author_review':'pending','code_sha256':hashlib.sha256((r/'code/run_batch.py').read_bytes()).hexdigest()}
    (r/'VALIDATION_RECEIPT.json').write_text(json.dumps(record,indent=2)+'\n');print('PASS:',len(checks),'checks')

if __name__=='__main__':main()
