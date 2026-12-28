"""Adds the proposed sign positions to roads/map.json. Run after make_roads_map_data.py.
Usage: python3 tools/add_signs.py posts.json   (posts.json comes from the sign location draft of 14 Dec 2026)
Each sign: [x, y, 1 if it carries plot boards else 0, [road numbers in gate order], [nearest plots]]"""
import json,sys,re,cv2,numpy as np
src=open('tools/make_roads_map_data.py').read()
ORDER=re.search(r'ORDER="(.*?)"',src).group(1).split('|')
G=json.load(open('roads/map.json'))
EDGE={(540,1019):['Olive Drive','Zaria Avenue'],(918,463):['Baobab Crescent','Zaria Avenue'],(1497,338):['Acacia Drive','Leleshwa Drive'],(1000,1410):['Croton Drive','Olive Drive']}
S=[]
for (x,y),k,n in json.load(open(sys.argv[1])):
    x,y=round(x),round(y);n=EDGE.get((x,y),n)
    d=sorted((-cv2.pointPolygonTest(np.array(p[2],np.float32).reshape(-1,1,2),(x,y),True),p[0]) for p in G['plots'])
    near=[p for q,p in d if q<70][:4] or [d[0][1]]
    S.append([x,y,int(k=='plot'),sorted(ORDER.index(r) for r in n),sorted(near)])
S.sort(key=lambda s:(s[3][0] if s[3][0]<26 else s[3][-1],(s[0]-88)**2+(s[1]-1608)**2))
# Added 26 Dec 2026 at Andy's request. Kept last so signs 1 to 28 keep their numbers. 2 = welcome board, with its wording as a sixth item.
S.append([461,1460,1,[ORDER.index('Ebony Lane'),ORDER.index('Mugumo Drive')],[118,133]])
S.append([88,1614,2,[],[1,104],'Welcome board with estate map'])
# Added 28 Dec 2026: corner of plot 320, where Leleshwa Drive starts.
S.append([1102,134,0,[ORDER.index('Leleshwa Drive'),ORDER.index('Zaria Avenue')],[320]])
G['signs']=S
json.dump(G,open('roads/map.json','w'),separators=(',',':'))
for i,s in enumerate(S):print(i+1,s[:3],[ORDER[r] for r in s[3]],s[4])
