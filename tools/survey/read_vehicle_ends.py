"""Per vehicle: solid shapes near each coupler, water stores, boilers. JSON out."""
import sys,json,os,UnityPy
import numpy as np
from UnityPy.helpers.MeshHelper import MeshHandler
f,out=sys.argv[1:3]
env=UnityPy.load(f); stock=f.endswith('resources.assets')
def rot(q):
    x,y,z,w=q.x,q.y,q.z,q.w
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
v3=lambda p:np.array([p.x,p.y,p.z])
def tr(go): return next(c.component for c in go.m_Component if c.component.type.name in('Transform','RectTransform')).read()
def kids(t): 
    for c in t.m_Children:
        k=c.read(); yield k.m_GameObject.read(),k
def local(t): return rot(t.m_LocalRotation)@np.diag(v3(t.m_LocalScale)),v3(t.m_LocalPosition)
cube=np.array([[a,b,c] for a in(-.5,.5) for b in(-.5,.5) for c in(-.5,.5)])
def shapes(go,t,M,o,acc):
    m,p=local(t); o=o+M@p; M=M@m
    if not go.m_IsActive: return
    for c in go.m_Component:
        n=c.component.type.name
        if n=='BoxCollider': b=c.component.read(); pts=cube*v3(b.m_Size)+v3(b.m_Center)
        elif n=='SphereCollider': b=c.component.read(); pts=cube*2*b.m_Radius+v3(b.m_Center)
        elif n=='CapsuleCollider':
            b=c.component.read(); s=np.full(3,2*b.m_Radius); s[b.m_Direction]=max(b.m_Height,2*b.m_Radius); pts=cube*s+v3(b.m_Center)
        elif n=='MeshCollider':
            b=c.component.read()
            if not b.m_Mesh: continue
            try: h=MeshHandler(b.m_Mesh.read()); h.process(); pts=np.array(h.m_Vertices)[:,:3]
            except FileNotFoundError: pts=cube*2 if b.m_Mesh.path_id!=10202 else cube   # built-in shapes: none is larger
            except IndexError: print('empty mesh on',go.m_Name); continue
        else: continue
        if b.m_IsTrigger or not b.m_Enabled: continue
        w=pts@M.T+o; acc.append((go.m_Name,w.min(0).round(3).tolist(),w.max(0).round(3).tolist()))
    for g,k in kids(t): shapes(g,k,M,o,acc)
liv={}
for o in env.objects:
    if o.type.name!='MonoBehaviour' or stock: continue
    try: c=o.read(check_read=False).m_Script.read().m_ClassName
    except Exception: continue
    if c=='CustomCarVariant':
        t=o.read_typetree(); liv[t['prefab']['m_PathID']]=(t['id'],t['HideFrontCoupler'],t['HideBackCoupler'],t['BufferType'])
res=[]
for o in env.objects:
    if o.type.name!='GameObject': continue
    if not stock and o.path_id not in liv: continue
    if stock:
        n=o.peek_name() or ''
        if '[' in n or n.startswith(('Buffer','LOD')): continue
        go=o.read()
        if not any(c.component.type.name=='Rigidbody' for c in go.m_Component) : continue
    else: go=o.read()
    t=tr(go); ch={g.m_Name:(g,k) for g,k in kids(t)}
    if '[colliders]' not in ch: continue
    front=rear=None
    if '[coupler_rig_front]' in ch: front=ch['[coupler_rig_front]'][1].m_LocalPosition.z+.249; rear=ch['[coupler_rig_rear]'][1].m_LocalPosition.z-.249
    else:
        for n,(g,k) in ch.items():
            if n.lower().startswith('[coupler') or 'coupler' in n.lower():
                z=k.m_LocalPosition.z
                if z>0 or 'front' in n.lower(): front=z
                else: rear=z
        if front is None and '[buffers]' in ch:
            for g,k in kids(ch['[buffers]'][1]):
                if 'ChainRig' in g.m_Name:
                    z=k.m_LocalPosition.z
                    if abs(k.m_LocalRotation.y)<.5: front=z+.249
                    else: rear=z-.249
    col=[(g,k) for g,k in kids(ch['[colliders]'][1]) if g.m_Name=='[collision]']
    acc=[]
    for g,k in col:
        m,p=local(ch['[colliders]'][1]); shapes(g,k,m,p,acc)
    res.append(dict(name=liv.get(o.path_id,(go.m_Name,0,0,0))[0],hide=liv.get(o.path_id,(0,0,0,0))[1:3],front=front,rear=rear,boxes=acc))
json.dump(res,open(out,'w'))
