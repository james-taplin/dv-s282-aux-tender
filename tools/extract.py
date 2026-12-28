"""Read the stock S282B tender out of the installed game.

Writes one .npz per mesh (car space, with the game's own normals and UVs), the
textures its materials use, and stock.json with every anchor the build needs.
Nothing written here may be committed or published: it is game data.
"""
import json
import sys
from pathlib import Path

import numpy as np
import UnityPy
from UnityPy.helpers.MeshHelper import MeshHandler

GAME = Path(r'B:\SteamLibrary\steamapps\common\Derail Valley\DerailValley_Data\resources.assets')
OUT = Path(__file__).resolve().parents[1] / 'work' / 'stock'


def xyz(v):
    return np.array((v.x, v.y, v.z))


def quat(q):
    return [q.x, q.y, q.z, q.w]


def matrix(t):
    x, y, z, w = quat(t.m_LocalRotation)
    r = np.array([
        (1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)),
        (2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)),
        (2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y))])
    m = np.eye(4)
    scale = xyz(t.m_LocalScale)
    scale[scale == 0] = 1  # the water indicator rests collapsed; keep its mesh usable
    m[:3, :3] = r @ np.diag(scale)
    m[:3, 3] = xyz(t.m_LocalPosition)
    return m


def component(t, kind):
    return next((c.component.deref() for c in t.m_GameObject.read().m_Component
                 if c.component.deref().type.name == kind), None)


def walk(t, parent, path=''):
    here = parent @ matrix(t)
    yield path, t, here
    seen = {}
    for child in t.m_Children:
        child = child.read()
        name = child.m_GameObject.read().m_Name
        seen[name] = seen.get(name, 0) + 1
        yield from walk(child, here, f'{path}/{name}' + (f'~{seen[name]}' if seen[name] > 1 else ''))


def mesh_arrays(mesh, pose):
    h = MeshHandler(mesh)
    h.process()
    p = np.array(h.m_Vertices, float)[:, :3] @ pose[:3, :3].T + pose[:3, 3]
    n = (np.array(h.m_Normals, float)[:, :3] @ np.linalg.inv(pose[:3, :3])
         if h.m_Normals else np.zeros_like(p))
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    uv = np.array(h.m_UV0, float)[:, :2] if h.m_UV0 else np.zeros((len(p), 2))
    tris = [np.array(s, int).reshape(-1, 3) for s in h.get_triangles()]
    if np.linalg.det(pose[:3, :3]) < 0:
        tris = [s[:, ::-1] for s in tris]
    return p, n, uv, tris


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    src = next(iter(UnityPy.load(str(GAME)).files.values()))
    want = {'LocoS282B', 'LocoS282B_ExternalInteractables'}
    roots = {}
    for o in src.objects.values():
        if o.type.name == 'GameObject':
            g = o.read()
            if g.m_Name in want:
                t = next(c.component.read() for c in g.m_Component if c.component.deref().type.name == 'Transform')
                if not t.m_Father.m_PathID:
                    roots[g.m_Name] = t
    materials, meshes, nodes = {}, [], {}
    for root, t in roots.items():
        for path, t, pose in walk(t, np.linalg.inv(matrix(t))):
            key = root + path
            node = nodes[key] = dict(position=pose[:3, 3].tolist(), matrix=pose.tolist(),
                                     localPosition=xyz(t.m_LocalPosition).tolist(),
                                     localRotation=quat(t.m_LocalRotation), localScale=xyz(t.m_LocalScale).tolist())
            box = component(t, 'BoxCollider')
            if box:
                b = box.read()
                node['box'] = dict(center=xyz(b.m_Center).tolist(), size=xyz(b.m_Size).tolist(),
                                   trigger=bool(b.m_IsTrigger))
            for kind in ('MeshFilter', 'MeshCollider'):
                c = component(t, kind)
                if not c or not c.read().m_Mesh.m_PathID:
                    continue
                pointer = c.read().m_Mesh
                mesh = pointer.read()
                p, n, uv, tris = mesh_arrays(mesh, pose)
                file = f'{len(meshes):03d}.npz'
                np.savez(OUT / file, p=p, n=n, uv=uv, **{f't{i}': s for i, s in enumerate(tris)})
                ids = []
                renderer = component(t, 'MeshRenderer') if kind == 'MeshFilter' else None
                if renderer:
                    for m in renderer.read().m_Materials:
                        if not m.m_PathID:
                            continue
                        mat = m.read()
                        ids.append(mat.m_Name)
                        if mat.m_Name in materials:
                            continue
                        rec = materials[mat.m_Name] = {}
                        for prop, tex in mat.m_SavedProperties.m_TexEnvs:
                            if tex.m_Texture.m_PathID:
                                try:
                                    image = tex.m_Texture.read()
                                    image.image.save(OUT / f'{image.m_Name}.png')
                                    rec[prop] = f'{image.m_Name}.png'
                                except Exception as e:
                                    rec[prop] = f'? {type(e).__name__}'
                meshes.append(dict(file=file, path=key, kind=kind, mesh=mesh.m_Name, id=pointer.m_PathID,
                                   sections=len(tris), verts=len(p), tris=int(sum(map(len, tris))),
                                   materials=ids, min=p.min(0).round(3).tolist(), max=p.max(0).round(3).tolist()))
    (OUT / 'stock.json').write_text(json.dumps(dict(meshes=meshes, materials=materials, nodes=nodes), indent=1))
    for m in meshes:
        print(m['file'], m['kind'][4:], m['path'].replace('LocoS282B', 'B', 1)[-75:], m['mesh'], m['tris'], m['materials'], m['min'], m['max'])
    print(json.dumps(materials, indent=1))


if __name__ == '__main__':
    sys.exit(main())
