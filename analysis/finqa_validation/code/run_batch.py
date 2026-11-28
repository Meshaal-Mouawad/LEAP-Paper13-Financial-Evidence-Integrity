#!/usr/bin/env python3
"""Replay public FinQA references and a separately labelled controlled challenge.

Programs use a whitelist parser, never Python eval. The original evaluator's
four inspected functions are compiled from its pinned AST for an independent
float-semantics comparison; candidate expressions never enter that compilation.
"""
from pathlib import Path
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
import argparse, ast, collections, copy, csv, datetime, hashlib, json, re

OPS={'add','subtract','multiply','divide','exp','greater','table_sum','table_average','table_min','table_max'}
Q=Decimal('0.00001')
STEP=re.compile(r'([a-z_]+)\(([^()]*)\)')
NUM=re.compile(r'(?<![A-Za-z\d])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:\s*%)?(?![A-Za-z\d])')

def digest_bytes(data):return hashlib.sha256(data).hexdigest()
def digest_obj(data):return digest_bytes(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode())
def number(s):
    s=str(s).strip().replace(',','')
    if s.startswith('const_'):s=s[6:]
    if s=='m1':s='-1'
    if s.endswith('%'):return Decimal(s[:-1].strip())/100
    v=Decimal(s)
    if not v.is_finite():raise ValueError('Nonfinite numeric input')
    return v

def cell_number(s):
    # The published FinQA table execution convention.
    return number(str(s).replace('$','').strip().split('(')[0].strip())

def parse(program):
    steps=[];pos=0
    for match in STEP.finditer(program):
        between=program[pos:match.start()]
        if between.strip(' ,'):raise ValueError('Malformed/nested expression')
        op=match.group(1);args=match.group(2).split(', ')
        if op not in OPS or len(args)!=2:raise ValueError('Unsupported operation or arity')
        steps.append((op,args[0].strip(),args[1].strip()));pos=match.end()
    if not steps or program[pos:].strip(' ,'):raise ValueError('Unparsed expression suffix')
    return steps

def execute(program,table):
    results=[]
    def resolve(v):
        if v.startswith('#'):
            k=int(v[1:])
            if k<0 or k>=len(results):raise ValueError('Invalid prior-step reference')
            out=results[k]
            if not isinstance(out,Decimal):raise ValueError('Boolean intermediate used numerically')
            return out
        return number(v)
    with localcontext() as ctx:
        ctx.prec=60
        for op,a,b in parse(program):
            if op.startswith('table_'):
                rows={row[0]:row[1:] for row in table}
                if a not in rows:raise ValueError('Missing table-row label')
                vals=[cell_number(c) for c in rows[a]]
                if not vals:raise ValueError('Empty table numeric row')
                if op=='table_sum':value=sum(vals,Decimal(0))
                elif op=='table_average':value=sum(vals,Decimal(0))/len(vals)
                elif op=='table_min':value=min(vals)
                else:value=max(vals)
            else:
                x,y=resolve(a),resolve(b)
                if op=='add':value=x+y
                elif op=='subtract':value=x-y
                elif op=='multiply':value=x*y
                elif op=='divide':value=x/y
                elif op=='exp':value=ctx.power(x,y)
                elif op=='greater':value='yes' if x>y else 'no'
            results.append(value)
        return results[-1],results

def normalized(v):
    if str(v) in ('yes','no'):return str(v)
    with localcontext() as c:
        c.prec=80
        return format(number(v).quantize(Q,rounding=ROUND_HALF_EVEN),'f')

def upstream_functions(path):
    tree=ast.parse(path.read_text());keep=[]
    for n in tree.body:
        if isinstance(n,ast.FunctionDef) and n.name in {'str_to_num','process_row','eval_program','program_tokenization'}:keep.append(n)
        elif isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='all_ops' for t in n.targets):keep.append(n)
    namespace={};exec(compile(ast.Module(body=keep,type_ignores=[]),str(path),'exec'),namespace)
    return namespace

def anchors_for_record(rec):
    found=[]
    for ri,row in enumerate(rec['table']):
        for ci,text in enumerate(row):
            try:val=cell_number(text)
            except Exception:continue
            found.append({'location':f'table[{ri}][{ci}]','kind':'table_cell','value':str(val),'source_text':text})
    for part in ['pre_text','post_text']:
        for pi,text in enumerate(rec[part]):
            for match in NUM.finditer(text):
                raw=match.group();val=number(raw)
                found.append({'location':f'{part}[{pi}]:{match.start()}-{match.end()}','kind':'text_number','value':str(val),'source_text':raw})
    return found

