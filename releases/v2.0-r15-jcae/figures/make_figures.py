"""Paper 13 Task 7.5: vector artwork regenerated from frozen derived records.
No model calls, data editing, new experiments, or statistical inference.
Run `python make_figures.py` (Python 3; matplotlib 3.10.8).
"""
from pathlib import Path
from collections import Counter
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.lines import Line2D
R=Path(__file__).resolve().parent
D=R/'data'
rows=list(csv.DictReader((D/'Paired_Case_Outcomes.csv').open()))
old=list(csv.DictReader((D/'Table_03.csv').open()))
joint=list(csv.DictReader((D/'Table_06.csv').open()))
matched=list(csv.DictReader((D/'Matched_Evidence_History.csv').open()))
assert len(rows)==len(matched)==24 and len({r['case_id'] for r in rows})==24
byid={r['case_id']:r for r in rows}
assert all(r['fault']==byid[r['case_id']]['fault'] and r['corrupted_verdict']==byid[r['case_id']]['source_derived_verdict'] and r['shared_reconstruction']==byid[r['case_id']]['source_derived_final'] for r in matched)
faults=[('wrong_location','Wrong source location'),('missing_link','Missing link'),('equal_number_cross_role','Same value, wrong role'),('wrong_period','Wrong reporting period'),('wrong_unit','Wrong unit')]
checks=['numeric_panel_accept','symbolic_panel_accept','typed_reference_accept']
groups=[(label,sorted([r for r in rows if r['fault']==code],key=lambda r:r['case_id'])) for code,label in faults]
counts=[[sum(r[k]=='False' for r in rr) for k in checks] for _,rr in groups]
for (_,rr),cc,record in zip(groups,counts,old[:5]):
    assert [f'{c}/{len(rr)}' for c in cc]==[record[k] for k in ['Numerical replay','Symbolic replay','Typed gate']]
totals=[sum(c[i] for c in counts) for i in range(3)]
assert totals==[11,12,24] and [old[5][k] for k in ['Numerical replay','Symbolic replay','Typed gate']]==[f'{c}/24' for c in totals]
assert [old[6][k] for k in ['Numerical replay','Symbolic replay','Typed gate']]==['24/24']*3
pairs=Counter((r['corrupted_verdict'],r['shared_reconstruction']) for r in matched)
assert pairs=={('REJECT','CORRECT'):15,('REJECT','WITHHELD'):1,('ABSTAIN','CORRECT'):6,('ABSTAIN','WITHHELD'):2}
for a,entry in zip(['ACCEPT','REJECT','ABSTAIN'],joint[:3]):
    assert [pairs[a,b] for b in ['CORRECT','WITHHELD','INCORRECT']]==[int(entry[k]) for k in ['Correct refit','Withheld target','Incorrect refit']]
assert Counter(r['intact_verdict'] for r in matched)=={'ACCEPT':21,'ABSTAIN':3}
assert all((r['intact_verdict']=='ACCEPT')==(r['shared_reconstruction']=='CORRECT') for r in matched)
INK='#192B38'; BLUE='#17648B'; PALE='#EAF3F7'; GREY='#465965'; LINE='#BAC7CF'; LIGHT='#F3F6F7'; ORANGE='#AA531B'; WHITE='#FFFFFF'
plt.rcParams.update({'font.family':'Liberation Sans','font.size':9,'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none','axes.unicode_minus':False})
def base(w,h):
    fig=plt.figure(figsize=(w,h),facecolor='white'); ax=fig.add_axes([0,0,1,1]);ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off');return fig,ax
def text(ax,x,y,s,**kw):
    return ax.text(x,y,s,color=kw.pop('color',INK),ha=kw.pop('ha','left'),va=kw.pop('va','center'),linespacing=1.18,**kw)
def box(ax,x,y,w,h,fc='white',ec=LINE,lw=.85,rad=.012):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle=f'round,pad=0,rounding_size={rad}',facecolor=fc,edgecolor=ec,linewidth=lw))
def arrow(ax,x0,y0,x1,y1):
    ax.annotate('',xy=(x1,y1),xytext=(x0,y0),arrowprops={'arrowstyle':'-|>','lw':1.0,'color':GREY,'shrinkA':0,'shrinkB':0,'mutation_scale':10})
def save(fig,name):
    fig.savefig(R/(name+'.pdf'),metadata={'Creator':'Matplotlib; reproducible plotting script','Title':name,'Author':'','CreationDate':None,'ModDate':None})
    fig.savefig(R/(name+'.svg'),metadata={'Date':None,'Creator':'Matplotlib; reproducible plotting script'})
    plt.close(fig)
