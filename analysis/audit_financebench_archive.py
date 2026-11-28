#!/usr/bin/env python3
"""Audit released FinanceBench records; preserve original model outputs and labels."""
from pathlib import Path
from collections import Counter
import csv, datetime, hashlib, json

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/financebench'
OUT=ROOT/'analysis/financebench_archive'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read_jsonl(p):return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
def write_json(p,value):p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')

def main():
    OUT.mkdir(exist_ok=True)
    started=datetime.datetime.now(datetime.timezone.utc).isoformat()
    source=DATA/'financebench_questions.jsonl'
    questions=read_jsonl(source)
    by_id={x['financebench_id']:x for x in questions}
    if len(questions)!=len(by_id):raise ValueError('Repeated question IDs')
    manifest=json.loads((DATA/'FINANCEBENCH_RESULT_DOWNLOAD_MANIFEST.json').read_text())
    rows=[]; counts=Counter(); discrepancies=[]; hashes=[{'path':str(source.relative_to(ROOT)),'sha256':sha(source)}]
    item_rows=[]
    for rec in manifest['files']:
        p=DATA/'results'/rec['name']
        if sha(p)!=rec['sha256']:raise ValueError('Source identity mismatch: '+p.name)
        hashes.append({'path':str(p.relative_to(ROOT)),'sha256':sha(p)})
        data=read_jsonl(p); ids=[x.get('financebench_id') for x in data]; labels=Counter(str(x.get('label','MISSING')) for x in data)
        ids_count=Counter(ids)
        issues={'missing_question_ids':sorted(set(by_id)-set(ids)), 'unknown_question_ids':sorted(set(ids)-set(by_id)), 'duplicate_question_ids':sorted(k for k,v in ids_count.items() if v>1)}
        if any(issues.values()):discrepancies.append({'file':p.name,**issues})
        for i,x in enumerate(data):
            missing=[k for k in ['question','model_answer','label','model_name','eval_mode','temp','gold_answer'] if k not in x]
            if missing:discrepancies.append({'file':p.name,'line':i+1,'missing_fields':missing})
            q=by_id.get(x.get('financebench_id'),{})
            if q and x.get('question')!=q['question']:discrepancies.append({'file':p.name,'id':x['financebench_id'],'issue':'Question wording differs from question bank'})
            item_rows.append({'configuration_file':p.name,'financebench_id':x.get('financebench_id'),'model_name':x.get('model_name'),'eval_mode':x.get('eval_mode'),'temperature':x.get('temp'),'original_label':x.get('label'),'doc_name':q.get('doc_name'),'company':q.get('company'),'question_type':q.get('question_type'),'answer_empty':not bool(str(x.get('model_answer','')).strip())})
        counts.update(labels)
        rows.append({'configuration_file':p.name,'n':len(data),'unique_questions':len(set(ids)),'labels':dict(labels),'model_names':sorted(set(str(x.get('model_name')) for x in data)),'eval_modes':sorted(set(str(x.get('eval_mode')) for x in data)),'temperatures':sorted(set(str(x.get('temp')) for x in data))})
    label_names=sorted(counts)
    with (OUT/'configuration_counts.csv').open('w',newline='') as f:
        fields=['configuration_file','n','unique_questions']+label_names
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for x in rows:w.writerow({**{k:x[k] for k in fields[:3]},**{k:x['labels'].get(k,0) for k in label_names}})
    with (OUT/'archived_response_index.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(item_rows[0]));w.writeheader();w.writerows(item_rows)
    summary={'batch':'P4-FB-01','evidence_type':'REUSED_PUBLISHED_MODEL_OUTPUTS_AND_ORIGINAL_ANNOTATIONS','new_model_calls':0,'new_human_participants':0,'new_response_ratings':0,'repository_commit':manifest['commit'],'question_count':len(questions),'companies':len(set(x['company'] for x in questions)),'documents':len(set(x['doc_name'] for x in questions)),'question_types':dict(Counter(x['question_type'] for x in questions)),'configurations':len(rows),'archived_responses':len(item_rows),'original_label_counts':dict(counts),'configuration_counts':rows,'discrepancies':discrepancies,'all_configurations_cover_all_questions':not any('missing_question_ids' in x for x in discrepancies),'annotation_provenance':'FinanceBench paper §4.1: one researcher initially labeled each response; complex cases discussed and samples spot-checked. Labels reused unchanged.','interpretation':'Input availability and historical benchmark description; not a LEAP effect and not2400 independent people.'}
    write_json(OUT/'summary.json',summary)
    write_json(OUT/'discrepancies.json',discrepancies)
    write_json(OUT/'EXECUTION_RECEIPT.json',{'batch':'P4-FB-01','started_utc':started,'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'script':str(Path(__file__).relative_to(ROOT)),'script_sha256':sha(Path(__file__)),'protocol_sha256':sha(ROOT/'analysis/FINANCEBENCH_ARCHIVE_PROTOCOL.md'),'inputs':hashes,'outputs':[{'path':str(p.relative_to(ROOT)),'sha256':sha(p)} for p in sorted(OUT.iterdir()) if p.name!='EXECUTION_RECEIPT.json'],'status':'COMPLETE_WITH_DISCLOSED_DISCREPANCIES' if discrepancies else 'PASS','archived_label_changes':0})
    print(json.dumps({k:summary[k] for k in ['question_count','companies','documents','configurations','archived_responses','original_label_counts','discrepancies']},indent=2))

if __name__=='__main__':main()