def literal_bindings(rec):
    anchors=anchors_for_record(rec);out=[]
    for si,(op,a,b) in enumerate(parse(rec['qa']['program'])):
        if op.startswith('table_'):continue
        for ai,arg in enumerate([a,b]):
            if arg.startswith(('const_','#')):continue
            value=number(arg)
            matches=[x for x in anchors if Decimal(x['value'])==value]
            out.append({'step':si,'operand':ai,'literal':arg,'value':str(value),'matches':matches})
    return out

def write_csv(path,rows):
    if not rows:return
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def challenge_seed(rec):
    try:
        steps=parse(rec['qa']['program'])
        if len(steps)!=1 or steps[0][0]!='subtract':return None
        _,a,b=steps[0]
        if a.startswith(('const_','#')) or b.startswith(('const_','#')):return None
        x,y=number(a),number(b)
        if x==y:return None
        cells=[z for z in anchors_for_record(rec) if z['kind']=='table_cell']
        mx=[z for z in cells if Decimal(z['value'])==x];my=[z for z in cells if Decimal(z['value'])==y]
        alternatives=[z for z in cells if Decimal(z['value']) not in (x,y)]
        if len(mx)!=1 or len(my)!=1 or not alternatives:return None
        return {'x':x,'y':y,'xcell':mx[0],'ycell':my[0],'alternative':alternatives[0]}
    except Exception:return None

def source_record(rec):
    return {'dataset_id':rec['id'],'filename':rec['filename'],'question':rec['qa']['question'],'table':rec['table'],'pre_text':rec['pre_text'],'post_text':rec['post_text']}

def candidate_verdict(candidate,source,expected):
    eq=normalized(candidate['answer'])==normalized(expected)
    replay=False;bindings=False;version=False;details=[]
    try:
        val,_=execute(candidate['program'],source['table'])
        replay=normalized(val)==normalized(candidate['answer'])
    except Exception as e:details.append(type(e).__name__+': '+str(e))
    version=candidate['source_sha256']==digest_obj(source)
    try:
        steps=parse(candidate['program'])
        op,args=steps[0][0],steps[0][1:]
        if len(steps)!=1:raise ValueError('Challenge expects one-step records')
        results=[]
        for binding,arg in zip(candidate['operand_bindings'],args):
            loc=re.fullmatch(r'table\[(\d+)\]\[(\d+)\]',binding['location'])
            if not loc:raise ValueError('Invalid cell pointer')
            raw=cell_number(source['table'][int(loc[1])][int(loc[2])])
            transformed=-raw if binding['transform']=='negate' else raw
            if binding['transform'] not in ('identity','negate'):raise ValueError('Unsupported transform')
            results.append(transformed==number(arg))
        bindings=len(results)==2 and all(results)
    except Exception as e:details.append(type(e).__name__+': '+str(e))
    return {'reference_answer_agreement':int(eq),'reference_answer_plus_arithmetic_replay':int(eq and replay),'reference_answer_plus_arithmetic_and_source_bindings':int(eq and replay and bindings and version),'arithmetic_replays':int(replay),'source_values_match':int(bindings),'source_hash_matches':int(version),'details':' | '.join(details)}

