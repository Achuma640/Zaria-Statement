import json,numpy as np,cv2
exec(open('assign3.py').read().split('dist={}')[0])
A=json.load(open('assign3.json'));A['276']=['Olive Drive',[],5.0];A['69']=['Mahogany Drive',[],5.0]
reg=json.load(open('reg4.json'))['by'];own={str(p):n for n,v in reg.items() for p in v}
ORDER="Jacaranda Avenue|Fever Tree Close|Teak Road|Mahogany Drive|Albizia Drive|Yellowwood Close|Wild Fig Lane|Kei Apple Lane|Milkwood Close|Wild Olive Lane|Croton Drive|Ebony Lane|Mugumo Drive|Olive Drive|Moringa Drive|Sandalwood Drive|Tamarind Court|Nandi Flame Close|Neem Close|Baobab Crescent|Acacia Drive|Podo Close|Fig Tree Close|Juniper Lane|Cedar Drive|Leleshwa Drive|Zaria Avenue".split('|')
assert sorted(ORDER)==sorted(R)
LS={'Juniper Lane':[21]};OV={'Acacia Drive':0.74,'Cedar Drive':0.72,'Nandi Flame Close':0.9,'Tamarind Court':0.25}
FR={'Kei Apple Lane':[.3]};CAP={'Nandi Flame Close':270,'Tamarind Court':400,'Neem Close':330}
roads=[]
for n in ORDER:
    ys,xs=np.where(np.isin(lab,LS.get(n,R[n])));pts=np.c_[xs,ys].astype(float)
    mu=pts.mean(0);ax=np.linalg.svd(pts-mu,full_matrices=False)[2][0];pr=(pts-mu)@ax;L=pr.max()-pr.min()
    fr=FR.get(n,[.5] if L<1000 else [.28,.72]);lb=[]
    for f in fr:
        if n in OV:c=pts[np.abs(pts[:,1]-np.quantile(pts[:,1],OV[n])).argmin()]
        else:c=pts[np.abs(pr-(pr.min()+f*L)).argmin()]
        near=pts[np.linalg.norm(pts-c,axis=1)<70];dv=np.linalg.svd(near-near.mean(0),full_matrices=False)[2][0] if len(near)>5 else ax
        a=np.degrees(np.arctan2(dv[1],dv[0]));a=a-180 if a>90 else a+180 if a<-90 else a
        lb.append([int(c[0]),int(c[1]),round(float(a))])
    roads.append({"t":n.rsplit(' ',1)[1],"L":int(min(L,CAP.get(n,900))),"at":lb})
plots=[]
for k,v in P.items():
    c=np.array(v,np.float32);q=cv2.approxPolyDP(c.reshape(-1,1,2),2,True).reshape(-1,2).astype(int)
    M=cv2.moments(c);cx,cy=(M['m10']/M['m00'],M['m01']/M['m00']) if M['m00'] else c.mean(0)
    n=own.get(str(int(k)));plots.append([int(k),ORDER.index(n) if n else -1,q.flatten().tolist(),int(cx),int(cy)])
plots.sort()
print(len(plots),[p[0] for p in plots if p[1]<0]);allp=np.concatenate([np.array(p[2]).reshape(-1,2) for p in plots]);print(allp.min(0),allp.max(0))
json.dump({"roads":roads,"plots":plots},open('/home/claude/zaria-statement/roads/map.json','w'),separators=(',',':'))
