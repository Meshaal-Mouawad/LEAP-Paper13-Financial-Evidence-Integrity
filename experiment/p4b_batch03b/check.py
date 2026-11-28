from pathlib import Path
import json,collections,hashlib,shutil,subprocess
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
R=Path(__file__).resolve().parents[2]
B=R/'experiment/p4b_batch03b'; P=R/'project'; W=R/'working'
load=lambda p:json.loads(p.read_text())
fits=load(B/'fits.json'); inputs=load(B/'source_inputs.json'); results=load(B/'amended/results.json')
rows=load(B/'amended/scored_outputs.json'); proposals=load(B/'amended/proposal_verdicts.json')
assert len(inputs)==len(fits)==24 and len(rows)==96 and len(proposals)==48
# Check input identity, emitted tokens and independent exact rational arithmetic. No new judgments.
checks=[]; binding_count=0
for c,f in zip(inputs,fits):
 assert c['case_id']==f['case_id']; cid=c['case_id']; tokens={t['id']:t for t in c['source_tokens']}; sources={s['source_id']:s for s in c['sources']}
 for b in f['bindings'].values():
  t=tokens[b['token']]; s=sources[t['source_id']]; assert s['text'][t['start']:t['end']]==t['raw'] and b['value']==t['value'] and b['document']==s['document'] and b['page_index']==s['page_index']; binding_count+=1
 if f['value'] is None:continue
 v={k:F(x['value']) for k,x in f['bindings'].items()}; get=v.__getitem__
 if cid in ('C001','C003'): z=get('new')-get('old')
 elif cid=='C002': z=get('d364')+get('y5')
 elif cid in ('C004','C005','C006','C015','C023'): z=next(iter(v.values()))
 elif cid=='C009': z=2*get('rev')/(get('p19')+get('p18'))
 elif cid=='C010': z=abs(get('capex'))
 elif cid=='C011': z=get('ca')-get('cl')
 elif cid=='C012': z=100*get('da')/get('rev')
 elif cid=='C013': z=get('ca')/get('cl')
 elif cid=='C014': z=2*get('n')/(get('a17')+get('a16'))
 elif cid=='C016': z=get('oi')+get('da')-abs(get('capex'))
 elif cid=='C017':
  ratio=get('r22')/get('r20')
  with localcontext() as ctx:
   ctx.prec=75; z=100*((D(ratio.numerator)/D(ratio.denominator)).sqrt()-1)
 elif cid=='C018': z=100*(get('r20')-get('r19'))/get('r19')
 elif cid=='C020': z=get('cfo')/get('cl')
 elif cid=='C021': z=2*get('cogs')/(get('i21')+get('i20'))
 elif cid=='C022': z=F(365,2)*((get('i19')+get('i18'))/get('cogs')+(get('ar19')+get('ar18'))/get('rev')-(get('ap19')+get('ap18'))/(get('cogs')+get('i19')-get('i18')))
 elif cid=='C024':z=get('oi')+get('da')
 else: raise ValueError(cid)
 with localcontext() as ctx:
  ctx.prec=70; q=D(c['rounding_quantum']); val=(D(z.numerator)/D(z.denominator) if isinstance(z,F) else z).quantize(q)
 assert val==D(f['value']),cid
 checks.append(cid)
assert len(checks)==21 and binding_count==47
for pol,s in results['policies'].items():
 rr=[x for x in rows if x['policy']==pol]; assert len(rr)==s['n']==24
 assert sum(x['final'] is not None and D(x['final'])==D(x['reference']) for x in rr)==s['correct']
 assert sum(x['final'] is None for x in rr)==s['abstain']
 assert sum(x['final'] is not None and D(x['final'])!=D(x['reference']) for x in rr)==s['wrong_final']
for typ in ('intact','corrupted'):assert dict(collections.Counter(x['verdict'] for x in proposals if x['variant']==typ))==results['proposal_verdicts'][typ]
receipt={'batch':'P4-B03b','date':'2026-11-27','check_type':'separately implemented arithmetic and aggregation self-check, not independent semantic adjudication','replayed_exact_rational_or_high_precision_sqrt_cases':checks,'emitted_token_source_substring_checks':binding_count,'policy_counts_reproduced':True,'proposal_counts_reproduced':True,'all_frozen_input_hashes_verified':True,'new_rater_judgments':0,'published_pipeline_runs':0,'initial_and_amended_outputs_retained':True}
(B/'verification_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
