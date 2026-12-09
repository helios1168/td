"""California fifth national (#154): CA $ by firm type and $ per person under three staffing options. Usage: ca_fifth_national_fig.py <run folder> <out.png>"""
import csv,collections as C,sys
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['text.parse_math']=False
D=sys.argv[1]  # the owner's run folder (masked CSVs)
t=C.Counter()
for r in csv.DictReader(open(D+'/gap_cell.csv',encoding='utf-8-sig')):
  if 'CA1_R105R' in r['SCENARIO'].split() and r['EST_SOURCE']=='CRBG' and r['STATE']=='CA': t[r['NEW_DIST']]+=float(r['MM_OPP'])/1e9
nat=t['NATIONAL (CHASE)']+t['WELLS FI']+t['WELLS WH']; reg=t['WH']+t['FI']
P='#1F1446'; N='#5C2D91'; R='#00A3AD'; G='#B0B0B0'
fig,ax=plt.subplots(1,2,figsize=(13,5.4),gridspec_kw={'width_ratios':[1,2.2]})
a=ax[0]
parts=[('Chase',t['NATIONAL (CHASE)'],N),('Wells FI',t['WELLS FI'],N),('Wells WH',t['WELLS WH'],N),('Wirehouses',t['WH'],R),('Banks',t['FI'],R)]
y=0
for lab,v,c in parts:
  a.bar(0,v,bottom=y,color=c,edgecolor='white',width=.6)
  if v>.3: a.text(0,y+v/2,f'{lab}\n${v:.2f}B',ha='center',va='center',color='white',fontsize=10)
  else: a.annotate(f'{lab} ${v:.2f}B',(0.3,y+v/2),(-0.95,y+v/2+.35),fontsize=9,color=N,arrowprops=dict(arrowstyle='-',color=N,lw=.6))
  y+=v
a.text(.4,nat/2,f'National\n${nat:.2f}B',va='center',fontsize=11,color=N,weight='bold')
a.text(.4,nat+reg/2,f'Regional\n${reg:.2f}B',va='center',fontsize=11,color=R,weight='bold')
a.set_xlim(-1,1.1); a.set_xticks([]); a.set_ylabel('$B'); a.set_title("California's $7.0B, and who takes it",loc='left',fontsize=12,color=P)
for s in ['top','right','bottom']: a.spines[s].set_visible(False)
b=ax[1]
opts=[('Today: 6 people\n4 national, 2 regional',4,2),('5 national by converting one:\n6 people, 5 national, 1 regional',5,1),('5 national by adding one:\n7 people, 5 national, 2 regional',5,2)]
x=0; xt=[]; xl=[]
for lab,n,r in opts:
  b.bar(x-.2,nat/n,width=.38,color=N); b.bar(x+.2,reg/r,width=.38,color=R)
  b.text(x-.2,nat/n/2,f'${nat/n:.2f}B',ha='center',va='center',fontsize=11,color='white',weight='bold')
  b.text(x+.2,reg/r/2,f'${reg/r:.2f}B',ha='center',va='center',fontsize=11,color='white',weight='bold')
  xt.append(x); xl.append(lab); x+=1.3
b.axhspan(1.25*.85,1.25*1.15,color=G,alpha=.25,lw=0); b.axhline(1.25,color=P,ls='--',lw=1)
b.text(x-1.25,3.0,'dashed line: target $1.25B per person\ngrey band: target ±15%',color=P,fontsize=9.5,ha='right')
b.set_xticks(xt); b.set_xticklabels(xl,fontsize=10); b.set_ylabel('$B per person'); b.set_ylim(0,3.3)
b.set_title('$ per person in CA (CA $ ÷ people)',loc='left',fontsize=12,color=P)
b.legend([plt.Rectangle((0,0),1,1,color=N),plt.Rectangle((0,0),1,1,color=R)],['each national','each regional'],frameon=False,loc='upper left')
for s in ['top','right']: b.spines[s].set_visible(False)
fig.text(.01,.01,"CRBG estimate, no fixed annuity, scenario CA1_R105R, owner's run 2026-12-08. An even split; real books differ person to person.",fontsize=8.5,color='#555')
fig.tight_layout(rect=(0,.03,1,1)); fig.savefig(sys.argv[2],dpi=130)
