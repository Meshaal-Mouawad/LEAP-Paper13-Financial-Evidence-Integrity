from pathlib import Path
import json,re,hashlib
from decimal import Decimal as D, localcontext, ROUND_HALF_EVEN
B=Path(__file__).resolve().parent
# selectors based on requested metrics and row/phrase labels, with columns in source header order.
def norm(x): return re.sub('[^a-z]','',x.lower())
class Fit:
 def __init__(self,c): self.c=c;self.bind={};self.sources={x['source_id']:x for x in c['sources']};self.tokens=c['source_tokens']
 def span(self,role,sid,start,end,period,unit):
  ts=[t for t in self.tokens if t['source_id']==sid and t['start']>=start and t['end']<=end]
  if len(ts)!=1:raise ValueError(f'{role}: ambiguous span: {len(ts)} tokens')
  t=ts[0];s=self.sources[sid];assert s['text'][t['start']:t['end']]==t['raw']; self.bind[role]={'token':t['id'],'value':t['value'],'period':period,'unit':unit,'source_id':sid,'document':s['document'],'page_index':s['page_index']};return D(t['value'])
 def phrase(self,role,sid,pattern,period,unit,group=1):
  text=self.sources[sid]['text'];ms=list(re.finditer(pattern,text,re.I|re.S));
  if len(ms)!=1:raise ValueError(f'{role}: {len(ms)} phrase matches')
  return self.span(role,sid,*ms[0].span(group),period,unit)
 def row(self,role,sid,label,col,year,n=3,skip=0):
  text=self.sources[sid]['text'];ls=list(re.finditer(r'[^\n]+',text));ix=[i for i,m in enumerate(ls) if re.fullmatch(label,norm(m.group()),re.I)]
  if len(ix)!=1:raise ValueError(f'{role}: {len(ix)} row matches')
  i=ix[0];unit='USD_thousand' if re.search(r'\(in thousands',text,re.I) else 'USD_million' if re.search(r'\((?:in |amounts in |dollars in |\$ and shares in )?millions',text,re.I) else None
  if unit is None:raise ValueError('unknown source unit')
  # skip optional wrapped label, then take consecutive numeric-only lines, including currency separators.
  j=i+1+skip; vals=[]
  for m in ls[j:]:
   line=m.group().strip()
   if not line:continue
   if re.fullmatch(r'[\d\s$,().+\-–]+',line):
    vals.extend(t for t in self.tokens if t['source_id']==sid and t['start']>=m.start() and t['end']<=m.end())
   else:break
  if len(vals)<n:raise ValueError(f'{role}: short row {len(vals)} expected {n}')
  t=vals[col];return self.span(role,sid,t['start'],t['end'],'FY'+str(year),unit)
 def value(self):
  cid=self.c['case_id'];R=self.row;P=self.phrase;avg=lambda a,b:(a+b)/2
  # explicitly defined calculation recipes; same rules used for all candidates and proposals.
  if cid=='C001':return P('new','D01',r'entered into a new \$([\d,]+) five year','2023-05-26','USD')-P('old','D01',r'terminated the \$([\d,]+) five year','2022-05-27','USD'),'new-old'
  if cid=='C002':return P('d364','D01',r'entered into a new \$([\d,]+) 364 day','2023-05-26','USD')+P('y5','D01',r'entered into a new \$([\d,]+) five year','2023-05-26','USD'),'d364+y5'
  if cid=='C003':
   pat=r'core constant currency EPS to increase (\d+) percent \(previously (\d+) percent\)';return P('new','D01',pat,'FY2023 guidance after Q1','percent')-P('old','D01',pat,'FY2023 previous guidance','percent',2),'new-old'
  if cid=='C004':return P('gain','D01',r'gain of approximately \$([\d.]+) billion','2023 Q3 expected gain announced2023-08-30','USD_billion'),'gain'
  if cid=='C005':return P('cash','D01',r'Company secured \$([\d.]+) billion in cash proceeds','as of2023-08-30','USD_billion'),'cash'
  if cid=='C006':
   # explicit two year x four metric table (2022, 2023), 2023 EBITDA column 4.
   text=self.sources['D01']['text'];m=re.search(r'Adjusted EBITDA, EBIT, Net income and EPS\s*\n((?:\s*[\d,.]+\s*\n?){8})',text,re.I)
   if not m:raise ValueError('adjusted EBITDA row missing')
   ts=[t for t in self.tokens if t['source_id']=='D01' and m.start(1)<=t['start']<m.end(1)]
   if len(ts)!=8:raise ValueError('ambiguous adjusted EBITDA table')
   t=ts[4];return self.span('ebitda','D01',t['start'],t['end'],'FY2023','USD_million'),'ebitda'
  if cid in ('C007','C008'):
   ys=[2017,2016,2015] if cid=='C007' else [2021,2020,2019]; prefix='n' if cid=='C007' else 'o'; lab='netearningsattributabletobestbuycoincshareholders' if cid=='C007' else 'operatingincome';rev='revenue' if cid=='C007' else 'netsales'; vals=[]
   for i,y in enumerate(ys): vals.append(R(prefix+str(y)[2:],'D01',lab,i,y)/R('r'+str(y)[2:],'D01',rev,i,y))
   return sum(vals)/3*100,'100*mean(three annual ratios)'
  if cid=='C009':return R('rev','D02','totalnetrevenues',0,2019)/avg(R('p19','D01','propertyandequipmentnet',0,2019,2),R('p18','D01','propertyandequipmentnet',1,2018,2)),'rev/mean(p19,p18)'
  if cid=='C010':return abs(R('capex','D01','purchasesofpropertyplantandequipmentppe',0,2018)),'abs(capex)'
  if cid in ('C011','C013'):
   y=2021 if cid=='C011' else 2020;a=R('ca','D01','totalcurrentassets',0,y,2);b=R('cl','D01','totalcurrentliabilities',0,y,2);return (a-b,'ca-cl') if cid=='C011' else (a/b,'ca/cl')
  if cid=='C012':return R('da','D02','depreciationandamortization',0,2015)/R('rev','D01','netrevenue',0,2015)*100,'100*da/rev'
  if cid=='C014':return R('n','D01','netincomeattributabletoshareownersof',0,2017,3,1)/avg(R('a17','D02','totalassets',0,2017,2),R('a16','D02','totalassets',1,2016,2)),'n/mean(a17,a16)'
  if cid=='C015':return R('ca','D01','totalcurrentassets',0,2019,2),'ca'
  if cid=='C016':return R('oi','D01','operatingprofit',0,2022)+R('da','D02','depreciationandamortization',0,2022)-abs(R('capex','D02','capitalspending',0,2022)),'oi+da-abs(capex)'
  if cid=='C017':return ((R('r22','D01','totalnetsales',0,2022)/R('r20','D01','totalnetsales',2,2020)).sqrt()-1)*100,'100*(sqrt(r22/r20)-1)'
  if cid=='C018':return (R('r20','D01','totalnetrevenue',0,2020)/R('r19','D01','totalnetrevenue',1,2019)-1)*100,'100*(r20/r19-1)'
  if cid=='C019':
   # the revenue total is unlabelled after the reimbursed-costs row. Require six successive numbers (three costs, three totals).
   vals=[]
   for i,y in enumerate([2020,2019,2018]): vals.append(abs(R('c'+str(y)[2:],'D02','capitalexpendituresnetofconstructionpayable',i,y))/R('r'+str(y)[2:],'D01','reimbursedcosts',i+3,y,6))
   return sum(vals)/3*100,'100*mean(three annual capex/revenue ratios)'
  if cid=='C020':return R('cfo','D02','netcashprovidedbyoperatingactivities',0,2017)/R('cl','D01','totalcurrentliabilities',0,2017,2),'cfo/cl'
  if cid=='C021':return R('cogs','D01','costofsales',0,2021)/avg(R('i21','D02','inventories',0,2021,2),R('i20','D02','inventories',1,2020,2)),'cogs/mean(i21,i20)'
  if cid=='C022':
   cogs=R('cogs','D01','costofsales',0,2019);rev=R('rev','D01','netsales',0,2019);i19=R('i19','D02','inventories',0,2019,2);i18=R('i18','D02','inventories',1,2018,2);ar19=R('ar19','D02','receivables',0,2019,2);ar18=R('ar18','D02','receivables',1,2018,2);ap19=R('ap19','D02','accountspayable',0,2019,2);ap18=R('ap18','D02','accountspayable',1,2018,2);return 365*(avg(i19,i18)/cogs+avg(ar19,ar18)/rev-avg(ap19,ap18)/(cogs+i19-i18)),'365*(mean(inventory)/cogs+mean(receivables)/rev-mean(payables)/(cogs+i19-i18))'
  if cid=='C023':return R('assets','D01','totalassets',0,2021,2),'assets'
  if cid=='C024':return R('oi','D01','operatingincome',0,2021)+R('da','D02','depreciationandamortization',0,2021),'oi+da'
  raise ValueError('unsupported question')
if __name__=='__main__':
 cs=json.loads((B/'source_inputs.json').read_text());out=[]
 for c in cs:
  f=Fit(c)
  try:
   with localcontext() as ctx:
    ctx.prec=60;v,formula=f.value();v=v.quantize(D(c['rounding_quantum']),rounding=ROUND_HALF_EVEN)
   row={'case_id':c['case_id'],'value':str(v),'formula':formula,'bindings':f.bind,'error':None}
  except (ValueError,ArithmeticError,IndexError,KeyError) as e:row={'case_id':c['case_id'],'value':None,'formula':None,'bindings':f.bind,'error':str(e)}
  out.append(row)
 (B/'fits.json').write_text(json.dumps(out,indent=2)+'\n')
 print([(x['case_id'],x['value'],x['error']) for x in out])