def make_challenge(dev,out):
    eligible=[]
    for rec in sorted(dev,key=lambda x:x['id']):
        seed=challenge_seed(rec)
        if seed:eligible.append((rec,seed))
    chosen=eligible[:20];cases=[];sources={};rows=[];reviews=[]
    for rec,s in chosen:
        source=source_record(rec);sources[rec['id']]=source
        x,y=s['x'],s['y']
        base={'dataset_id':rec['id'],'source_sha256':digest_obj(source),'program':rec['qa']['program'],'answer':str(rec['qa']['exe_ans']),'operand_bindings':[{'location':s['xcell']['location'],'transform':'identity'},{'location':s['ycell']['location'],'transform':'identity'}]}
        variants={}
        variants['valid_original']=copy.deepcopy(base)
        q=copy.deepcopy(base);q['program']=f'add({x}, {-y})';q['operand_bindings'][1]['transform']='negate';variants['valid_equivalent_add_negation']=q
        q=copy.deepcopy(base);q['answer']=str(number(q['answer'])+1);variants['wrong_answer']=q
        q=copy.deepcopy(base);q['program']=f'subtract({x+1}, {y})';variants['wrong_operand']=q
        q=copy.deepcopy(base);q['program']=f'subtract({x+1}, {y+1})';variants['compensating_operands_same_answer']=q
        q=copy.deepcopy(base);q['operand_bindings'][0]['location']=s['alternative']['location'];variants['wrong_locator']=q
        q=copy.deepcopy(base);q['source_sha256']='0'*64;variants['wrong_source_hash']=q
        q=copy.deepcopy(base);q['program']=f'add({x}, {y})'
        # A01: x+0 and x-0 are equivalent. Preserve that candidate as a valid
        # control rather than asserting that an operator-token change is wrong.
        variants['valid_equivalent_operator_change' if y==0 else 'wrong_derivation']=q
        for name,candidate in variants.items():
            # The checker receives candidate/source/expected, never name or label.
            verdict=candidate_verdict(candidate,source,rec['qa']['exe_ans'])
            label=1 if name.startswith('valid_') else 0
            caseid=f'{rec["id"]}::{name}'
            cases.append({'case_id':caseid,'construction':name,'expected_record_valid':bool(label),'candidate':candidate,'reference_answer':rec['qa']['exe_ans']})
            rows.append({'case_id':caseid,'dataset_id':rec['id'],'fault_family':name,'expected_record_valid':label,**verdict})
        reviews.append({'id':rec['id'],'filename':rec['filename'],'question':rec['qa']['question'],'original_program':rec['qa']['program'],'reference_answer':rec['qa']['exe_ans'],'table':rec['table'],'bindings':base['operand_bindings'],'compensating_program':variants['compensating_operands_same_answer']['program'],'author_review':'pending'})
    (out/'controlled_cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2)+'\n')
    (out/'controlled_sources.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2)+'\n')
    (out.parent/'review/AUTHOR_REVIEW_PACK.json').write_text(json.dumps(reviews,ensure_ascii=False,indent=2)+'\n')
    write_csv(out/'controlled_challenge.csv',rows)
    metrics={}
    checkers=['reference_answer_agreement','reference_answer_plus_arithmetic_replay','reference_answer_plus_arithmetic_and_source_bindings']
    for c in checkers:
        metrics[c]={'valid_accepted':sum(x[c] for x in rows if x['expected_record_valid']), 'valid_total':sum(x['expected_record_valid'] for x in rows),'invalid_rejected':sum(1-x[c] for x in rows if not x['expected_record_valid']),'invalid_total':sum(1-x['expected_record_valid'] for x in rows)}
    byfault={name:{c:sum(x[c] for x in rows if x['fault_family']==name) for c in checkers} for name in sorted({x['fault_family'] for x in rows})}
    return {'material_type':'controlled fault challenge from public reference programs; not naturally occurring AI errors','eligible_dev_seeds':len(eligible),'selected_seed_count':len(chosen),'selected_ids':[x[0]['id'] for x in chosen],'cases':len(rows),'metrics':metrics,'accepted_by_fault_family':byfault,'author_review':'pending'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--root',type=Path,required=True);args=p.parse_args();root=args.root;out=root/'results'
    protocol=json.loads((root/'BATCH_PROTOCOL.json').read_text())
    for f in protocol['data']:assert digest_bytes((args.data/f['file']).read_bytes())==f['sha256'],f['file']
    upstream=upstream_functions(args.data/'finqa_evaluate.py')
    data={split:json.loads((args.data/f'finqa_{split}.json').read_text()) for split in ['dev','test']}
    records=[];discrepancies=[];bindings=[]
    for split,entries in data.items():
        for rec in entries:
            q=rec['qa'];row={'split':split,'id':rec['id'],'filename':rec['filename'],'program':q['program'],'expected':str(q['exe_ans']),'unrounded_result':'','replayed':'','status':'','reference_agrees':'','upstream_replayed':'','upstream_valid':'','upstream_reference_agrees':'','decimal_upstream_agree':'','literal_operands':0,'anchored_operands':0,'uniquely_anchored_operands':0,'unmatched_operands':0,'error':''}
            try:
                value,_=execute(q['program'],rec['table']);row['unrounded_result']=str(value);row['replayed']=normalized(value);row['status']='executed';row['reference_agrees']=int(normalized(value)==normalized(q['exe_ans']))
            except Exception as e:row['status']='unexecutable';row['error']=type(e).__name__+': '+str(e)
            bad,up=upstream['eval_program'](upstream['program_tokenization'](q['program']),rec['table']);row['upstream_valid']=int(not bad);row['upstream_replayed']=str(up)
            if not bad:row['upstream_reference_agrees']=int(normalized(up)==normalized(q['exe_ans']))
            if row['status']=='executed' and not bad:
                row['decimal_upstream_agree']=int(row['replayed']==normalized(up))
            try:
                found=literal_bindings(rec);row['literal_operands']=len(found);row['anchored_operands']=sum(bool(z['matches']) for z in found);row['uniquely_anchored_operands']=sum(len(z['matches'])==1 for z in found);row['unmatched_operands']=sum(not z['matches'] for z in found)
                bindings.append({'split':split,'id':rec['id'],'operands':found})
            except Exception as e:row['error']+='; binding: '+type(e).__name__+': '+str(e)
            records.append(row)
            if row['status']!='executed' or row['reference_agrees']!=1 or row['decimal_upstream_agree']!=1:discrepancies.append(row)
    write_csv(out/'finqa_replay_audit.csv',records);write_csv(out/'discrepancies.csv',discrepancies)
    (out/'operand_bindings.json').write_text(json.dumps(bindings,ensure_ascii=False,indent=2)+'\n')
    summary={}
    for split in ['dev','test','all']:
        rr=[x for x in records if split=='all' or x['split']==split]
        summary[split]={'records':len(rr),'executed':sum(x['status']=='executed' for x in rr),'unexecutable':sum(x['status']=='unexecutable' for x in rr),'reference_agreement':sum(x['reference_agrees']==1 for x in rr),'reference_disagreement':sum(x['reference_agrees']==0 for x in rr),'upstream_valid':sum(x['upstream_valid'] for x in rr),'upstream_reference_agreement':sum(x['upstream_reference_agrees']==1 for x in rr),'decimal_upstream_disagreement':sum(x['decimal_upstream_agree']==0 for x in rr),'literal_operands':sum(x['literal_operands'] for x in rr),'anchored_operands':sum(x['anchored_operands'] for x in rr),'uniquely_anchored_operands':sum(x['uniquely_anchored_operands'] for x in rr),'unmatched_operands':sum(x['unmatched_operands'] for x in rr),'all_literal_operands_anchored_records':sum(x['literal_operands']>0 and x['unmatched_operands']==0 for x in rr),'no_literal_operands_records':sum(x['literal_operands']==0 for x in rr)}
    challenge=make_challenge(data['dev'],out)
    lookup={(split,x['id']):x for split,rows in data.items() for x in rows}
    queue={'status':'NOT YET AUTHOR REVIEWED','rounding_boundary_cases':[],'source_mapping_examples':[]}
    for row in discrepancies:
        rec=lookup[(row['split'],row['id'])]
        queue['rounding_boundary_cases'].append({**row,'question':rec['qa']['question'],'review_question':'Confirm the chosen five-decimal rounding convention; the upstream stored answer uses binary-float behavior, while this exact-decimal result uses half-even.'})
    for kind,condition in [('unmatched',lambda n:n==0),('multiple_matches',lambda n:n>1)]:
        count=0
        for row in sorted(bindings,key=lambda x:(x['split'],x['id'])):
            chosen=[x for x in row['operands'] if condition(len(x['matches']))]
            if chosen:
                rec=lookup[(row['split'],row['id'])]
                queue['source_mapping_examples'].append({'kind':kind,'split':row['split'],'id':row['id'],'filename':rec['filename'],'question':rec['qa']['question'],'program':rec['qa']['program'],'operand_examples':chosen[:2],'review_question':'Check the original source context, units, period and intended operand. Numeric matching is a locator aid, not semantic adjudication.'})
                count+=1
                if count==5:break
    (root/'review/AUTHOR_REVIEW_QUEUE.json').write_text(json.dumps(queue,ensure_ascii=False,indent=2)+'\n')
    result={'batch':'P4 computational batch1','executed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'protocol_sha256':digest_bytes((root/'BATCH_PROTOCOL.json').read_bytes()),'amendment':'AMENDMENT_A01.json','code_sha256':digest_bytes(Path(__file__).read_bytes()),'evidence_type':'existing benchmark reference replay plus separately constructed fault challenge','new_model_calls':0,'new_human_participants':0,'author_review':'pending','replay':summary,'discrepant_record_count':len(discrepancies),'challenge':challenge}
    (out/'RESULTS.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,indent=2))

if __name__=='__main__':main()
