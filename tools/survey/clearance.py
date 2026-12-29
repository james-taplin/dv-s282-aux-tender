"""Clearance between the aux tender's front and every vehicle end.  clearance.py <folder of JSON from read_vehicle_ends.py>"""
import json,glob,os,sys
beam=dict(x=1.45,y=(.87,1.29),ahead=.012); body=dict(x=1.501,y=(.441,3.501),ahead=-.350)
rows=[];n=0;miss=[]
for f in glob.glob(sys.argv[1]+'/*.json'):
    for v in json.load(open(f)):
        for end,sign,hid in(('front',1,v['hide'][0]),('rear',-1,v['hide'][1])):
            z=v[end]
            if z is None or hid: miss.append((os.path.basename(f)[:-5],v['name'],end,'hidden' if hid else 'no coupler')); continue
            n+=1; worst=-9;who=''
            for name,lo,hi in v['boxes']:
                past=(hi[2]-z) if sign>0 else (z-lo[2])   # how far the solid part stands past its coupler
                for s in(beam,body):
                    if lo[0]<s['x'] and hi[0]>-s['x'] and lo[1]<s['y'][1] and hi[1]>s['y'][0] and past+s['ahead']>worst: worst=past+s['ahead'];who=name+(' beam' if s is beam else ' body')
            rows.append((worst,os.path.basename(f)[:-5],v['name'],end,who))
rows.sort(reverse=True)
print(n,'ends measured;',sum(r[0]>0 for r in rows),'overlap'); 
for r in rows:
    if r[0]>rows[7][0]: print(f'{r[0]:+.3f}',*r[1:],sep=' | ')
print('skipped',len(miss)); print([m for m in miss if m[3]!='hidden'][:20])
