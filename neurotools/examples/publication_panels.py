"""Digitize publisher data marks, not page images. Nonlinear state coordinates are display coordinates only."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Ellipse
import pymupdf as fitz
import sys,json
plt.rcParams.update({'font.family':'sans-serif','font.size':12,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'svg.fonttype':'none','axes.linewidth':.9})
def save(d,k,fig):
 for ext in ['pdf','svg','png']:fig.savefig(d/(k+'.'+ext),bbox_inches='tight',dpi=300,pad_inches=.07)
 plt.close(fig)
def poly(d):
 return np.array([tuple(i[1]) for i in d['items'] if i[0]=='l']+[tuple(d['items'][-1][2])])
def center(k):
 x,y,X,Y=k['rect'];return ((x+X)/2,(y+Y)/2)
def sussillo(pdf,d):
 d.mkdir(exist_ok=True,parents=True)
 doc=fitz.open(pdf);a=doc[8].get_drawings()
 for left in [True,False]:
  k='F3_left' if left else 'F3_right'
  fig,ax=plt.subplots(figsize=(8,4.45) if left else (4.4,5.1))
  ax.set(xlim=(60,269) if left else (277,376),ylim=(193,73) if left else (194,73),aspect='equal')
  ax.axis('off')
  lines=[];C=[];lw=[];centers=[];marks={};fac=4.45*.77*72/120 if left else 5.1*.77*72/121
  for row in a:
   x,y=center(row);c=row['color']
   if not c or not 72<y<190 or (x<275)!=left:continue
   if c[0]<.05 and row['width']>=1.3 and len(row['items'])==2 and row['rect'].width<7:centers.append([x,y,0])
   if .40<c[0]<.42 or .72<c[0]<.73:centers.append([x,y,1 if c[0]<.5 else 4])
   if len(row['items'])==2 and row['rect'].width<7 and (c[0]<.05 or .40<c[0]<.42 or .72<c[0]<.73):
    marks[(x,y)]=row
   if not (.21<c[0]<.23 or .43<c[0]<.45 or .92<c[0]<.94) or not row['width']:continue
   for item in row['items']:
    if item[0]=='l':
     lines.append([list(item[1]),list(item[2])]);C.append(c);lw.append(row['width']*fac)
  ax.add_collection(LineCollection(lines,colors=C,linewidths=lw,capstyle='round'))
  centers=np.unique(centers,axis=0)
  for x,y,i in centers:
   row=marks[x,y]
   ax.add_collection(LineCollection([[list(item[1]),list(item[2])] for item in row['items']],colors=[row['color']],linewidths=row['width']*fac,capstyle='butt',zorder=6))
  np.savez_compressed(d/(k+'.npz'),projected_segments=lines,rgb=C,segment_width=np.array(lw)/fac,markers=centers)
  if left:
   ax.add_patch(Ellipse((236.5,114),57,22.2,angle=-36.9,ec='black',fill=False,lw=1.3))
   for end,pos,label in [((72.4,147),(66,145),'PC1'),((92,163),(81,161),'PC2'),((107,182),(98,178),'PC3')]:
    ax.plot([72.4,end[0]],[182,end[1]],lw=3,color='black')
    ax.text(*pos,label,fontsize=17)
  else:
   ax.annotate('',(323.08,85.84),(335.53,112.59),arrowprops=dict(arrowstyle='->',lw=1.8,connectionstyle='arc3,rad=.23'))
   ax.annotate('',(300.87,149.31),(291.87,106.73),arrowprops=dict(arrowstyle='->',lw=1.8))
   ax.text(333,96,'Input\nDriven',fontsize=18)
   ax.text(279,114,'Relaxation',rotation=-75,va='top',fontsize=16)
   ax.text(334,127,'(-1,-1,-1)',fontsize=15);ax.text(301,188,'(1,-1,-1)',fontsize=15)
   ax.plot([329.8,337.3,345.9],[158.7,174.2,161.9],color='k',lw=1.7)
   ax.text(327,158,'Input',rotation=15,fontsize=16);ax.text(347,167,'PC3',fontsize=16)
  print(k,len(lines),len(centers))
  save(d,k,fig)

def mastro(pdf,d):
 d.mkdir(exist_ok=True,parents=True)
 doc=fitz.open(pdf);u=doc[3].get_drawings();v=doc[5].get_drawings()
 assert u[26]['rect'].width>59 and v[506]['rect'].width>77
 data={}
 # Convert explicit points back to the scientific units of each set of axes.
 for k,ids,n,T,ylo,yhi,b,ticks in [('stationary',566,5,40,0,4,576,[0,2,4]),('structured_chaos',26,4,80,-2,4,34,[-2,0,2,4]),('zero',85,6,40,-1,2,97,[-1,0,1,2]),('homogeneous_chaos',309,4,80,-5,5,317,[-5,0,5])]:
  fig,ax=plt.subplots(figsize=(3.1,2.08))
  rect=u[b+1]['rect'];X=u[b]['rect']
  def transform(p):return (p-[X.x0,rect.y1])*[T/X.width,-(yhi-ylo)/rect.height]+[0,ylo]
  for j in range(n):
   z=transform(poly(u[ids+j]));data[k+str(j)]=z
   ax.plot(*z.T,color=u[ids+j]['color'],lw=1.8)
   h=transform(poly(u[ids+n+j]));ax.plot(*h.T,ls=(0,(5,5)),color='black',lw=1.25)
   data[k+'mean'+str(j)]=h
  ax.set(xlim=(0,T),ylim=(ylo,yhi),xticks=[0,T/2,T],yticks=ticks,xlabel='time (norm.)',ylabel=r'Activation $x_i$')
  save(d,'F1B_'+k,fig)
 fig,ax=plt.subplots(figsize=(3.45,3.35))
 def phase(p):return (p-[100.3,308.7])*[4/102.8,-4/99.6]
 yt=np.linspace(1,4,201)
 bounds=[]
 for j in [204,205]:
  z=phase(poly(u[j]));cut=np.argmax(z[:,1]);q=z[:cut+1]
  bounds.append(np.interp(yt,q[:,1],q[:,0]))
 ax.fill_betweenx([0,1],1,4,color=u[172]['fill'],lw=0)
 ax.fill_betweenx(yt,0,bounds[0],color=u[181]['fill'],lw=0)
 ax.fill_betweenx(yt,bounds[0],bounds[1],color=u[187]['fill'],lw=0)
 ax.fill_betweenx(yt,bounds[1],4,color=u[172]['fill'],lw=0)
 for j in [204,205]:
  z=phase(poly(u[j]));data['boundary'+str(j)]=z;ax.fill(*z.T,color='.36',lw=0)
 ax.plot([0,1,1],[1,1,0],lw=1.1,color='.35')
 ax.axhline(2.2,ls='--',lw=1,c='.55')
 for x,y,s in [(.12,3.29,'Struct.\nstationary'),(2.55,3.29,'Struct.\nchaot.'),(.39,.31,'0'),(2.84,.2,'Hom.\nchaotic')]:
  ax.text(x,y,s,color='.35',fontsize=10)
 for x,y,c in [(.72,.8,'#1d87b1'),(.72,2.33,'#1bd0cf'),(2.02,.8,'#ed6365'),(2.02,2.33,'#ffaa81')]:
  ax.scatter(x,y,s=34,marker='s',color=c)
 ax.spines[['top','right']].set_visible(True)
 ax.set(xlim=(0,4),ylim=(0,4),xticks=range(5),yticks=range(5),xlabel=r'Random strength $g$',ylabel=r'Structure strength $m^T n/N$')
 save(d,'F1B_regimes',fig)
 # Theory curves and finite-network markers are recorded separately.
 cases=[('F1C',u,(441.81,527.30,138.0,203.12),(4,-2,2),[398,399,429,430],r'Random strength $g$',[-2,-1,0,1,2]),
 ('F1D',u,(441.9,527.3,244.1,308.4),(4,0,8),[682,683,691,692],r'Random strength $g$',[0,2,4,6,8]),
 ('F2D_orthogonal',v,(134.9,209.5,263.63,326.61),(2,-.4,.4),[144],'Input strength',[-.4,0,.4]),
 ('F2D_input_n',v,(267.46,346.29,263.88,325.28),(2,0,.8),[506],r'Input strength on $n$',[0,.4,.8]),
 ('F2D_bistable',v,(408.86,483.45,263.88,325.28),(2,-1.5,1.5),[325,326],r'Input strength on $n_\perp$',[-1.5,0,1.5])]
 for k,A,(x0,x1,y0,y1),(xmax,ymin,ymax),ids,label,yt in cases:
  fig,ax=plt.subplots(figsize=(3.8,2.95))
  def trans(z):return (np.array(z)-[x0,y1])*[xmax/(x1-x0),-(ymax-ymin)/(y1-y0)]+[0,ymin]
  for j in ids:
   z=trans(poly(A[j]));data[k+'_line'+str(j)]=z
   if j==683:
    t=np.linspace(1.80,3.31,100);middle=[]
    for x in t:
     nearest=z[np.argsort(abs(z[:,0]-x))[:5]]
     middle.append(np.median(nearest[:,1]))
    ax.plot(t,np.polyval(np.polyfit(t,middle,4),t),color=A[j]['fill'],lw=1.8)
   elif A[j]['color']:ax.plot(*z.T,color=A[j]['color'],lw=1.8)
   else:ax.fill(*z.T,fc=A[j]['fill'],lw=0)
  if k=='F2D_bistable':
   for j in [327,328,329,330]:
    z=trans(poly(A[j]));data['unstable_'+str(j)]=z
   z=trans(poly(A[330]));t=np.linspace(0,.65,150)
   ax.plot(t,np.polyval(np.polyfit(np.r_[0,z[:,0]],np.r_[0,z[:,1]],2),t),ls=(0,(3,3)),color='#a4c6e0',lw=1.8)
  if k=='F2D_input_n':ax.scatter([.19,1.95],[.033,.033],c='.65',marker='s',s=39)
  pts=[]
  for q in A:
   x,y=center(q)
   if x0<x<x1 and y0-1<y<y1+1 and q['fill'] and q['color'] and q['color'][0]<.03 and q['fill'][0]>.05 and q['rect'].width>1 and q['items'][0][0]=='c':
    z=trans([x,y]);pts.append([*z,*q['fill']]);ax.scatter(*z,c=[q['fill']],edgecolors='k',lw=.65,s=17,clip_on=False,zorder=5)
  data[k+'_observations']=np.array(pts)
  print(k,len(pts))
  ax.set(xlim=(0,xmax),ylim=(ymin,ymax),xlabel=label,ylabel='Variance' if k=='F1D' else r'Activity along $m$',xticks=range(xmax+1),yticks=yt)
  if k.startswith('F2D'):
   a=ax.inset_axes([.515,1.025,.50,.50]);a.set(xlim=(-.92,1.36),ylim=(-.8,1.2));a.axis('off')
   tip={'F2D_orthogonal':(0,.98),'F2D_input_n':(.94,.51),'F2D_bistable':(.54,.84)}[k]
   if k=='F2D_input_n':a.plot([0,tip[0],tip[0]],[tip[1],tip[1],0],lw=.9,ls=':',color='.62')
   if k=='F2D_bistable':
    a.plot([0,1,1,.54,.54,0],[.84,.84,0,-.45,.84,.84],lw=.9,ls=':',color='.62')
    a.plot([-.45,.54],[-.45,-.45],lw=.9,ls=':',color='.62')
   for x0,y0,x,y,key,c in [(0,0,-.55,-.55,'m','.43'),(0,0,1.1,0,'I','#cb1111'),(0,0,*tip,'n','.43')]:
    a.arrow(x0,y0,x,y,head_length=.25,head_width=.19,length_includes_head=True,color=c,width=.025,lw=.5)
    a.text(x+.06,y+(.04 if key=='n' else -.20),'$'+key+'$',fontsize=12,va='center')
  save(d,k,fig)
 # Stepped input and vertically offset unit traces.
 fig,(top,ax)=plt.subplots(2,1,figsize=(3.8,3.45),gridspec_kw={'height_ratios':[1,4]})
 top.plot([0,3,3,11,11,20],[0,0,1,1,0,0],lw=1.7,color='.6')
 top.set(xlim=(0,20),ylim=(-.12,1.2),xticks=[],yticks=[],ylabel='Input')
 top.spines[['bottom','left']].set_visible(False)
 for j in range(680,685):
  z=poly(v[j]);z=(z-[226.8,191])*[20/73,-1/54];data['offset_unit'+str(j)]=z
  ax.plot(*z.T,c='.56',lw=1.65)
 ax.set(xlim=(0,20),xticks=[0,10,20],yticks=[],ylim=(0,1.05),xlabel='time (norm.)',ylabel=r'Activation $x_i$')
 ax.spines['left'].set_visible(False)
 save(d,'F2B_activation',fig)
 fig,ax=plt.subplots(figsize=(3,2.8))
 for j in range(659,680):
  z=(poly(v[j])-[322.6,190.5])*[.7/16,-.25/16];data['projected'+str(j)]=z
  ax.plot(*z.T,c=v[j]['color'],lw=5 if j==659 else 1.25)
 ax.plot([0,0,.7],[.25,0,0],c='k',lw=1)
 ax.text(-.12,.29,'$m$');ax.text(.78,-.12,'$I$')
 ax.plot([.07,.14,.7],[.9,.65,.78],c='.5',lw=1)
 ax.text(.75,.78,'$e_1$',color='.5');ax.text(-.1,.94,'$e_2$',color='.5')
 ax.set_axis_off()
 save(d,'F2B_projection',fig)
 fig,ax=plt.subplots(figsize=(3.25,2.8))
 a=np.array([v[i]['rect'].height for i in [51,53,54,55,56,57]])/53.3;data['explained_std']=a
 ax.bar(np.arange(6)+.4,a,width=.8,color=v[51]['fill'])
 ax.set(xlim=(0,6),xticks=[0,2,4,6],ylim=(0,1),yticks=[0,.5,1],xlabel='PC number',ylabel='Explained std')
 save(d,'F2C_std',fig)
 im=next(x for x in doc[5].get_images() if x[2]==84)
 pix=fitz.Pixmap(doc,im[0])
 mat=np.array([[1-pix.pixel(x,y)[0]/255 for x in (5,20,34,48,62,76)] for y in (5,17)])
 data['display_contrast']=mat
 fig,ax=plt.subplots(figsize=(3.7,.76))
 t=ax.imshow(mat,cmap='gray_r',aspect='auto',vmin=0,vmax=1)
 ax.spines[['top','right']].set_visible(True);ax.set(xticks=[],yticks=[])
 fig.colorbar(t,ax=ax,pad=.02,ticks=[0,1],aspect=6)
 save(d,'F2C_alignment',fig)
 fig,ax=plt.subplots(figsize=(2.1,.78))
 ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off')
 for y,c in [(.74,'#009ade'),(.35,'red'),(.24,'#ff8989')]:ax.plot([.02,.19],[y,y],c=c,lw=1.6)
 for y,t in [(.74,'Stationary'),(.29,'Chaotic')]:ax.text(.36,y,t,va='center')
 save(d,'F1CD_key',fig)
 np.savez_compressed(d/'publication_marks.npz',**data)
if __name__=='__main__':
 root=Path(sys.argv[1]);base=Path(sys.argv[2])
 sussillo(root/'Sussillo.pdf',base/'03_Sussillo'/'publication')
 mastro(root/'Mastro.pdf',base/'04_Mastro'/'publication')