# Figure 1. One shared cohort, three analytical tasks, explicit input of the second rating comparison to the join.
fig,ax=base(6.2,3.2)
box(ax,.025,.824,.95,.155,PALE,BLUE)
text(ax,.5,.927,'24 FinanceBench questions from 22 corporate documents',ha='center',fontsize=11,weight='bold')
text(ax,.5,.868,'Shared source excerpts for all three evaluations',ha='center',fontsize=9,color=GREY)
xs=[.025,.345,.665]; w=.31
for x in xs: arrow(ax,x+w/2,.824,x+w/2,.758)
lanes=[('RQ1','AI rating comparisons','Same drafts and calculator\nTwo sets of 3 conditions\n72 ratings per set','Recovered amounts\nand returned calculations','Second comparison'),('RQ2','Fixed-reference checks','24 intact + 24 altered proposals\nNumerical, algebraic and\nfinancial-context checks','Original proposal\ncheck decisions','Direct checks'),('RQ3','Source reconstruction','Question-specific input selection\nfrom shared excerpts\nOne reconstruction per question','Original proposal decision\nand reconstructed amount','Source-derived outcomes')]
for x,(tag,head,method,outcome,join) in zip(xs,lanes):
    box(ax,x,.305,w,.452,LIGHT,LINE)
    text(ax,x+.019,.715,tag,color=BLUE,fontsize=10.2,weight='bold')
    text(ax,x+.019,.661,head,fontsize=9.5,weight='bold')
    text(ax,x+.019,.546,method,fontsize=8.4)
    ax.plot([x+.019,x+w-.019],[.438,.438],lw=.75,color=LINE)
    text(ax,x+.019,.371,outcome,fontsize=8.5)
    arrow(ax,x+w/2,.305,x+w/2,.235)
    text(ax,x+w/2,.209,join,ha='center',fontsize=8.2,color=GREY)
    arrow(ax,x+w/2,.182,x+w/2,.15)
box(ax,.025,.014,.95,.132,PALE,BLUE)
text(ax,.5,.098,'Retrospective match by question identifier',fontsize=10.5,weight='bold',ha='center')
text(ax,.5,.048,'Preserve the original evidence decision and the recovered amount',fontsize=8.8,ha='center')
save(fig,'Figure_1_Study_Design')
# Figure 2. Unit marks, one per corrupted proposal. Same case ordering within a fault row.
fig,ax=base(6.2,2.6)
centers=[.445,.665,.885]; titles=['Numerical\nagreement','Algebraic\nagreement','Financial\ncontext']
for x,t in zip(centers,titles): text(ax,x,.918,t,ha='center',fontsize=9.5,weight='bold')
ys=[.77,.65,.53,.41,.29]
for j,((label,rr),y) in enumerate(zip(groups,ys)):
    if j%2==0: ax.add_patch(Rectangle((.012,y-.056),.975,.112,color=LIGHT,lw=0))
    text(ax,.022,y,f'{label} ({len(rr)})',fontsize=8.7)
    for i,(x,k) in enumerate(zip(centers,checks)):
        for q,r in enumerate(rr):
            xx=x+(q-(len(rr)-1)/2)*.031
            reject=r[k]=='False'; ax.plot(xx,y,marker='X' if reject else 'o',markersize=6.7,markeredgewidth=1.05,markeredgecolor=ORANGE if reject else BLUE,markerfacecolor=ORANGE if reject else WHITE,linestyle='None')
ax.plot([.014,.986],[.208,.208],color=LINE,lw=.85)
text(ax,.022,.158,'Rejected / 24',weight='bold',fontsize=9)
for x,n in zip(centers,totals):text(ax,x,.158,f'{n}/24',ha='center',weight='bold',fontsize=10.5)
for x,m,c,fc,s in [(.22,'o',BLUE,WHITE,'Accepted'),(.54,'X',ORANGE,ORANGE,'Rejected')]:
    ax.plot(x,.055,marker=m,markersize=6.7,markeredgewidth=1.05,markeredgecolor=c,markerfacecolor=fc,linestyle='None');text(ax,x+.026,.055,s,fontsize=8.8)
save(fig,'Figure_2_Fault_Detection')
# Figure 3. Matched columns expose the history of each original proposal and a single shared reconstruction.
fig,ax=base(6.2,2.55)
matched=sorted(matched,key=lambda r:r['case_id'])
xs=[.308+i*.0282 for i in range(24)]; ys=[.77,.565,.30]
labels=['Intact proposal\nEvidence decision','Corrupted proposal\nEvidence decision','Shared reconstruction\nAmount outcome']
styles={'ACCEPT':('o',BLUE,WHITE),'REJECT':('X',ORANGE,ORANGE),'ABSTAIN':('^',GREY,WHITE),'CORRECT':('D',BLUE,BLUE),'WITHHELD':('^',GREY,WHITE),'INCORRECT':('X',ORANGE,ORANGE)}
for i,(y,label,k) in enumerate(zip(ys,labels,['intact_verdict','corrupted_verdict','shared_reconstruction'])):
    ax.add_patch(Rectangle((.012,y-.075),.975,.15,color=PALE if i==2 else LIGHT,lw=0))
    text(ax,.022,y,label,fontsize=8.7,weight='bold' if i==2 else 'normal')
    for x,r in zip(xs,matched):
        m,c,fc=styles[r[k]];ax.plot(x,y,marker=m,markersize=6.1,markeredgecolor=c,markeredgewidth=1.0,markerfacecolor=fc,linestyle='None')
for x,r in zip(xs,matched):text(ax,x,.918,r['case_id'],rotation=90,ha='center',fontsize=7.6)
text(ax,.022,.93,'Question identifier',fontsize=8.7,weight='bold')
ax.plot([.012,.987],[.437,.437],lw=.9,color=LINE)
legend=[(.045,'ACCEPT','Accepted'),(.27,'REJECT','Rejected'),(.48,'ABSTAIN','Withheld'),(.70,'CORRECT','Correct amount')]
for x,k,label in legend:
    m,c,fc=styles[k];ax.plot(x,.105,marker=m,markersize=6.5,markeredgecolor=c,markeredgewidth=1.0,markerfacecolor=fc,linestyle='None');text(ax,x+.020,.105,label,fontsize=8.4)
save(fig,'Figure_3_Matched_Evidence_History')
print('Verified',totals,dict(pairs),'and all 24 matched case records.')
