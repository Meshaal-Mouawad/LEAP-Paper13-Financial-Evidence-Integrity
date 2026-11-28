#!/usr/bin/env python3
"""Build common evidence and source-only linkage proposals; no gold bindings read."""
from pathlib import Path
from decimal import Decimal
import json,re,hashlib,random,collections
B=Path(__file__).resolve().parents[1];ROOT=B.parents[1]
NUM=re.compile(r'(?<![A-Za-z0-9_])(?:\(\s*)?[-+\u2212]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:\s*\))?')
STOP=set('the a an of for and or in on as at to is are was were what which how much many did its it by with from use using have has had full year amount total company calculate please all'.split())
def digest(obj):return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def num_value(raw):
 s=raw.replace(',','').replace('\u2212','-').strip();neg=s.startswith('(') and s.endswith(')');s=s.strip('() ').strip()
 x=Decimal(s);return format(-x if neg else x,'f')
def words(s):return [x for x in re.findall(r'[a-z][a-z0-9]*',s.lower()) if x not in STOP]
def source_inventory(case_id,evidence):
 sources=[];tokens=[]
 for si,e in enumerate(evidence):
  text=e['evidence_text'];sources.append({'source_id':f'D{si+1:02d}','document':e.get('doc_name',''),'page_index':e.get('evidence_page_num'),'text':text,'sha256':hashlib.sha256(text.encode()).hexdigest()})
  for m in NUM.finditer(text):
   try:value=num_value(m.group())
   except Exception:continue
   ls=text.rfind('\n',0,m.start())+1;le=text.find('\n',m.end());le=len(text) if le<0 else le
   tokens.append({'id':f'{case_id}_S{len(tokens)+1:03d}','source_id':f'D{si+1:02d}','start':m.start(),'end':m.end(),'raw':m.group(),'value':value,'context':text[ls:le]})
 return sources,tokens

def source_only_proposals(question,draft,sources,tokens):
 """Pure source/candidate function. No reference answer/program or rating inputs."""
 qw=collections.Counter(words(question));dw=collections.Counter(words(draft));values=set()
 for m in NUM.finditer(draft):
  try:values.add(num_value(m.group()))
  except Exception:pass
 freq=collections.Counter(w for t in tokens for w in set(words(t['context'])))
 scored=[]
 for t in tokens:
  ctx=set(words(t['context']))
  score=sum((2*qw[w]+0.3*dw[w])/(1+freq[w]) for w in ctx)
  if t['value'] in values:score+=0.5
  # Numeric matching is a proposal cue, never an acceptance rule.
  scored.append((score,t['id'],t['source_id']))
 scored.sort(key=lambda x:(-x[0],x[1]));chosen=[x[1] for x in scored[:min(6,len(scored))]]
 used=list(dict.fromkeys(x[2] for x in scored[:min(6,len(scored))]))
 return {'claim_id':'T01','source_ids':used,'source_tokens':chosen}

def main():
 cohort=json.loads((B/'provenance/COHORT_FREEZE.json').read_text())
 # Project to permitted public fields immediately; original answers never enter a mapper argument.
 questions={x['financebench_id']:{'question':x['question'],'evidence':x['evidence']} for x in map(json.loads,(ROOT/'data/financebench/financebench_questions.jsonl').read_text().splitlines())}
 configs={f:{x['financebench_id']:x['model_answer'] for x in map(json.loads,(ROOT/'data/financebench/results'/f).read_text().splitlines())} for f in set(c['configuration_file'] for c in cohort['cases'])}
 cases=[];private=[]
 for i,c in enumerate(cohort['cases']):
  q=questions[c['question_id']];draft=configs[c['configuration_file']][c['question_id']]
  sources,tokens=source_inventory(c['case_id'],q['evidence'])
  proposal=source_only_proposals(q['question'],draft,sources,tokens)
  common={'case_id':c['case_id'],'question':q['question'],'draft':draft,'output_unit':c['output_unit'],'rounding_quantum':c['rounding_quantum'],'sources':sources,'source_tokens':tokens}
  cases.append(common)
  private.append({'case_id':c['case_id'],'common_sha256':digest(common),'draft_sha256':hashlib.sha256(draft.encode()).hexdigest(),'source_sha256':[s['sha256'] for s in sources],'proposal':proposal})
 (B/'packets/COMMON_CASES.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2)+'\n')
 allocations=[]
 for ri,label in enumerate(['A','B','C']):
  packet=[]
  for ci,case in enumerate(cases):
   condition=(ci+ri)%3;item=json.loads(json.dumps(case));proposal=private[ci]['proposal']
   # Attach an identifier to each original numeric span; identical in every condition.
   for source in item['sources']:
    text=source['text']
    matches=[t for t in case['source_tokens'] if t['source_id']==source['source_id']]
    for token in sorted(matches,key=lambda t:t['end'],reverse=True):
     text=text[:token['end']]+'['+token['id']+']'+text[token['end']:]
    source['text']=text
    source['original_text_sha256']=source.pop('sha256')
   # The marker itself supplies the allowed token ID; its original number remains beside it.
   item.pop('source_tokens')
   if condition==1:item['citation_panel']=[{'claim_id':'T01','source_id':s['source_id'],'document':s['document'],'page_index':s['page_index']} for s in case['sources'] if s['source_id'] in proposal['source_ids']]
   elif condition==2:item['link_panel']={'claim_id':'T01','proposed_source_tokens':proposal['source_tokens']}
   allocations.append({'rater_label':f'Rater {label}','case_id':case['case_id'],'condition':['plain','citations','links'][condition]})
   packet.append(item)
  random.Random(cohort['rater_order_seeds'][ri]).shuffle(packet)
  (B/f'packets/Rater_{label}.json').write_text(json.dumps(packet,ensure_ascii=False,indent=2)+'\n')
 (B/'provenance/ALLOCATION.json').write_text(json.dumps(allocations,indent=2)+'\n')
 (B/'provenance/PACKET_BUILD_RECEIPT.json').write_text(json.dumps({'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'mapper_input_fields':['question','draft','sources','source_tokens'],'reference_bindings_read_by_mapper':False,'gold_values_read_by_mapper':False,'cases':private},ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({'cases':len(cases),'source_tokens':sum(len(c['source_tokens']) for c in cases),'packet_bytes':{x.name:x.stat().st_size for x in (B/'packets').glob('Rater_*.json')}},indent=2))
if __name__=='__main__':main()
