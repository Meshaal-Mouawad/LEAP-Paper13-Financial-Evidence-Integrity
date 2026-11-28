from pathlib import Path
import json,csv,hashlib,collections
root=Path(__file__).resolve().parents[2]; exp=root/'experiment'; out=Path(__file__).resolve().parent
read=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
hashes=read(out/'INPUT_HASHES.json')
assert all(sha(exp/p)==h for p,h in hashes.items())
ratings=list(csv.DictReader((exp/'p4b_batch02b/results/scored_rows.csv').open()))
def index(rows):
 d={x['case_id']:x for x in rows}; assert len(d)==len(rows); return d
rat=index([x for x in ratings if x['condition']=='corrupted_links'])
pan=index([x for x in read(exp/'p4b_batch03_component/scored_rows.json') if x['variant']=='corrupted'])
gate=index([x for x in read(exp/'p4b_batch03b/amended/proposal_verdicts.json') if x['variant']=='corrupted'])
fit=index([x for x in read(exp/'p4b_batch03b/amended/scored_outputs.json') if x['policy']=='typed_refit_corrupted'])
assert len(rat)==24 and rat.keys()==pan.keys()==gate.keys()==fit.keys()
rows=[]
for k in sorted(rat):
 a,b,c,d=rat[k],pan[k],gate[k],fit[k]
 assert a['fault_class']==b['fault_class']==c['fault']
 assert a['document_id']==b['document_id']
 assert a['initial_target_class']==d['initial_class']
 assert c['refit_value']==d['fit']
 rows.append(dict(case_id=k,document_id=a['document_id'],fault=a['fault_class'],rater_replay=int(a['replay']),numeric_panel_accept=b['numeric_replay_accept'],symbolic_panel_accept=b['symbolic_replay_accept'],typed_reference_accept=b['typed_reference_accept'],source_derived_verdict=c['verdict'],source_derived_final='CORRECT' if d['correct'] else ('WITHHELD' if d['final'] is None else 'INCORRECT'),fit_error=d['fit_error']))
counts=collections.Counter((x['source_derived_verdict'],x['source_derived_final']) for x in rows)
result={'cases':len(rows),'new_ratings':0,'rater_replay_consistent':sum(x['rater_replay'] for x in rows),'numerical_panel_pass_and_rater_recovery':sum(x['numeric_panel_accept'] and x['rater_replay'] for x in rows),'symbolic_panel_pass_and_rater_recovery':sum(x['symbolic_panel_accept'] and x['rater_replay'] for x in rows),'reference_gate_accepted_corrupt':sum(x['typed_reference_accept'] for x in rows),'source_derived_joint':{v:{s:counts[v,s] for s in ('CORRECT','WITHHELD','INCORRECT')} for v in ('ACCEPT','REJECT','ABSTAIN')},'source_derived_correct':sum(x['source_derived_final']=='CORRECT' for x in rows),'source_derived_withheld':sum(x['source_derived_final']=='WITHHELD' for x in rows),'unique_documents':len(set(x['document_id'] for x in rows)),'interpretation':'Fixed-cohort retrospective cross-tabulation of existing measured outputs; no new experiment or population inference.'}
assert result['rater_replay_consistent']==24
assert result['numerical_panel_pass_and_rater_recovery']==13 and result['symbolic_panel_pass_and_rater_recovery']==12 and result['reference_gate_accepted_corrupt']==0
assert counts['REJECT','CORRECT']==15 and counts['REJECT','WITHHELD']==1 and counts['ABSTAIN','CORRECT']==6 and counts['ABSTAIN','WITHHELD']==2
prior=read(exp/'p4b_batch03b/amended/results.json'); assert result['source_derived_correct']==prior['fits_correct']==21 and result['source_derived_withheld']==3
assert sum(counts.values())==24
assert all(sha(exp/p)==h for p,h in hashes.items())
(out/'joined_cases.csv').write_text('')
with (out/'joined_cases.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
(out/'RESULTS.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
